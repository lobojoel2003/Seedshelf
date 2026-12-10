import datetime as dt

import pytest
from django.utils import timezone

from seedshelf.catalog.models import SeedLot
from seedshelf.germination import services
from seedshelf.germination.models import GerminationTest

pytestmark = pytest.mark.django_db


@pytest.fixture
def testing_lot(make_lot, variety):
    return make_lot(
        variety,
        status=SeedLot.Status.TESTING,
        germination_rate=None,
        germination_tested_on=None,
        labels_need_reprint=False,
    )


def test_schedule_follows_the_crop(testing_lot):
    started = dt.date(2026, 3, 1)
    test = services.start_test(testing_lot, started_on=started)
    # Tomato: first sprouts by day 5, final count by day 10.
    assert test.first_check_on == dt.date(2026, 3, 6)
    assert test.final_check_on == dt.date(2026, 3, 11)
    assert test.check_schedule() == [
        dt.date(2026, 3, 6),
        dt.date(2026, 3, 8),
        dt.date(2026, 3, 10),
        dt.date(2026, 3, 11),
    ]
    assert str(test).startswith("Germination test of TOM-")


def test_only_one_running_test_per_lot(testing_lot):
    services.start_test(testing_lot)
    with pytest.raises(services.GerminationError):
        services.start_test(testing_lot)
    with pytest.raises(services.GerminationError):
        services.start_test(testing_lot.variety.lots.create(harvest_year=2025), seeds_sown=0)


def test_due_and_next_check(testing_lot):
    today = timezone.localdate()
    test = services.start_test(testing_lot, started_on=today - dt.timedelta(days=5))
    assert test.next_check_on == today
    assert test.is_due
    assert test in services.due_tests()
    services.record_count(test, 3)
    assert test.latest_count == 3
    assert test.next_check_on == today + dt.timedelta(days=2)
    assert not test.is_due
    assert test.day_number == 5
    assert not test.ready_to_finish

    fresh = services.start_test(
        SeedLot.objects.create(variety=testing_lot.variety, harvest_year=2025, status="testing"),
        started_on=today,
    )
    assert not fresh.is_due


def test_every_check_recorded_means_finish(testing_lot):
    today = timezone.localdate()
    test = services.start_test(testing_lot, started_on=today - dt.timedelta(days=12))
    for day in test.check_schedule():
        services.record_count(test, 6, counted_on=day)
    assert test.next_check_on is None
    assert test.is_due
    assert test.ready_to_finish


def test_record_count_validation(testing_lot):
    test = services.start_test(testing_lot)
    with pytest.raises(services.GerminationError):
        services.record_count(test, 11)
    with pytest.raises(services.GerminationError):
        services.record_count(test, 2, counted_on=test.started_on - dt.timedelta(days=1))
    services.record_count(test, 2)
    services.record_count(test, 4)  # same day overwrites
    assert test.counts.count() == 1
    assert str(test.counts.get()).endswith("4 sprouted")


def test_completing_a_good_test_puts_the_lot_on_the_shelf(testing_lot, staff_user):
    test = services.start_test(testing_lot)
    result = services.complete_test(test, 9, user=staff_user)
    testing_lot.refresh_from_db()
    assert result.rate == 90
    assert result.interpretation.level == "excellent"
    assert result.status_changed
    assert testing_lot.status == SeedLot.Status.AVAILABLE
    assert testing_lot.germination_rate == 90
    assert testing_lot.labels_need_reprint
    test.refresh_from_db()
    assert test.status == GerminationTest.Status.COMPLETE
    assert test.tested_by == staff_user
    assert test.counts.filter(note="Final count").exists()
    with pytest.raises(services.GerminationError):
        services.complete_test(test, 9)
    with pytest.raises(services.GerminationError):
        services.record_count(test, 1)


def test_poor_germination_retires_the_lot(make_lot, variety, profile):
    lot = make_lot(variety)
    test = services.start_test(lot)
    result = services.complete_test(test, 4)
    lot.refresh_from_db()
    assert result.rate == 40
    assert result.interpretation.level == "poor"
    assert lot.status == SeedLot.Status.RETIRED
    assert lot.germination_rate == 40


def test_complete_validation(testing_lot):
    test = services.start_test(testing_lot)
    with pytest.raises(services.GerminationError):
        services.complete_test(test, 12)


def test_abandon(testing_lot):
    test = services.start_test(testing_lot)
    services.abandon_test(test, note="Towel dried out")
    assert test.status == GerminationTest.Status.ABANDONED
    assert "dried out" in test.notes
    assert test.rate is None
    assert test.next_check_on is None
    assert not test.is_due
    with pytest.raises(services.GerminationError):
        services.abandon_test(test)


@pytest.mark.parametrize(
    ("rate", "level"),
    [(100, "excellent"), (85, "excellent"), (75, "good"), (65, "fair"), (55, "poor"), (0, "poor")],
)
def test_interpret(rate, level):
    assert services.interpret(rate, threshold=60).level == level


def test_interpret_fair_advice():
    assert "2 seeds per plant" in services.interpret(65, threshold=50).advice
    assert "3 seeds per plant" in services.interpret(40, threshold=30).advice


def test_interpret_uses_profile_threshold(profile):
    profile.min_germination_rate = 80
    profile.save()
    assert services.interpret(75).level == "poor"
