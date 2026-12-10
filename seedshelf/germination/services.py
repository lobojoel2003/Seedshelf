"""The germination helper: start a test, record counts, finish and update the lot."""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.utils import timezone

from seedshelf.catalog.models import SeedLot
from seedshelf.core.models import LibraryProfile

from .models import GerminationCount, GerminationTest


class GerminationError(Exception):
    pass


@dataclass(frozen=True)
class Interpretation:
    level: str  # excellent | good | fair | poor
    headline: str
    advice: str


def interpret(rate: int, threshold: int | None = None) -> Interpretation:
    """What a germination rate means for growers and for the shelf."""
    if threshold is None:
        threshold = LibraryProfile.get().min_germination_rate
    if rate < threshold or rate == 0:
        return Interpretation(
            "poor",
            "Below the lending threshold",
            f"Under {threshold}% is too low to lend. Retire the lot, or grow it out to "
            "refresh the seed while some still sprouts.",
        )
    if rate >= 85:
        return Interpretation("excellent", "Excellent germination", "Sow as usual.")
    if rate >= 70:
        return Interpretation("good", "Good germination", "Sow a seed or two extra.")
    per_plant = math.ceil(100 / rate)
    return Interpretation(
        "fair",
        "Fair germination",
        f"Lendable, but tell growers to sow thickly: about {per_plant} seeds per plant wanted.",
    )


def start_test(
    lot: SeedLot,
    *,
    seeds_sown: int = 10,
    method: str = GerminationTest.Method.PAPER_TOWEL,
    started_on: dt.date | None = None,
    user: AbstractBaseUser | None = None,
) -> GerminationTest:
    if lot.germination_tests.filter(status=GerminationTest.Status.RUNNING).exists():
        raise GerminationError(f"Lot {lot.code} already has a test in progress.")
    if seeds_sown < 1:
        raise GerminationError("Sow at least one seed.")
    return GerminationTest.objects.create(
        lot=lot,
        seeds_sown=seeds_sown,
        method=method,
        started_on=started_on or timezone.localdate(),
        tested_by=user if user is not None and user.is_authenticated else None,
    )


def record_count(
    test: GerminationTest, sprouted: int, *, counted_on: dt.date | None = None, note: str = ""
) -> GerminationCount:
    if test.status != GerminationTest.Status.RUNNING:
        raise GerminationError("This test is already finished.")
    if not 0 <= sprouted <= test.seeds_sown:
        raise GerminationError(f"Enter a number from 0 to {test.seeds_sown}.")
    counted_on = counted_on or timezone.localdate()
    if counted_on < test.started_on:
        raise GerminationError("A count can't be earlier than the day the test started.")
    count, _ = GerminationCount.objects.update_or_create(
        test=test, counted_on=counted_on, defaults={"sprouted": sprouted, "note": note}
    )
    return count


@dataclass(frozen=True)
class Completion:
    rate: int
    interpretation: Interpretation
    lot_status: str
    status_changed: bool


def complete_test(
    test: GerminationTest,
    germinated: int,
    *,
    completed_on: dt.date | None = None,
    user: AbstractBaseUser | None = None,
) -> Completion:
    """Finish the test, store the rate on the lot and decide whether it can be lent."""
    if test.status != GerminationTest.Status.RUNNING:
        raise GerminationError("This test is already finished.")
    if not 0 <= germinated <= test.seeds_sown:
        raise GerminationError(f"Enter a number from 0 to {test.seeds_sown}.")
    threshold = LibraryProfile.get().min_germination_rate
    completed_on = completed_on or timezone.localdate()

    with transaction.atomic():
        test.germinated = germinated
        test.status = GerminationTest.Status.COMPLETE
        test.completed_on = completed_on
        if user is not None and user.is_authenticated and test.tested_by_id is None:
            test.tested_by = user
        test.save()
        if not test.counts.filter(counted_on=completed_on).exists():
            GerminationCount.objects.create(
                test=test, counted_on=completed_on, sprouted=germinated, note="Final count"
            )

        lot = SeedLot.objects.select_for_update().get(pk=test.lot_id)
        rate = test.rate or 0
        previous_status = lot.status
        lot.germination_rate = rate
        lot.germination_tested_on = completed_on
        lot.labels_need_reprint = True
        if rate >= threshold and rate > 0:
            if lot.status == SeedLot.Status.TESTING:
                lot.status = SeedLot.Status.AVAILABLE
        elif lot.status in {SeedLot.Status.TESTING, SeedLot.Status.AVAILABLE}:
            lot.status = SeedLot.Status.RETIRED
        lot.save()

    return Completion(
        rate=rate,
        interpretation=interpret(rate, threshold),
        lot_status=lot.status,
        status_changed=lot.status != previous_status,
    )


def abandon_test(test: GerminationTest, *, note: str = "") -> GerminationTest:
    if test.status != GerminationTest.Status.RUNNING:
        raise GerminationError("This test is already finished.")
    test.status = GerminationTest.Status.ABANDONED
    test.completed_on = timezone.localdate()
    if note:
        test.notes = f"{test.notes}\n{note}".strip()
    test.save()
    return test


def due_tests() -> list[GerminationTest]:
    running = GerminationTest.objects.filter(status=GerminationTest.Status.RUNNING).select_related(
        "lot__variety__crop"
    )
    return [test for test in running if test.is_due]
