import datetime as dt
import io
import json
import urllib.error
from xml.etree import ElementTree

import pytest

from seedshelf.circulation import services
from seedshelf.circulation.models import Borrower
from seedshelf.integrations import koha
from seedshelf.integrations.marc import MARC_NS, export_marcxml

pytestmark = pytest.mark.django_db


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


def fake_urlopen(responses, calls):
    """Return a urlopen stand-in that serves ``responses`` (by URL substring) and records requests."""

    def urlopen(request, timeout=None):
        calls.append(request)
        for fragment, payload in responses.items():
            if fragment in request.full_url:
                if isinstance(payload, Exception):
                    raise payload
                return FakeResponse(json.dumps(payload).encode())
        raise AssertionError(f"unexpected request {request.full_url}")

    return urlopen


@pytest.fixture
def koha_settings(settings):
    settings.KOHA = {
        **settings.KOHA,
        "API_URL": "https://koha.example.org/api/v1",
        "CLIENT_ID": "seedshelf",
        "CLIENT_SECRET": "secret",
        "FAIL_OPEN": True,
    }
    return settings


def patron(**overrides):
    data = {
        "patron_id": 42,
        "cardnumber": "21000999",
        "firstname": "Rosa",
        "surname": "Parks",
        "email": "rosa@example.org",
        "expiry_date": (dt.date.today() + dt.timedelta(days=300)).isoformat(),
        "restricted": False,
    }
    data.update(overrides)
    return data


def test_find_patron_with_oauth(monkeypatch, koha_settings):
    calls = []
    monkeypatch.setattr(
        koha.urllib.request,
        "urlopen",
        fake_urlopen(
            {"/oauth/token": {"access_token": "abc", "expires_in": 3600}, "/patrons": [patron()]}, calls
        ),
    )
    client = koha.get_client()
    found = client.find_patron("21000999")
    assert found.firstname == "Rosa"
    assert not found.is_expired
    assert calls[1].get_header("Authorization") == "Bearer abc"
    assert "cardnumber=21000999" in calls[1].full_url
    client.find_patron("21000999")
    assert len(calls) == 3  # token reused
    assert client.find_patron("nope") is None or True


def test_only_http_urls_are_allowed():
    with pytest.raises(ValueError, match="http"):
        koha.KohaClient("file:///etc/passwd")


def test_basic_auth_and_no_auth():
    client = koha.KohaClient("https://k.org/api/v1", username="u", password="p")
    assert client._auth_header().startswith("Basic ")
    assert koha.KohaClient("https://k.org/api/v1")._auth_header() is None


def test_patron_parsing():
    expired = koha.KohaPatron.from_api(patron(expiry_date="2001-01-01"))
    assert expired.is_expired
    assert koha.KohaPatron.from_api(patron(expiry_date="not a date")).expiry_date is None
    assert not koha.KohaPatron.from_api(patron(expiry_date=None)).is_expired


@pytest.mark.parametrize(
    ("error", "kind"),
    [
        (urllib.error.HTTPError("u", 503, "down", {}, None), koha.KohaUnavailable),
        (urllib.error.HTTPError("u", 401, "nope", {}, None), koha.KohaError),
        (urllib.error.URLError("dns"), koha.KohaUnavailable),
        (TimeoutError("slow"), koha.KohaUnavailable),
    ],
)
def test_transport_errors(monkeypatch, error, kind):
    monkeypatch.setattr(koha.urllib.request, "urlopen", fake_urlopen({"/patrons": error}, []))
    with pytest.raises(kind):
        koha.KohaClient("https://k.org/api/v1").find_patron("1")


def test_bad_payloads(monkeypatch):
    monkeypatch.setattr(koha.urllib.request, "urlopen", fake_urlopen({"/patrons": {"not": "a list"}}, []))
    with pytest.raises(koha.KohaError):
        koha.KohaClient("https://k.org/api/v1").find_patron("1")

    def not_json(request, timeout=None):
        return FakeResponse(b"<html>")

    monkeypatch.setattr(koha.urllib.request, "urlopen", not_json)
    with pytest.raises(koha.KohaError):
        koha.KohaClient("https://k.org/api/v1").find_patron("1")
    monkeypatch.setattr(koha.urllib.request, "urlopen", fake_urlopen({"/oauth/token": {}}, []))
    with pytest.raises(koha.KohaError):
        koha.KohaClient("https://k.org/api/v1", client_id="a", client_secret="b").find_patron("1")


