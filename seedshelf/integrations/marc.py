"""Export varieties as MARCXML so seed can appear in the library catalog (OPAC)."""

from __future__ import annotations

from collections.abc import Iterable
from xml.etree.ElementTree import Element, SubElement, tostring

from django.conf import settings

from seedshelf.catalog.models import Variety

MARC_NS = "http://www.loc.gov/MARC21/slim"
# Record type "r" (three-dimensional artifact), bibliographic level "m".
LEADER = "00000nrm a2200000 i 4500"


def _datafield(record: Element, tag: str, subfields: list[tuple[str, str]], ind1=" ", ind2=" "):
    subfields = [(code, value) for code, value in subfields if value]
    if not subfields:
        return
    field = SubElement(record, "datafield", tag=tag, ind1=ind1, ind2=ind2)
    for code, value in subfields:
        SubElement(field, "subfield", code=code).text = value


def variety_record(variety: Variety, base_url: str = "") -> Element:
    crop = variety.crop
    record = Element("record")
    SubElement(record, "leader").text = LEADER
    SubElement(record, "controlfield", tag="001").text = f"seedshelf-variety-{variety.pk}"
    SubElement(record, "controlfield", tag="003").text = "Seedshelf"
    _datafield(
        record,
        "245",
        [("a", f"{variety.name} :"), ("b", f"{crop.short_name.lower()} seed ({crop.botanical_name}).")],
        ind1="0",
        ind2="0",
    )
    _datafield(record, "300", [("a", "1 seed packet")])
    _datafield(record, "336", [("a", "three-dimensional form"), ("b", "tdf"), ("2", "rdacontent")])
    saving = (
        f"Seed saving: {crop.get_difficulty_display().lower()}; "
        f"{crop.get_pollination_display().lower()}; isolate {crop.isolation_display} "
        f"from {crop.cross_group}."
    )
    _datafield(record, "500", [("a", saving)])
    if variety.days_to_maturity:
        _datafield(record, "500", [("a", f"About {variety.days_to_maturity} days to maturity.")])
    _datafield(record, "520", [("a", variety.description)])
    _datafield(record, "650", [("a", "Seeds.")], ind2="4")
    _datafield(record, "650", [("a", f"{crop.short_name}.")], ind2="4")
    keywords = [
        label
        for flag, label in [
            (variety.is_heirloom, "Heirloom"),
            (variety.is_local, "Locally adapted"),
            (variety.is_hybrid, "Hybrid"),
        ]
        if flag
    ]
    for keyword in keywords:
        _datafield(record, "653", [("a", keyword)])
    if base_url:
        _datafield(
            record,
            "856",
            [("u", f"{base_url}{variety.get_public_url()}"), ("z", "Availability and growing notes")],
            ind1="4",
            ind2="0",
        )
    _datafield(record, "942", [("c", settings.KOHA["ITEM_TYPE"])])
    return record


def export_marcxml(varieties: Iterable[Variety], base_url: str = "") -> bytes:
    collection = Element("collection", xmlns=MARC_NS)
    for variety in varieties:
        collection.append(variety_record(variety, base_url))
    return tostring(collection, encoding="utf-8", xml_declaration=True)
