"""Lending and return workflows shared by the kiosk and the staff desk."""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass

from django.conf import settings
from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from seedshelf.catalog.models import SeedLot, Variety
from seedshelf.core import codes
from seedshelf.core.models import LibraryProfile
from seedshelf.integrations import koha

from .grading import grade_return
from .models import Borrower, Channel, Checkout, Loan, SeedReturn

logger = logging.getLogger(__name__)

CARD_PATTERN = re.compile(r"^[A-Za-z0-9-]{4,32}$")


class LendingError(Exception):
    """A request the borrower or volunteer can fix (shown to them as-is)."""


# -- identifying borrowers ----------------------------------------------------


@dataclass
class IdentifyResult:
    ok: bool
    borrower: Borrower | None = None
    message: str = ""


def identify_card(card_number: str) -> IdentifyResult:
    """Find (or register) the borrower for a library card, checking Koha when configured."""
    card = (card_number or "").strip()
    if not CARD_PATTERN.match(card):
        return IdentifyResult(False, message="Please enter the number printed on your library card.")
    profile = LibraryProfile.get()

    client = koha.get_client()
    if client is not None:
        try:
            patron = client.find_patron(card)
        except koha.KohaUnavailable:
            fail_open = settings.KOHA["FAIL_OPEN"]
            logger.warning("Koha unavailable while checking a card (fail-open=%s)", fail_open)
            if not fail_open:
                return IdentifyResult(
                    False, message="We can't check library cards right now. Please ask at the desk."
                )
        except koha.KohaError:
            logger.exception("Koha returned an unexpected response")
            return IdentifyResult(False, message="We couldn't check that card. Please ask at the desk.")
        else:
            if patron is None:
                return IdentifyResult(
                    False, message="We couldn't find that card. Please check the number or ask at the desk."
                )
            if patron.is_expired:
                return IdentifyResult(False, message="This card has expired. Please renew it at the desk.")
            if patron.restricted:
                return IdentifyResult(False, message="Please see the desk about this card.")
            borrower, _ = Borrower.objects.get_or_create(card_number=card)
            borrower.first_name = patron.firstname or borrower.first_name
            borrower.last_name = patron.surname or borrower.last_name
            borrower.email = patron.email or borrower.email
            borrower.koha_patron_id = patron.patron_id
            borrower.save()
            return IdentifyResult(True, borrower)

    borrower = Borrower.objects.filter(card_number=card).first()
    if borrower:
        return IdentifyResult(True, borrower)
    if profile.kiosk_auto_register_cards:
        return IdentifyResult(True, Borrower.objects.create(card_number=card))
    return IdentifyResult(
        False, message="We don't recognize that card yet. Please ask a volunteer to register you."
    )


# -- checkouts -----------------------------------------------------------------


@dataclass
class CheckoutLine:
    lot: SeedLot | None = None
    variety: Variety | None = None
    packets: int = 1


def create_checkout(
    lines: list[CheckoutLine],
    *,
    borrower: Borrower | None = None,
    neighborhood: str = "",
    channel: str = Channel.KIOSK,
    client_ref: uuid.UUID | None = None,
    code: str = "",
    user: AbstractBaseUser | None = None,
    enforce_limit: bool = True,
) -> Checkout:
    """Record a visit and take the packets off the shelf.

    ``client_ref`` makes the call idempotent: a kiosk that lost its connection
    can safely resend the same checkout.
    """
    if client_ref is not None:
        existing = Checkout.objects.filter(client_ref=client_ref).first()
        if existing:
            return existing
    lines = [line for line in lines if line.packets > 0]
    if not lines:
        raise LendingError("Choose at least one packet.")
    profile = LibraryProfile.get()
    total = sum(line.packets for line in lines)
    if enforce_limit and total > profile.max_packets_per_visit:
        raise LendingError(f"You can take up to {profile.max_packets_per_visit} packets per visit.")

    with transaction.atomic():
        checkout = Checkout(
            borrower=borrower,
            neighborhood=(neighborhood or "")[:80],
            channel=channel,
            client_ref=client_ref,
            code=codes.normalize_checkout_code(code) or "",
            created_by=user if user is not None and user.is_authenticated else None,
        )
        checkout.save()
        due_on = profile.due_date_for(timezone.localdate(checkout.created_at))
        for line in lines:
            lot = line.lot
            if lot is None:
                if line.variety is None:
                    raise LendingError("Unknown seed.")
                lot = line.variety.next_lot_for_checkout()
                if lot is None:
                    raise LendingError(f"Sorry, {line.variety.name} is out of stock.")
            lot = SeedLot.objects.select_for_update().get(pk=lot.pk)
            # The packet is physically in the borrower's hand, so the loan is always
            # recorded; the shelf count never goes below zero.
            lot.packets_on_hand = max(0, lot.packets_on_hand - line.packets)
            lot.save(update_fields=["packets_on_hand", "updated_at"])
            Loan.objects.create(checkout=checkout, lot=lot, packets=line.packets, due_on=due_on)
    return checkout


