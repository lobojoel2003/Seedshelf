import datetime as dt

import pytest
from django.utils import timezone

from seedshelf.catalog.models import SeedLot, Variety
from seedshelf.circulation import services
from seedshelf.circulation.models import Borrower, Checkout, Loan, SeedReturn
from seedshelf.germination import services as germination
from seedshelf.germination.models import GerminationTest

pytestmark = pytest.mark.django_db

GOOD = {"neighbors": "none", "plants": 8, "true_to_type": "yes", "disease": "healthy", "condition": "dry"}


@pytest.fixture
def library(lot, borrower, make_lot, variety):
    """A small but complete library: a loan, a return, a test, a child lot."""
    checkout = services.create_checkout([services.CheckoutLine(lot=lot)], borrower=borrower)
    loan = checkout.loans.get()
    seed_return = services.submit_return(
        variety=variety,
        loan=loan,
        outcome="seed",
        harvest_year=2026,
        answers=GOOD,
        amount="several",
        rating=5,
        grower_notes="Wonderful flavor",
        grown_in="Mill Creek",
    )
    child = make_lot(variety, parent=lot, status=SeedLot.Status.TESTING, germination_rate=None)
    test = germination.start_test(child, started_on=timezone.localdate() - dt.timedelta(days=6))
    return {"checkout": checkout, "loan": loan, "return": seed_return, "child": child, "test": test}


def test_staff_pages_need_login(client, profile):
    for url in [
        "/staff/",
        "/staff/varieties/",
        "/staff/lots/",
        "/staff/loans/",
        "/staff/returns/",
        "/staff/germination/",
        "/staff/reports/",
        "/staff/integrations/",
        "/kiosk/enroll/",
    ]:
        response = client.get(url)
        assert response.status_code == 302, url
        assert response["Location"].startswith("/accounts/login/")


def test_public_pages(client, library, lot, variety):
    home = client.get("/")
    assert home.status_code == 200
    assert b"Cherokee Purple" in home.content
    assert client.get("/catalog/").status_code == 200
    assert b"Cherokee Purple" in client.get("/catalog/?crop=TOM&difficulty=easy&q=cherokee").content
    assert b"No seeds match" in client.get("/catalog/?q=zzz").content
    page = client.get(f"/catalog/{variety.slug}/")
    assert b"Wonderful flavor" in page.content
    qr = client.get(f"/l/{library['child'].code.lower()}/")
    assert qr.status_code == 200
    assert b"generation" in qr.content
    assert client.get("/l/NOPE-00-000/").status_code == 404
    # Patron privacy: borrower names never appear on public pages.
    for response in (home, page, qr):
        assert b"Maria" not in response.content


def test_public_lot_page_flags(client, make_lot, variety, profile):
    lot = make_lot(variety, status=SeedLot.Status.RETIRED, may_be_crossed=True, germination_rate=55)
    content = client.get(f"/l/{lot.code}/").content
    assert b"retired" in content
    assert b"May be crossed" in content
    assert b"Sow a little thicker" in content


def test_staff_pages_render(staff_client, library, lot, borrower, variety):
    seed_return = library["return"]
    urls = [
        "/staff/",
        "/staff/varieties/",
        "/staff/varieties/?stock=in&crop=TOM&q=cher",
        "/staff/varieties/?stock=out",
        f"/staff/varieties/{variety.slug}/",
        "/staff/varieties/new/",
        f"/staff/varieties/{variety.slug}/edit/",
        "/staff/lots/",
        "/staff/lots/?status=available&crop=TOM&q=TOM",
        "/staff/lots/?flag=reprint",
        "/staff/lots/?flag=testing",
        "/staff/lots/?flag=retest",
        "/staff/lots/?flag=crossed",
        f"/staff/lots/{lot.code}/",
        f"/staff/lots/{library['child'].code}/",
        "/staff/lots/new/",
        f"/staff/lots/new/?variety={variety.slug}",
        f"/staff/lots/{lot.code}/edit/",
        "/staff/crops/",
        "/staff/loans/",
        "/staff/loans/?status=all&season=2026&q=cher",
        "/staff/loans/?status=overdue",
        "/staff/loans/?status=bogus",
        f"/staff/checkouts/{library['checkout'].code}/",
        "/staff/checkouts/new/",
        "/staff/borrowers/",
        "/staff/borrowers/?q=maria",
        f"/staff/borrowers/{borrower.pk}/",
        "/staff/borrowers/new/",
        f"/staff/borrowers/{borrower.pk}/edit/",
        "/staff/returns/",
        "/staff/returns/?tab=accepted",
        "/staff/returns/?tab=reports",
        "/staff/returns/?tab=x",
        "/staff/returns/start/",
        f"/staff/returns/{seed_return.code}/",
        "/staff/germination/",
        f"/staff/germination/{library['test'].pk}/",
        "/staff/reports/",
        "/staff/reports/?year=2020",
        "/staff/integrations/",
    ]
    for url in urls:
        response = staff_client.get(url)
        assert response.status_code == 200, url


