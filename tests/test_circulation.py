import uuid

import pytest
from django.utils import timezone

from seedshelf.catalog.models import SeedLot
from seedshelf.circulation import services
from seedshelf.circulation.models import Borrower, Channel, Checkout, Loan, SeedReturn
from seedshelf.core import codes

pytestmark = pytest.mark.django_db

GOOD = {"neighbors": "none", "plants": 8, "true_to_type": "yes", "disease": "healthy", "condition": "dry"}


def test_codes():
    code = codes.checkout_code()
    assert len(code) == 7 and code[3] == "-"
    assert codes.normalize_checkout_code(code.lower().replace("-", " ")) == code
    assert codes.normalize_checkout_code("abc") is None
    assert codes.normalize_checkout_code("A0O-111") is None
    assert codes.return_code().startswith("R-")
    assert codes.normalize_return_code("r 7k2p4") == "R-7K2P4"
    assert codes.normalize_return_code("7K2P4") == "R-7K2P4"
    assert codes.normalize_return_code("R-1") is None


def test_checkout_takes_packets_off_the_shelf(lot, borrower, profile):
    checkout = services.create_checkout([services.CheckoutLine(lot=lot, packets=2)], borrower=borrower)
    lot.refresh_from_db()
    assert lot.packets_on_hand == 8
    assert checkout.packets == 2
    assert checkout.season == timezone.localdate().year
    loan = checkout.loans.get()
    assert loan.due_on == profile.due_date_for(timezone.localdate())
    assert loan.variety == lot.variety
    assert not loan.is_overdue
    assert checkout.borrower_display == "Maria G."
    assert str(checkout) == checkout.code
    assert str(loan).endswith("× 2")


def test_checkout_by_variety_uses_the_oldest_lot(variety, make_lot):
    year = timezone.localdate().year
    make_lot(variety, harvest_year=year - 1)
    oldest = make_lot(variety, harvest_year=year - 2)
    checkout = services.create_checkout([services.CheckoutLine(variety=variety)])
    assert checkout.loans.get().lot == oldest
    assert checkout.is_anonymous
    assert checkout.borrower_display == "Anonymous"


def test_checkout_limits(lot, profile):
    profile.max_packets_per_visit = 2
    profile.save()
    with pytest.raises(services.LendingError, match="up to 2"):
        services.create_checkout([services.CheckoutLine(lot=lot, packets=3)])
    checkout = services.create_checkout([services.CheckoutLine(lot=lot, packets=3)], enforce_limit=False)
    assert checkout.packets == 3
    with pytest.raises(services.LendingError):
        services.create_checkout([])
    with pytest.raises(services.LendingError):
        services.create_checkout([services.CheckoutLine()])


def test_out_of_stock_variety(variety, make_lot):
    make_lot(variety, packets_on_hand=0)
    with pytest.raises(services.LendingError, match="out of stock"):
        services.create_checkout([services.CheckoutLine(variety=variety)])


def test_shelf_count_never_goes_negative(make_lot, variety):
    lot = make_lot(variety, packets_on_hand=1)
    services.create_checkout([services.CheckoutLine(lot=lot, packets=2)])
    lot.refresh_from_db()
    assert lot.packets_on_hand == 0


def test_checkout_is_idempotent(lot):
    ref = uuid.uuid4()
    first = services.create_checkout([services.CheckoutLine(lot=lot)], client_ref=ref, code="abc-def")
    again = services.create_checkout([services.CheckoutLine(lot=lot)], client_ref=ref)
    assert first.pk == again.pk
    assert first.code == "ABC-DEF"
    lot.refresh_from_db()
    assert lot.packets_on_hand == 9


def test_client_code_collision_gets_a_new_code(lot):
    first = services.create_checkout([services.CheckoutLine(lot=lot)], code="ABC-DEF")
    second = services.create_checkout([services.CheckoutLine(lot=lot)], code="ABC-DEF")
    assert first.code == "ABC-DEF"
    assert second.code != first.code


def test_identify_local_cards(borrower, profile):
    assert services.identify_card(borrower.card_number).borrower == borrower
    assert not services.identify_card("").ok
    assert not services.identify_card("12").ok
    new = services.identify_card("2100099")
    assert new.ok and new.borrower.card_number == "2100099"
    profile.kiosk_auto_register_cards = False
    profile.save()
    result = services.identify_card("2100098")
    assert not result.ok
    assert "recognize" in result.message


def test_open_loans_lookup(lot, borrower):
    checkout = services.create_checkout([services.CheckoutLine(lot=lot)], borrower=borrower)
    assert [loan.checkout for loan in services.open_loans_for(code=checkout.code.lower())] == [checkout]
    assert len(services.open_loans_for(card=borrower.card_number)) == 1
    assert services.open_loans_for() == []
    assert services.open_loans_for(code="nope") == []


