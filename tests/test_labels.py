import io
import re

import pytest
from django.utils import timezone

from seedshelf.catalog.models import SeedLot
from seedshelf.labels import render
from seedshelf.labels.content import label_for, public_base_url
from seedshelf.labels.formats import DEFAULT_FORMAT, FORMATS, get_format
from seedshelf.labels.signout import render_signout_sheet

pytestmark = pytest.mark.django_db


def page_count(pdf: bytes) -> int:
    return len(re.findall(rb"/Type /Page[^s]", pdf))


@pytest.fixture
def labels(lot):
    return [label_for(lot, "https://seeds.example.org")]


def test_label_content(lot, make_lot, variety, profile):
    label = label_for(lot, "https://seeds.example.org")
    assert label.qr_url == f"https://seeds.example.org/l/{lot.code}/"
    assert label.variety == "Cherokee Purple"
    assert label.germination.startswith("Germination 90% (")
    assert label.library == "Test Seed Library"
    assert label.detail_line.endswith("Northfield Seed Co.")
    untested = make_lot(variety, germination_rate=None, germination_tested_on=None)
    assert label_for(untested, "").germination == "Germination: not yet tested"
    undated = make_lot(variety, germination_rate=70, germination_tested_on=None)
    assert label_for(undated, "").germination == "Germination 70%"
    returned = make_lot(variety, source=SeedLot.Source.RETURN, grown_in="Mill Creek")
    assert label_for(returned, "").detail_line.endswith("grown in Mill Creek")


def test_public_base_url_precedence(profile, settings, rf):
    request = rf.get("/", HTTP_HOST="testserver")
    assert public_base_url(request) == "http://testserver"
    assert public_base_url() == ""
    settings.SEEDSHELF_PUBLIC_URL = "https://setting.example.org"
    assert public_base_url(request) == "https://setting.example.org"
    profile.public_url = "https://profile.example.org/"
    profile.save()
    assert public_base_url(request) == "https://profile.example.org"


def test_formats():
    assert get_format("nope").key == DEFAULT_FORMAT
    sheet = FORMATS["avery-5160"]
    assert sheet.per_page == 30
    assert sheet.is_sheet and sheet.extension == "pdf"
    assert sheet.size_display == "2.625 × 1 in"
    assert FORMATS["thermal-62x29"].size_display == "62 × 29 mm"
    assert FORMATS["zpl-2.25x1.25"].extension == "zpl"
    # Sheet layouts must fit on the page.
    for fmt in FORMATS.values():
        if fmt.is_sheet:
            right = fmt.margin_left + (fmt.columns - 1) * fmt.pitch_x + fmt.label_width
            bottom = fmt.margin_top + (fmt.rows - 1) * fmt.pitch_y + fmt.label_height
            assert right <= fmt.page_width + 0.5
            assert bottom <= fmt.page_height + 0.5


@pytest.mark.parametrize("key", [key for key, fmt in FORMATS.items() if fmt.kind != "zpl"])
def test_every_pdf_format_renders(labels, key):
    pdf = render.render_pdf(labels * 3, FORMATS[key], skip=2, outline=True)
    assert pdf.startswith(b"%PDF")
    assert len(pdf) > 1000


def test_sheet_pagination_and_skip(labels):
    fmt = FORMATS["avery-5160"]
    one_page = render.render_pdf(labels * 30, fmt)
    two_pages = render.render_pdf(labels * 30, fmt, skip=1)
    assert page_count(two_pages) == page_count(one_page) + 1
    thermal = render.render_pdf(labels * 4, FORMATS["thermal-2.25x1.25"])
    assert page_count(thermal) == 4
    assert render.render_pdf([], fmt).startswith(b"%PDF")


def test_may_be_crossed_flag_and_long_names(make_lot, make_variety):
    variety = make_variety(name="An Extraordinarily Long Heirloom Variety Name That Will Not Fit")
    lot = make_lot(variety, may_be_crossed=True)
    pdf = render.render_pdf([label_for(lot, "https://x.org")], FORMATS["avery-5160"])
    assert pdf.startswith(b"%PDF")