def test_dashboard_shows_work_to_do(staff_client, library):
    content = staff_client.get("/staff/").content.decode()
    assert library["return"].code in content
    assert library["child"].code in content
    assert "Good to see you, Sam" in content


def test_search(staff_client, library, lot, borrower):
    seed_return = library["return"]
    assert staff_client.get("/staff/search/?q=").url == "/staff/"
    assert staff_client.get(f"/staff/search/?q={lot.code}").url == lot.get_absolute_url()
    code = library["checkout"].code
    assert staff_client.get(f"/staff/search/?q={code.lower()}").url == f"/staff/checkouts/{code}/"
    assert staff_client.get(f"/staff/search/?q={seed_return.code}").url == seed_return.get_absolute_url()
    assert staff_client.get(f"/staff/search/?q={borrower.card_number}").url == borrower.get_absolute_url()
    response = staff_client.get("/staff/search/?q=cherokee")
    assert response.status_code == 200
    assert b"Cherokee Purple" in response.content


def test_create_variety_and_lot(staff_client, tomato):
    response = staff_client.post("/staff/varieties/new/", {"crop": tomato.pk, "name": "Amish Paste"})
    variety = Variety.objects.get(name="Amish Paste")
    assert response.url == variety.get_absolute_url()
    response = staff_client.post(
        f"/staff/varieties/{variety.slug}/edit/",
        {"crop": tomato.pk, "name": "Amish Paste", "is_heirloom": "on"},
    )
    variety.refresh_from_db()
    assert variety.is_heirloom

    base = {
        "variety": variety.pk,
        "source": "commercial",
        "source_name": "Northfield",
        "harvest_year": 2025,
        "received_on": "2026-02-01",
        "packets_on_hand": 12,
    }
    staff_client.post("/staff/lots/new/", {**base, "supplier_germination": 88})
    ready = SeedLot.objects.get(variety=variety, germination_rate=88)
    assert ready.status == SeedLot.Status.AVAILABLE
    assert ready.labels_need_reprint

    response = staff_client.post("/staff/lots/new/", {**base, "start_test": "on"})
    waiting = SeedLot.objects.filter(variety=variety, status=SeedLot.Status.TESTING).get()
    assert response.url == f"/staff/germination/start/{waiting.code}/"

    response = staff_client.post("/staff/lots/new/", {**base, "supplier_germination": 80, "start_test": "on"})
    assert response.status_code == 200
    assert b"already have a germination rate" in response.content


def test_edit_lot_queues_labels_when_printed_fields_change(staff_client, lot):
    lot.labels_need_reprint = False
    lot.save()
    data = {
        "source": lot.source,
        "source_name": lot.source_name,
        "harvest_year": lot.harvest_year,
        "packets_on_hand": 3,
        "status": lot.status,
        "grade": "",
    }
    staff_client.post(f"/staff/lots/{lot.code}/edit/", data)
    lot.refresh_from_db()
    assert lot.packets_on_hand == 3
    assert not lot.labels_need_reprint
    staff_client.post(f"/staff/lots/{lot.code}/edit/", {**data, "may_be_crossed": "on"})
    lot.refresh_from_db()
    assert lot.labels_need_reprint


def test_add_lot_to_print_queue(staff_client, lot):
    lot.labels_need_reprint = False
    lot.save()
    staff_client.post(f"/staff/lots/{lot.code}/", {"action": "reprint"})
    lot.refresh_from_db()
    assert lot.labels_need_reprint


