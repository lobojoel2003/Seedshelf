import json
import uuid

import pytest

from seedshelf.catalog.models import SeedLot
from seedshelf.circulation.models import Borrower, Checkout, Loan, SeedReturn

pytestmark = pytest.mark.django_db

GOOD = {"neighbors": "none", "plants": "8", "true_to_type": "yes", "disease": "healthy", "condition": "dry"}


def post(client, url, data):
    return client.post(url, json.dumps(data), content_type="application/json")


def test_kiosk_requires_enrollment(client, profile):
    response = client.get("/kiosk/")
    assert response.status_code == 403
    assert b"isn't a kiosk yet" in response.content
    response = client.get("/kiosk/api/catalog/")
    assert response.status_code == 403
    assert response.json()["ok"] is False


def test_enrollment_can_be_disabled(client, profile, settings):
    settings.SEEDSHELF_KIOSK_REQUIRE_ENROLLMENT = False
    assert client.get("/kiosk/").status_code == 200


def test_tampered_cookie_is_rejected(client, profile):
    client.cookies["seedshelf_kiosk"] = "Front desk:forged"
    assert client.get("/kiosk/").status_code == 403


def test_enrolled_kiosk_page(kiosk_client):
    response = kiosk_client.get("/kiosk/")
    assert response.status_code == 200
    config = response.context["config"]
    assert config["maxPackets"] == 5
    assert config["urls"]["questions"] == "/kiosk/api/questions/{id}/"
    assert b"Test kiosk" in response.content
    assert response["Cache-Control"].startswith("max-age=0")


def test_enroll_page_and_unenroll(staff_client):
    assert staff_client.get("/kiosk/enroll/").status_code == 200
    staff_client.post("/kiosk/enroll/", {"name": "Branch kiosk"})
    response = staff_client.get("/kiosk/enroll/")
    assert b"Branch kiosk" in response.content
    response = staff_client.post("/kiosk/enroll/", {"action": "unenroll"})
    assert response.status_code == 302
    assert staff_client.cookies["seedshelf_kiosk"].value == ""


def test_manifest_and_service_worker(client, profile):
    manifest = client.get("/kiosk/manifest.webmanifest")
    assert manifest["Content-Type"] == "application/manifest+json"
    data = manifest.json()
    assert data["start_url"] == "/kiosk/"
    assert data["display"] == "fullscreen"
    assert any(icon.get("purpose") == "maskable" for icon in data["icons"])
    worker = client.get("/kiosk/sw.js")
    assert worker["Content-Type"] == "application/javascript"
    assert worker["Service-Worker-Allowed"] == "/kiosk/"
    assert b'"/kiosk/"' in worker.content


def test_catalog_api(kiosk_client, lot, make_lot, make_variety):
    out_of_stock = make_variety(name="Amish Paste")
    make_lot(out_of_stock, packets_on_hand=0)
    data = kiosk_client.get("/kiosk/api/catalog/").json()
    by_name = {item["name"]: item for item in data["varieties"]}
    assert by_name["Cherokee Purple"]["packets"] == 10
    assert by_name["Cherokee Purple"]["lots"] == [lot.code]
    assert by_name["Amish Paste"]["packets"] == 0
    assert data["crops"] == [{"code": "TOM", "name": "Tomato", "emoji": "🍅", "inStock": True}]


def test_identify(kiosk_client, borrower):
    response = post(kiosk_client, "/kiosk/api/identify/", {"card": borrower.card_number})
    assert response.json() == {"ok": True, "name": "Maria"}
    response = post(kiosk_client, "/kiosk/api/identify/", {"card": "x"})
    assert response.status_code == 400
    assert "library card" in response.json()["message"]
    response = kiosk_client.post("/kiosk/api/identify/", "not json", content_type="application/json")
    assert response.status_code == 400


def test_checkout_with_card(kiosk_client, lot, borrower):
    ref = str(uuid.uuid4())
    body = {"clientRef": ref, "code": "K7P-4Q2", "card": borrower.card_number, "items": [{"lot": lot.code}]}
    response = post(kiosk_client, "/kiosk/api/checkout/", body)
    data = response.json()
    assert data["ok"] and data["code"] == "K7P-4Q2"
    assert data["name"] == "Maria"
    assert data["items"][0]["isolation"] == "3 m (10 ft)"
    assert data["due"]
    # Sending again (a kiosk retrying after a dropped connection) changes nothing.
    again = post(kiosk_client, "/kiosk/api/checkout/", body).json()
    assert again["code"] == "K7P-4Q2"
    assert Checkout.objects.count() == 1
    lot.refresh_from_db()
    assert lot.packets_on_hand == 9


def test_anonymous_checkout_by_variety(kiosk_client, lot, profile):
    body = {"neighborhood": "Mill Creek", "items": [{"variety": lot.variety_id, "packets": 2}]}
    data = post(kiosk_client, "/kiosk/api/checkout/", body).json()
    checkout = Checkout.objects.get(code=data["code"])
    assert checkout.is_anonymous
    assert checkout.neighborhood == "Mill Creek"
    assert checkout.packets == 2
    profile.kiosk_allow_anonymous = False
    profile.save()
    response = post(kiosk_client, "/kiosk/api/checkout/", body)
    assert response.status_code == 400
    assert "library card" in response.json()["message"]


