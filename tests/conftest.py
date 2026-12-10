from __future__ import annotations

import datetime as dt

import pytest
from django.utils import timezone

from seedshelf.catalog.models import Crop, SeedLot, Variety
from seedshelf.circulation import kiosk
from seedshelf.circulation.models import Borrower
from seedshelf.core.models import LibraryProfile


@pytest.fixture
def profile(db) -> LibraryProfile:
    profile = LibraryProfile.get()
    profile.name = "Test Seed Library"
    profile.save()
    return profile


@pytest.fixture
def tomato(db) -> Crop:
    return Crop.objects.get(code="TOM")


@pytest.fixture
def squash(db) -> Crop:
    return Crop.objects.get(code="SQP")


@pytest.fixture
def corn(db) -> Crop:
    return Crop.objects.get(code="COR")


@pytest.fixture
def make_variety(db):
    def make(crop_code: str = "TOM", name: str = "Cherokee Purple", **kwargs) -> Variety:
        return Variety.objects.create(crop=Crop.objects.get(code=crop_code), name=name, **kwargs)

    return make


@pytest.fixture
def variety(make_variety) -> Variety:
    return make_variety(description="Dusky purple beefsteak.", days_to_maturity=80, is_heirloom=True)


@pytest.fixture
def make_lot(db):
    def make(variety: Variety, **kwargs) -> SeedLot:
        defaults = {
            "harvest_year": timezone.localdate().year - 1,
            "packets_on_hand": 10,
            "status": SeedLot.Status.AVAILABLE,
            "germination_rate": 90,
            "germination_tested_on": timezone.localdate() - dt.timedelta(days=30),
            "source_name": "Northfield Seed Co.",
        }
        defaults.update(kwargs)
        return SeedLot.objects.create(variety=variety, **defaults)

    return make


@pytest.fixture
def lot(make_lot, variety) -> SeedLot:
    return make_lot(variety)


@pytest.fixture
def borrower(db) -> Borrower:
    return Borrower.objects.create(card_number="21000123456789", first_name="Maria", last_name="Gomez")


@pytest.fixture
def staff_user(django_user_model):
    return django_user_model.objects.create_user(
        "volunteer", "volunteer@example.org", "a-good-long-password", first_name="Sam", is_staff=True
    )


@pytest.fixture
def staff_client(client, staff_user, profile):
    client.force_login(staff_user)
    return client


@pytest.fixture
def kiosk_client(client, profile, staff_user):
    """A device enrolled as a kiosk, with nobody signed in."""
    client.force_login(staff_user)
    response = client.post("/kiosk/enroll/", {"name": "Test kiosk"})
    assert response.status_code == 302
    enrollment = client.cookies[kiosk.COOKIE_NAME].value
    client.logout()  # clears every cookie, so put the enrollment back
    client.cookies[kiosk.COOKIE_NAME] = enrollment
    return client