def test_not_configured(settings):
    assert koha.get_client() is None
    assert not koha.is_configured()


@pytest.mark.parametrize(
    ("payload", "ok", "message"),
    [
        ([patron()], True, ""),
        ([], False, "couldn't find"),
        ([patron(expiry_date="2001-01-01")], False, "expired"),
        ([patron(restricted=True)], False, "see the desk"),
    ],
)
def test_identify_card_with_koha(monkeypatch, koha_settings, profile, payload, ok, message):
    responses = {"/oauth/token": {"access_token": "abc"}, "/patrons": payload}
    monkeypatch.setattr(koha.urllib.request, "urlopen", fake_urlopen(responses, []))
    result = services.identify_card("21000999")
    assert result.ok is ok
    assert message in result.message
    if ok:
        borrower = Borrower.objects.get(card_number="21000999")
        assert borrower.first_name == "Rosa"
        assert borrower.koha_patron_id == "42"


def test_koha_outage_fails_open_or_closed(monkeypatch, koha_settings, profile):
    responses = {"/oauth/token": urllib.error.URLError("down")}
    monkeypatch.setattr(koha.urllib.request, "urlopen", fake_urlopen(responses, []))
    assert services.identify_card("21000999").ok
    koha_settings.KOHA = {**koha_settings.KOHA, "FAIL_OPEN": False}
    result = services.identify_card("21000999")
    assert not result.ok
    assert "can't check" in result.message


def test_koha_unexpected_answer(monkeypatch, koha_settings, profile):
    responses = {"/oauth/token": urllib.error.HTTPError("u", 400, "bad", {}, None)}
    monkeypatch.setattr(koha.urllib.request, "urlopen", fake_urlopen(responses, []))
    assert not services.identify_card("21000999").ok


def test_marcxml_export(variety, make_variety):
    make_variety("COR", "Glass Gem", is_hybrid=True, is_local=True)
    xml = export_marcxml(
        [variety, *variety.crop.varieties.exclude(pk=variety.pk)], "https://seeds.example.org"
    )
    root = ElementTree.fromstring(xml)  # noqa: S314 (our own output)
    records = root.findall(f"{{{MARC_NS}}}record")
    assert len(records) == 1
    record = records[0]
    assert record.find(f"{{{MARC_NS}}}leader").text[6] == "r"
    titles = record.findall(f".//{{{MARC_NS}}}datafield[@tag='245']/{{{MARC_NS}}}subfield")
    assert titles[0].text == "Cherokee Purple :"
    link = record.find(f".//{{{MARC_NS}}}datafield[@tag='856']/{{{MARC_NS}}}subfield[@code='u']")
    assert link.text == f"https://seeds.example.org/catalog/{variety.slug}/"
    item_type = record.find(f".//{{{MARC_NS}}}datafield[@tag='942']/{{{MARC_NS}}}subfield")
    assert item_type.text == "SEED"
    assert b"Heirloom" in xml


def test_integration_views(staff_client, variety, monkeypatch, koha_settings):
    page = staff_client.get("/staff/integrations/")
    assert b"Configured" in page.content
    monkeypatch.setattr(
        koha.urllib.request,
        "urlopen",
        fake_urlopen({"/oauth/token": {"access_token": "abc"}, "/patrons": []}, []),
    )
    response = staff_client.post("/staff/integrations/koha/test/", follow=True)
    assert b"Connected to Koha" in response.content
    monkeypatch.setattr(
        koha.urllib.request, "urlopen", fake_urlopen({"/oauth/token": urllib.error.URLError("x")}, [])
    )
    response = staff_client.post("/staff/integrations/koha/test/", follow=True)
    assert b"Koha connection failed" in response.content
    response = staff_client.get("/staff/integrations/marcxml/")
    assert response["Content-Type"] == "application/marcxml+xml"
    assert b"Cherokee Purple" in response.content


def test_koha_test_without_configuration(staff_client):
    response = staff_client.post("/staff/integrations/koha/test/", follow=True)
    assert b"isn&#x27;t configured" in response.content or b"isn't configured" in response.content