def test_seed_return_grades_and_closes_the_loan(lot, borrower):
    checkout = services.create_checkout([services.CheckoutLine(lot=lot)], borrower=borrower)
    loan = checkout.loans.get()
    seed_return = services.submit_return(
        variety=lot.variety,
        loan=loan,
        outcome=SeedReturn.Outcome.SEED,
        harvest_year=timezone.localdate().year,
        answers=GOOD,
        amount="several",
        rating=5,
        grower_notes="  Loved it  ",
        grown_in="Mill Creek",
    )
    loan.refresh_from_db()
    assert loan.status == Loan.Status.RETURNED
    assert seed_return.grade == "A"
    assert seed_return.borrower == borrower
    assert seed_return.status == SeedReturn.Status.SUBMITTED
    assert seed_return.grower_notes == "Loved it"
    assert seed_return.code.startswith("R-")
    assert seed_return.brought_seed
    assert seed_return.grower_display == "Maria G."
    assert str(seed_return).endswith(lot.variety.name)


def test_grow_report_needs_no_intake(lot):
    loan = services.create_checkout([services.CheckoutLine(lot=lot)]).loans.get()
    report = services.submit_return(
        variety=lot.variety,
        loan=loan,
        outcome=SeedReturn.Outcome.NO_SEED,
        harvest_year=2026,
        amount="lots",
        rating=3,
    )
    loan.refresh_from_db()
    assert loan.status == Loan.Status.REPORTED
    assert report.status == SeedReturn.Status.ACCEPTED
    assert report.amount == ""
    assert report.grade == ""
    assert report.grower_display == "Anonymous grower"
    with pytest.raises(services.LendingError):
        services.accept_return(report, packets=1)


def test_return_is_idempotent(variety):
    ref = uuid.uuid4()
    first = services.submit_return(
        variety=variety, outcome="no_seed", harvest_year=2026, client_ref=ref, code="r-abcde"
    )
    again = services.submit_return(variety=variety, outcome="no_seed", harvest_year=2026, client_ref=ref)
    assert first.pk == again.pk
    assert first.code == "R-ABCDE"


def test_accepting_a_return_creates_a_child_lot(lot, borrower, staff_user):
    loan = services.create_checkout([services.CheckoutLine(lot=lot)], borrower=borrower).loans.get()
    seed_return = services.submit_return(
        variety=lot.variety,
        loan=loan,
        outcome="seed",
        harvest_year=2026,
        answers={**GOOD, "neighbors": "near"},
        amount="several",
        grown_in="Old Town",
    )
    assert seed_return.grade == "B"
    new_lot = services.accept_return(
        seed_return, packets=6, seeds_per_packet=20, user=staff_user, notes="Nice"
    )
    assert new_lot.parent == lot
    assert new_lot.status == SeedLot.Status.TESTING
    assert new_lot.source == SeedLot.Source.RETURN
    assert new_lot.grade == "B"
    assert new_lot.grown_in == "Old Town"
    assert new_lot.generation == 2
    seed_return.refresh_from_db()
    assert seed_return.status == SeedReturn.Status.ACCEPTED
    assert seed_return.resulting_lot == new_lot
    assert seed_return.processed_by == staff_user
    with pytest.raises(services.LendingError):
        services.accept_return(seed_return, packets=1)
    with pytest.raises(services.LendingError):
        services.decline_return(seed_return)


def test_grade_c_is_labelled_may_be_crossed(variety):
    seed_return = services.submit_return(variety=variety, outcome="seed", harvest_year=2026, answers=GOOD)
    lot = services.accept_return(seed_return, packets=2, grade="C")
    assert lot.may_be_crossed


def test_rejected_seed_cannot_be_accepted_without_a_new_grade(variety):
    seed_return = services.submit_return(
        variety=variety, outcome="seed", harvest_year=2026, answers={**GOOD, "condition": "damp"}
    )
    assert seed_return.grade == "R"
    with pytest.raises(services.LendingError, match="grade"):
        services.accept_return(seed_return, packets=2)
    services.decline_return(seed_return, notes="Still damp")
    assert seed_return.status == SeedReturn.Status.DECLINED


def test_close_loan(lot):
    loan = services.create_checkout([services.CheckoutLine(lot=lot)]).loans.get()
    services.close_loan(loan)
    assert loan.status == Loan.Status.CLOSED
    assert loan.closed_at is not None
    services.close_loan(loan)  # closing twice is harmless


def test_borrower_display_names(db):
    assert Borrower.objects.create(card_number="  ").card_number is None
    assert Borrower.objects.create(card_number="99887766").display_name == "Card ···7766"
    nameless = Borrower.objects.create()
    assert nameless.display_name == f"Borrower #{nameless.pk}"
    assert nameless.masked_card == "—"
    assert Borrower.objects.create(first_name="Ana").display_name == "Ana"


def test_anonymous_checkout_with_area(lot):
    checkout = Checkout.objects.create(neighborhood="Mill Creek", channel=Channel.DESK)
    assert checkout.borrower_display == "Anonymous (Mill Creek)"