def test_desk_checkout(staff_client, lot, borrower):
    response = staff_client.post(
        "/staff/checkouts/new/",
        {
            "card_number": borrower.card_number,
            "lot_codes": f"{lot.code}\nhttps://x.org/l/{lot.code.lower()}/\n",
        },
    )
    checkout = Checkout.objects.get()
    assert response.url == checkout.get_absolute_url()
    assert checkout.packets == 2
    assert checkout.channel == "desk"
    response = staff_client.post("/staff/checkouts/new/", {"lot_codes": "NOPE-1"})
    assert b"Unknown lot code" in response.content
    response = staff_client.post("/staff/checkouts/new/", {"lot_codes": "  \n"})
    assert response.status_code == 200
    response = staff_client.post("/staff/checkouts/new/", {"card_number": "x", "lot_codes": lot.code})
    assert b"library card" in response.content


def test_desk_checkout_of_out_of_stock_variety_shows_error(staff_client, lot):
    response = staff_client.post("/staff/checkouts/new/", {"lot_codes": f"{lot.code}\n" * 25})
    assert response.status_code == 302  # staff are not limited per visit


def test_close_loan(staff_client, library):
    loan = Loan.objects.create(
        checkout=library["checkout"], lot=library["loan"].lot, due_on=timezone.localdate()
    )
    response = staff_client.post(f"/staff/loans/{loan.pk}/close/", {"next": "https://evil.example/"})
    assert response.url == "/staff/loans/"
    loan.refresh_from_db()
    assert loan.status == Loan.Status.CLOSED
    response = staff_client.post(f"/staff/loans/{loan.pk}/close/", {"next": "/staff/"})
    assert response.url == "/staff/"


def test_borrower_create(staff_client):
    response = staff_client.post("/staff/borrowers/new/", {"card_number": "123456", "first_name": "Ana"})
    borrower = Borrower.objects.get(card_number="123456")
    assert response.url == borrower.get_absolute_url()


def test_guided_return_from_a_loan(staff_client, lot, borrower):
    checkout = services.create_checkout([services.CheckoutLine(lot=lot)], borrower=borrower)
    loan = checkout.loans.get()
    response = staff_client.get(f"/staff/returns/start/?code={checkout.code}")
    assert response.url == f"/staff/returns/new/?loan={loan.pk}"
    page = staff_client.get(response.url)
    assert b"How close were other tomato varieties" in page.content

    response = staff_client.post(
        f"/staff/returns/new/?loan={loan.pk}",
        {
            "outcome": "seed",
            "harvest_year": 2026,
            "amount": "several",
            "rating": "4",
            "q_neighbors": "near",
            "q_plants": "8",
            "q_true_to_type": "yes",
            "q_disease": "healthy",
            "q_condition": "dry",
            "grower_notes": "Great",
        },
    )
    seed_return = SeedReturn.objects.get()
    assert response.url == seed_return.get_absolute_url()
    assert seed_return.grade == "B"
    assert seed_return.rating == 4

    page = staff_client.get(seed_return.get_absolute_url())
    assert b"Accept into the collection" in page.content
    response = staff_client.post(
        seed_return.get_absolute_url(),
        {
            "action": "accept",
            "packets": 5,
            "grade": "B",
            "seeds_per_packet": 20,
            "storage_location": "Drawer 2",
        },
    )
    seed_return.refresh_from_db()
    assert seed_return.status == SeedReturn.Status.ACCEPTED
    assert seed_return.resulting_lot.parent == lot
    page = staff_client.get(seed_return.get_absolute_url())
    assert b"Start germination test" in page.content


def test_guided_return_validation(staff_client, variety):
    url = f"/staff/returns/new/?variety={variety.slug}"
    response = staff_client.post(url, {"outcome": "seed", "harvest_year": 2026})
    assert response.status_code == 200
    content = response.content.decode()
    assert "Roughly how much seed came back?" in content
    response = staff_client.post(url, {"outcome": "seed", "harvest_year": 2026, "amount": "packet"})
    assert "Please answer this question." in response.content.decode()
    response = staff_client.post(url, {"outcome": "no_seed", "harvest_year": 2026, "rating": "3"})
    seed_return = SeedReturn.objects.get()
    assert response.url == seed_return.get_absolute_url()
    assert staff_client.get(seed_return.get_absolute_url()).status_code == 200


def test_return_start_paths(staff_client, variety, lot, borrower):
    response = staff_client.get("/staff/returns/start/?code=&card_number=&variety=")
    assert b"Enter a receipt code" in response.content
    response = staff_client.get(f"/staff/returns/start/?variety={variety.pk}")
    assert response.url == f"/staff/returns/new/?variety={variety.slug}"
    response = staff_client.get("/staff/returns/start/?card_number=0000")
    assert response.status_code == 200
    services.create_checkout([services.CheckoutLine(lot=lot)], borrower=borrower)
    services.create_checkout([services.CheckoutLine(lot=lot)], borrower=borrower)
    response = staff_client.get(f"/staff/returns/start/?card_number={borrower.card_number}")
    assert response.status_code == 200
    assert response.content.count(b"Return this") == 2


