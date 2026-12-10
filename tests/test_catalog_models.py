import datetime as dt

import pytest
from django.utils import timezone

from seedshelf.catalog.models import Crop, SeedLot, Variety, format_distance
from seedshelf.core.models import LibraryProfile

pytestmark = pytest.mark.django_db


def test_crop_reference_data_is_loaded():
    assert Crop.objects.count() >= 20
    tomato = Crop.objects.get(code="TOM")
    assert tomato.pollination == Crop.Pollination.SELF
    corn = Crop.objects.get(code="COR")
    assert corn.pollination == Crop.Pollination.WIND
    assert corn.min_plants >= 100
    for crop in Crop.objects.all():
        assert crop.germ_days_min <= crop.germ_days_max
        assert crop.germ_temp_c_min <= crop.germ_temp_c_max
        assert crop.cross_group


@pytest.mark.parametrize(
    ("meters", "expected"),
    [
        (0, "no isolation needed"),
        (3, "3 m (10 ft)"),
        (15, "15 m (50 ft)"),
        (45, "45 m (150 ft)"),
        (150, "150 m (500 ft)"),
        (800, "800 m (½ mile)"),
        (1600, "1.6 km (1 mile)"),
        (3200, "3.2 km (2 miles)"),
    ],
)
def test_format_distance(meters, expected):
    assert format_distance(meters) == expected


def test_crop_display_helpers(tomato):
    assert tomato.germ_temp_display == "21–29 °C (70–84 °F)"
    assert Crop.objects.get(code="SQP").short_name == "Summer squash & pumpkin"
    assert str(tomato) == "Tomato"


def test_variety_slug_is_unique(make_variety):
    first = make_variety(name="Cherokee Purple")
    second = Variety.objects.create(crop=first.crop, name="Cherokee Purple ")
    assert first.slug == "cherokee-purple-tomato"
    assert second.slug != first.slug
    assert str(first) == "Cherokee Purple (Tomato)"


def test_lot_codes_are_sequential_per_crop_and_year(variety, make_lot):
    year = timezone.localdate().year - 1
    first = make_lot(variety, harvest_year=year)
    second = make_lot(variety, harvest_year=year)
    other_year = make_lot(variety, harvest_year=year - 1)
    suffix = f"{year % 100:02d}"
    assert first.code == f"TOM-{suffix}-001"
    assert second.code == f"TOM-{suffix}-002"
    assert other_year.code.endswith("-001")
    first.notes = "edited"
    first.save()
    first.refresh_from_db()
    assert first.code == f"TOM-{suffix}-001"


def test_variety_stock_counts_only_available_lots(variety, make_lot):
    make_lot(variety, packets_on_hand=5)
    make_lot(variety, packets_on_hand=7, status=SeedLot.Status.TESTING)
    make_lot(variety, packets_on_hand=0)
    assert variety.packets_on_shelf == 5
    annotated = Variety.objects.with_stock().get(pk=variety.pk)
    assert annotated.packets_available == 5
    assert list(Variety.objects.in_stock()) == [variety]


def test_next_lot_for_checkout_prefers_oldest_seed(variety, make_lot):
    year = timezone.localdate().year
    newer = make_lot(variety, harvest_year=year - 1)
    older = make_lot(variety, harvest_year=year - 3)
    assert variety.next_lot_for_checkout() == older
    older.packets_on_hand = 0
    older.save()
    assert variety.next_lot_for_checkout() == newer


def test_lineage_and_generation(variety, make_lot):
    grandparent = make_lot(variety)
    parent = make_lot(variety, parent=grandparent)
    child = make_lot(variety, parent=parent)
    assert child.generation == 3
    assert child.lineage() == [grandparent, parent, child]
    assert grandparent.generation == 1


def test_viability_and_retest(variety, make_lot, profile):
    today = timezone.localdate()
    old = make_lot(variety, harvest_year=today.year - 6)
    assert old.past_viability
    fresh = make_lot(variety, harvest_year=today.year)
    assert not fresh.past_viability
    stale = make_lot(variety, germination_tested_on=today - dt.timedelta(days=500))
    assert stale.retest_due
    untested = make_lot(variety, germination_rate=None, germination_tested_on=None)
    assert untested.retest_due
    assert untested.germination_display == "Not yet tested"
    assert not fresh.retest_due
    retired = make_lot(variety, status=SeedLot.Status.RETIRED, germination_tested_on=None)
    assert not retired.retest_due


def test_lot_helpers(variety, make_lot):
    lot = make_lot(variety, germination_rate=50, source_name="")
    assert lot.estimated_seeds_needed(3) == 6
    assert lot.source_display == "Donation"
    assert lot.is_lendable
    assert make_lot(variety, germination_rate=None).estimated_seeds_needed() is None
    assert str(lot).endswith("Cherokee Purple")
    assert lot.get_public_url() == f"/l/{lot.code}/"


def test_library_profile_is_a_singleton(db):
    profile = LibraryProfile.get()
    profile.name = "Elm Street Seeds"
    profile.save()
    LibraryProfile(name="Another").save()
    assert LibraryProfile.objects.count() == 1
    assert str(LibraryProfile.get()) == "Another"


@pytest.mark.parametrize(
    ("borrowed", "due"),
    [
        (dt.date(2026, 4, 2), dt.date(2026, 11, 30)),
        (dt.date(2026, 11, 30), dt.date(2026, 11, 30)),
        (dt.date(2026, 12, 5), dt.date(2027, 11, 30)),
    ],
)
def test_due_date(db, borrowed, due):
    assert LibraryProfile.get().due_date_for(borrowed) == due
