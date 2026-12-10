import datetime as dt

import pytest
from django.utils import timezone

from seedshelf.circulation import services
from seedshelf.circulation.models import Checkout
from seedshelf.germination import services as germination
from seedshelf.reports.services import available_seasons, season_report

pytestmark = pytest.mark.django_db

GOOD = {"neighbors": "none", "plants": 8, "true_to_type": "yes", "disease": "healthy", "condition": "dry"}


@pytest.fixture
def season(lot, make_lot, make_variety, borrower):
    year = timezone.localdate().year
    beans = make_variety("BEA", "Kentucky Wonder")
    bean_lot = make_lot(beans)
    checkouts = [
        services.create_checkout(
            [services.CheckoutLine(lot=lot), services.CheckoutLine(lot=bean_lot, packets=2)],
            borrower=borrower,
        ),
        services.create_checkout([services.CheckoutLine(lot=bean_lot)]),
        services.create_checkout([services.CheckoutLine(lot=bean_lot)], borrower=borrower),
    ]
    bean_loans = [loan for c in checkouts for loan in c.loans.all() if loan.lot == bean_lot]
    services.submit_return(
        variety=beans,
        loan=bean_loans[0],
        outcome="seed",
        harvest_year=year,
        answers=GOOD,
        amount="lots",
        rating=5,
        grower_notes="Climbed the fence!",
        grown_in="Old Town",
    )
    services.submit_return(variety=beans, loan=bean_loans[1], outcome="no_seed", harvest_year=year, rating=3)
    seed_return = services.submit_return(
        variety=lot.variety,
        loan=checkouts[0].loans.get(lot=lot),
        outcome="seed",
        harvest_year=year,
        answers={**GOOD, "condition": "damp"},
        amount="packet",
        rating=2,
    )
    services.decline_return(seed_return)
    accepted = services.submit_return(
        variety=beans, outcome="seed", harvest_year=year, answers=GOOD, amount="lots"
    )
    new_lot = services.accept_return(accepted, packets=4)
    germination.complete_test(germination.start_test(new_lot), 5)
    # Last year's checkout should not count.
    old = services.create_checkout([services.CheckoutLine(lot=lot)])
    Checkout.objects.filter(pk=old.pk).update(
        season=year - 1, created_at=timezone.now() - dt.timedelta(days=400)
    )
    return year


def test_season_report(season):
    report = season_report(season, threshold=60)
    assert report.checkouts == 3
    assert report.loans == 4
    assert report.packets_lent == 5
    assert report.borrowers == 1
    assert report.anonymous_visits == 1
    assert report.loans_with_seed_back == 2
    assert report.loans_reported == 1
    assert report.return_rate == 50
    assert report.report_back_rate == 75
    assert report.most_borrowed[0].name == "Kentucky Wonder"
    assert report.most_borrowed[0].packets == 4
    assert report.most_borrowed[0].return_rate == 33
    assert report.max_packets == 4
    assert report.by_crop[0]["lot__variety__crop__name"] == "Bean"
    assert report.returns_received == 3
    assert report.grade_counts == {"A": 2, "B": 0, "C": 0, "R": 1}
    assert report.lots_from_returns == 1
    assert report.packets_from_returns == 4
    assert report.tests_completed == 1
    assert report.average_germination == 50
    assert report.tests_below_threshold == 1
    assert report.thrived[0].name == "Kentucky Wonder"
    assert report.thrived[0].average == 4.0
    assert report.notes[0].grower_notes == "Climbed the fence!"
    assert available_seasons()[:2] == [season, season - 1]


def test_empty_season(db):
    report = season_report(1999)
    assert report.return_rate is None
    assert report.report_back_rate is None
    assert report.average_germination is None
    assert report.max_packets == 0


def test_report_views(staff_client, season):
    response = staff_client.get(f"/staff/reports/?year={season}")
    content = response.content.decode()
    assert "Most borrowed varieties" in content
    assert "Climbed the fence!" in content
    loans = staff_client.get(f"/staff/reports/{season}/loans.csv")
    assert loans["Content-Type"].startswith("text/csv")
    rows = loans.content.decode().strip().splitlines()
    assert rows[0].startswith("receipt,date,channel")
    assert len(rows) == 5
    assert "21000123456789" not in loans.content.decode()  # cards are masked
    returns = staff_client.get(f"/staff/reports/{season}/returns.csv").content.decode()
    assert "Climbed the fence!" in returns
    assert staff_client.get(f"/staff/reports/{season}/other.csv").status_code == 404