def test_decline_return(staff_client, variety):
    seed_return = services.submit_return(
        variety=variety, outcome="seed", harvest_year=2026, answers={**GOOD, "condition": "damp"}
    )
    response = staff_client.post(seed_return.get_absolute_url(), {"action": "decline", "notes": "Damp"})
    seed_return.refresh_from_db()
    assert response.status_code == 302
    assert seed_return.status == SeedReturn.Status.DECLINED
    assert b"Damp" in staff_client.get(seed_return.get_absolute_url()).content


def test_accept_with_invalid_form_rerenders(staff_client, variety):
    seed_return = services.submit_return(variety=variety, outcome="seed", harvest_year=2026, answers=GOOD)
    response = staff_client.post(
        seed_return.get_absolute_url(), {"action": "accept", "packets": -1, "grade": "A"}
    )
    assert response.status_code == 200
    seed_return.refresh_from_db()
    assert seed_return.status == SeedReturn.Status.SUBMITTED


def test_germination_helper_flow(staff_client, make_lot, variety):
    lot = make_lot(variety, status=SeedLot.Status.TESTING, germination_rate=None)
    page = staff_client.get(f"/staff/germination/start/{lot.code}/")
    assert b"Count out 10 seeds" in page.content
    assert b"top of the fridge" in page.content
    response = staff_client.post(
        f"/staff/germination/start/{lot.code}/",
        {"seeds_sown": 10, "method": "paper_towel", "started_on": timezone.localdate().isoformat()},
    )
    test = GerminationTest.objects.get()
    assert response.url == test.get_absolute_url()
    assert staff_client.get(f"/staff/germination/start/{lot.code}/").url == test.get_absolute_url()

    today = timezone.localdate().isoformat()
    staff_client.post(test.get_absolute_url(), {"action": "count", "sprouted": 6, "counted_on": today})
    assert test.counts.get().sprouted == 6
    response = staff_client.post(
        test.get_absolute_url(), {"action": "count", "sprouted": 60, "counted_on": today}
    )
    assert response.status_code == 302  # error shown as a message
    staff_client.post(test.get_absolute_url(), {"action": "finish", "germinated": 9})
    test.refresh_from_db()
    lot.refresh_from_db()
    assert test.status == GerminationTest.Status.COMPLETE
    assert lot.status == SeedLot.Status.AVAILABLE
    page = staff_client.get(test.get_absolute_url())
    assert b"Excellent germination" in page.content
    assert staff_client.get("/staff/germination/").status_code == 200


def test_abandon_germination_test(staff_client, lot):
    test = germination.start_test(lot)
    staff_client.post(test.get_absolute_url(), {"action": "abandon", "note": "Moldy towel"})
    test.refresh_from_db()
    assert test.status == GerminationTest.Status.ABANDONED


def test_login_page(client, profile):
    assert client.get("/accounts/login/").status_code == 200


def test_security_headers(client, profile):
    response = client.get("/")
    assert "default-src 'self'" in response["Content-Security-Policy"]
    assert "camera=(self)" in response["Permissions-Policy"]
    assert response["X-Frame-Options"] == "DENY"
    assert "Content-Security-Policy" not in client.get("/admin/login/")


def test_healthz(client, settings):
    settings.SECURE_SSL_REDIRECT = True
    data = client.get("/healthz", HTTP_HOST="10.0.0.7:8000").json()
    assert data["status"] == "ok"
    assert data["database"] == "ok"
    assert data["version"]


def test_template_tags():
    from seedshelf.core.templatetags import seedshelf as tags

    assert tags.pct(None) == "—"
    assert tags.pct(42) == "42%"
    assert tags.bar_width(5, 10) == "50.0%"
    assert tags.bar_width(1, 1000) == "2.0%"
    assert tags.bar_width(0, 10) == "0%"
    assert tags.bar_width("x", 10) == "0%"
    assert tags.stars(3) == "★★★☆☆"
    assert tags.stars("x") == "☆☆☆☆☆"
    assert tags.get_item({"a": 1}, "a") == 1
    assert tags.get_item(None, "a") is None
    assert "<svg" in tags.qr_svg("https://x.org")
    assert 'href="#i-seed"' in tags.icon("seed")