def test_checkout_errors(kiosk_client, lot, profile):
    assert post(kiosk_client, "/kiosk/api/checkout/", {"items": []}).status_code == 400
    response = post(kiosk_client, "/kiosk/api/checkout/", {"items": [{"lot": "NOPE-1"}]})
    assert "couldn't find packet" in response.json()["message"]
    response = post(kiosk_client, "/kiosk/api/checkout/", {"items": [{"variety": "x"}]})
    assert response.status_code == 400
    response = post(kiosk_client, "/kiosk/api/checkout/", {"items": [{"lot": lot.code, "packets": 6}]})
    assert "up to 5" in response.json()["message"]
    response = post(kiosk_client, "/kiosk/api/checkout/", {"card": "?", "items": [{"lot": lot.code}]})
    assert response.status_code == 400
    response = post(
        kiosk_client, "/kiosk/api/checkout/", {"items": ["junk", {"lot": lot.code, "packets": "a"}]}
    )
    assert response.json()["ok"]


def test_staff_can_exceed_the_limit_at_the_kiosk(staff_client, lot):
    response = post(staff_client, "/kiosk/api/checkout/", {"items": [{"lot": lot.code, "packets": 8}]})
    assert response.json()["ok"]


def test_loan_lookup(kiosk_client, lot, borrower):
    code = post(
        kiosk_client, "/kiosk/api/checkout/", {"card": borrower.card_number, "items": [{"lot": lot.code}]}
    ).json()["code"]
    loans = post(kiosk_client, "/kiosk/api/loans/", {"code": code.replace("-", "").lower()}).json()["loans"]
    assert loans[0]["name"] == "Cherokee Purple"
    by_card = post(kiosk_client, "/kiosk/api/loans/", {"card": borrower.card_number}).json()["loans"]
    assert len(by_card) == 1
    assert post(kiosk_client, "/kiosk/api/loans/", {}).json()["loans"] == []


def test_questions_api(kiosk_client, make_variety):
    squash = make_variety("SQP", "Delicata")
    data = kiosk_client.get(f"/kiosk/api/questions/{squash.pk}/").json()
    assert data["questions"][0]["key"] == "hand_pollinated"
    assert data["questions"][1]["show_if"] == {"key": "hand_pollinated", "value": "no"}
    assert {o["value"] for o in data["outcomes"]} == {"seed", "no_seed", "failed"}
    assert kiosk_client.get("/kiosk/api/questions/999999/").status_code == 404


def test_return_with_seed(kiosk_client, lot, borrower):
    code = post(
        kiosk_client, "/kiosk/api/checkout/", {"card": borrower.card_number, "items": [{"lot": lot.code}]}
    ).json()["code"]
    loan = Loan.objects.get(checkout__code=code)
    body = {
        "clientRef": str(uuid.uuid4()),
        "code": "R-ABCDE",
        "variety": lot.variety_id,
        "loan": loan.pk,
        "outcome": "seed",
        "answers": GOOD,
        "amount": "several",
        "rating": 5,
        "notes": "Kept going until frost.",
        "grownIn": "Mill Creek",
        "harvestYear": 2026,
    }
    data = post(kiosk_client, "/kiosk/api/return/", body).json()
    assert data["ok"] and data["code"] == "R-ABCDE"
    assert data["grade"] == "A" and data["gradeTitle"] == "Library grade"
    seed_return = SeedReturn.objects.get(code="R-ABCDE")
    assert seed_return.status == SeedReturn.Status.SUBMITTED
    assert seed_return.borrower == borrower
    assert seed_return.loan == loan
    assert seed_return.channel == "kiosk"
    loan.refresh_from_db()
    assert loan.status == Loan.Status.RETURNED
    assert post(kiosk_client, "/kiosk/api/return/", body).json()["code"] == "R-ABCDE"
    assert SeedReturn.objects.count() == 1


def test_return_validation(kiosk_client, lot):
    assert post(kiosk_client, "/kiosk/api/return/", {"variety": "x"}).status_code == 400
    response = post(kiosk_client, "/kiosk/api/return/", {"variety": lot.variety_id, "outcome": "maybe"})
    assert response.status_code == 400
    response = post(
        kiosk_client, "/kiosk/api/return/", {"variety": lot.variety_id, "outcome": "seed", "answers": {}}
    )
    assert set(response.json()["errors"]) >= {"neighbors", "plants"}
    response = post(
        kiosk_client,
        "/kiosk/api/return/",
        {"variety": lot.variety_id, "outcome": "seed", "answers": GOOD, "amount": "bucket"},
    )
    assert "how much" in response.json()["message"]


def test_grow_report_without_a_loan(kiosk_client, lot, borrower):
    body = {
        "variety": lot.variety_id,
        "outcome": "failed",
        "rating": "9",
        "harvestYear": "soon",
        "card": borrower.card_number,
        "loan": "999999",
    }
    data = post(kiosk_client, "/kiosk/api/return/", body).json()
    assert data["ok"] and not data["seed"]
    seed_return = SeedReturn.objects.get(code=data["code"])
    assert seed_return.rating is None
    assert seed_return.borrower == borrower
    assert seed_return.status == SeedReturn.Status.ACCEPTED
    assert Borrower.objects.count() == 1
    assert SeedLot.objects.count() == 1