def open_loans_for(*, code: str = "", card: str = "") -> list[Loan]:
    """Loans still out for a receipt code or library card."""
    query = Q()
    normalized = codes.normalize_checkout_code(code) if code else None
    if normalized:
        query |= Q(checkout__code=normalized)
    if card and card.strip():
        query |= Q(checkout__borrower__card_number=card.strip())
    if not query:
        return []
    return list(
        Loan.objects.filter(query, status=Loan.Status.OUT)
        .select_related("lot__variety__crop", "checkout__borrower")
        .order_by("-checkout__created_at")
    )


# -- returns --------------------------------------------------------------------


def submit_return(
    *,
    variety: Variety,
    outcome: str,
    harvest_year: int,
    answers: dict | None = None,
    loan: Loan | None = None,
    borrower: Borrower | None = None,
    amount: str = "",
    rating: int | None = None,
    grower_notes: str = "",
    grown_in: str = "",
    channel: str = Channel.DESK,
    client_ref: uuid.UUID | None = None,
    code: str = "",
) -> SeedReturn:
    """Record seed (or a grow report) coming back, and grade it."""
    if client_ref is not None:
        existing = SeedReturn.objects.filter(client_ref=client_ref).first()
        if existing:
            return existing
    answers = answers or {}
    if loan is not None and borrower is None:
        borrower = loan.checkout.borrower
    seed_return = SeedReturn(
        code=codes.normalize_return_code(code) or "",
        loan=loan,
        variety=variety,
        borrower=borrower,
        outcome=outcome,
        harvest_year=harvest_year,
        amount=amount if outcome == SeedReturn.Outcome.SEED else "",
        rating=rating,
        grower_notes=grower_notes.strip(),
        grown_in=grown_in.strip()[:80],
        channel=channel,
        client_ref=client_ref,
    )
    if outcome == SeedReturn.Outcome.SEED:
        result = grade_return(variety.crop, variety, answers)
        seed_return.answers = answers
        seed_return.grade = result.grade
        seed_return.grade_reasons = result.reasons
        seed_return.may_be_crossed = result.may_be_crossed
    else:
        # A grow report has nothing to take in; it's complete as soon as it's told.
        seed_return.status = SeedReturn.Status.ACCEPTED
        seed_return.processed_at = timezone.now()

    with transaction.atomic():
        seed_return.save()
        if loan is not None and loan.status == Loan.Status.OUT:
            loan.status = Loan.Status.RETURNED if outcome == SeedReturn.Outcome.SEED else Loan.Status.REPORTED
            loan.closed_at = timezone.now()
            loan.save(update_fields=["status", "closed_at"])
    return seed_return


def accept_return(
    seed_return: SeedReturn,
    *,
    packets: int,
    bulk_grams=None,
    seeds_per_packet: int | None = None,
    storage_location: str = "",
    grade: str = "",
    may_be_crossed: bool | None = None,
    notes: str = "",
    user: AbstractBaseUser | None = None,
) -> SeedLot:
    """Take returned seed into the collection as a new lot awaiting a germination test."""
    if seed_return.status != SeedReturn.Status.SUBMITTED:
        raise LendingError("This return has already been processed.")
    if not seed_return.brought_seed:
        raise LendingError("There is no seed to take in for this return.")
    grade = grade or seed_return.grade or "B"
    if grade == "R":
        raise LendingError("Choose a grade of A, B or C to accept this seed, or decline it.")
    crossed = seed_return.may_be_crossed if may_be_crossed is None else may_be_crossed

    with transaction.atomic():
        lot = SeedLot.objects.create(
            variety=seed_return.variety,
            parent=seed_return.loan.lot if seed_return.loan_id else None,
            source=SeedLot.Source.RETURN,
            source_name="Library borrower",
            harvest_year=seed_return.harvest_year,
            grown_in=seed_return.grown_in,
            packets_on_hand=packets,
            bulk_grams=bulk_grams,
            seeds_per_packet=seeds_per_packet,
            status=SeedLot.Status.TESTING,
            grade=grade,
            may_be_crossed=crossed or grade == "C",
            storage_location=storage_location,
            notes=notes,
        )
        seed_return.status = SeedReturn.Status.ACCEPTED
        seed_return.grade = grade
        seed_return.may_be_crossed = lot.may_be_crossed
        seed_return.resulting_lot = lot
        seed_return.processed_at = timezone.now()
        seed_return.processed_by = user if user is not None and user.is_authenticated else None
        seed_return.intake_notes = notes
        seed_return.save()
    return lot


def decline_return(
    seed_return: SeedReturn, *, notes: str = "", user: AbstractBaseUser | None = None
) -> SeedReturn:
    if seed_return.status != SeedReturn.Status.SUBMITTED:
        raise LendingError("This return has already been processed.")
    seed_return.status = SeedReturn.Status.DECLINED
    seed_return.processed_at = timezone.now()
    seed_return.processed_by = user if user is not None and user.is_authenticated else None
    seed_return.intake_notes = notes
    seed_return.save()
    return seed_return


def close_loan(loan: Loan) -> Loan:
    """Close a loan that won't come back (lost, crop not grown, moved away)."""
    if loan.status == Loan.Status.OUT:
        loan.status = Loan.Status.CLOSED
        loan.closed_at = timezone.now()
        loan.save(update_fields=["status", "closed_at"])
    return loan