def test_text_fitting_truncates():
    from reportlab.pdfgen.canvas import Canvas

    canvas = Canvas(io.BytesIO())
    text, size = render._fit(canvas, "A" * 200, "Helvetica", 10, 6, 50)
    assert text.endswith("…")
    assert size == 6
    text, size = render._fit(canvas, "Short", "Helvetica", 10, 6, 500)
    assert (text, size) == ("Short", 10)


def test_safe_text_for_latin_fonts():
    assert render._safe("Jalapeño 辣椒", unicode_font=False) == "Jalapeño ??"
    assert render._safe("辣椒", unicode_font=True) == "辣椒"


def test_label_fonts_fall_back_to_helvetica(settings, monkeypatch):
    render.label_fonts.cache_clear()
    monkeypatch.setattr(render, "FONT_CANDIDATES", [])
    settings.SEEDSHELF_LABEL_FONT = "/nonexistent/font.ttf"
    try:
        assert render.label_fonts() == ("Helvetica", "Helvetica-Bold", False)
    finally:
        render.label_fonts.cache_clear()


def test_zpl(labels, make_lot, variety):
    crossed = label_for(make_lot(variety, may_be_crossed=True, source_name="A^B~C"), "https://x.org")
    zpl = render.render_zpl([*labels, crossed], FORMATS["zpl-2.25x1.25"])
    assert zpl.count("^XA") == 2 and zpl.count("^XZ") == 2
    assert "^CI28" in zpl
    assert "^PW457" in zpl and "^LL254" in zpl
    assert f"^FDMA,https://seeds.example.org/l/{labels[0].code}/^FS" in zpl
    assert "MAY BE CROSSED" in zpl
    assert "A B C" in zpl
    assert render.render_zpl([], FORMATS["zpl-2.25x1.25"]) == ""


def test_signout_sheet():
    pdf = render_signout_sheet("Elm Street Seeds")
    assert pdf.startswith(b"%PDF")


def test_label_views(staff_client, lot, make_lot, variety):
    other = make_lot(variety, labels_need_reprint=True)
    response = staff_client.get("/staff/labels/")
    assert response.status_code == 200
    assert other.code in response.content.decode()

    response = staff_client.get(f"/staff/labels/?lot={lot.code}")
    assert lot.code in response.content.decode()

    response = staff_client.get(
        f"/staff/labels/print/?lot={lot.code}&copies-{lot.code}=3&lot=NOPE&format=avery-5160&skip=x"
    )
    assert response["Content-Type"] == "application/pdf"
    assert "inline" in response["Content-Disposition"]

    response = staff_client.get(
        f"/staff/labels/print/?lot={lot.code}&copies-{lot.code}=bad&format=zpl-2.25x1.25"
    )
    assert response["Content-Type"].startswith("text/plain")
    assert "attachment" in response["Content-Disposition"]
    assert response.content.decode().count("^XA") == 1

    response = staff_client.get("/staff/labels/print/?format=avery-5160")
    assert response.status_code == 302

    response = staff_client.post("/staff/labels/printed/", {"lot": [other.code]})
    assert response.status_code == 302
    other.refresh_from_db()
    assert not other.labels_need_reprint

    response = staff_client.get("/staff/labels/sign-out-sheet.pdf")
    assert response.content.startswith(b"%PDF")


def test_label_copies_are_capped(staff_client, lot, monkeypatch):
    from seedshelf.labels import views

    monkeypatch.setattr(views, "MAX_LABELS", 25)
    response = staff_client.get(
        f"/staff/labels/print/?lot={lot.code}&copies-{lot.code}=99999&format=thermal-62x29"
    )
    assert response.status_code == 200
    assert page_count(response.content) == 25


def test_labels_require_login(client, lot):
    assert client.get("/staff/labels/").status_code == 302
    assert timezone.now()
