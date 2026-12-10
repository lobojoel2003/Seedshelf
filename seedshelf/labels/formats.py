"""Label stock Seedshelf can print on.

Sheet formats match common office label sheets; thermal formats print one
label per page so the printer driver feeds the roll correctly; ZPL is sent
straight to Zebra printers.
"""

from __future__ import annotations

from dataclasses import dataclass

from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.units import inch, mm


@dataclass(frozen=True)
class LabelFormat:
    key: str
    name: str
    kind: str  # "sheet", "thermal" or "zpl"
    label_width: float  # points
    label_height: float
    page_width: float = 0
    page_height: float = 0
    columns: int = 1
    rows: int = 1
    margin_left: float = 0
    margin_top: float = 0
    pitch_x: float = 0
    pitch_y: float = 0
    dpi: int = 203
    description: str = ""

    @property
    def per_page(self) -> int:
        return self.columns * self.rows

    @property
    def is_sheet(self) -> bool:
        return self.kind == "sheet"

    @property
    def extension(self) -> str:
        return "zpl" if self.kind == "zpl" else "pdf"

    @property
    def size_display(self) -> str:
        if self.label_width % (inch / 8) < 0.01:
            return f"{self.label_width / inch:g} × {self.label_height / inch:g} in"
        return f"{self.label_width / mm:.0f} × {self.label_height / mm:.0f} mm"


FORMATS: dict[str, LabelFormat] = {
    fmt.key: fmt
    for fmt in [
        LabelFormat(
            key="avery-5160",
            name="Avery 5160 / 8160 sheet (Letter)",
            kind="sheet",
            label_width=2.625 * inch,
            label_height=1 * inch,
            page_width=LETTER[0],
            page_height=LETTER[1],
            columns=3,
            rows=10,
            margin_left=0.1875 * inch,
            margin_top=0.5 * inch,
            pitch_x=2.75 * inch,
            pitch_y=1 * inch,
            description="30 address labels per page; fits a standard seed envelope.",
        ),
        LabelFormat(
            key="avery-5163",
            name="Avery 5163 / 8163 sheet (Letter)",
            kind="sheet",
            label_width=4 * inch,
            label_height=2 * inch,
            page_width=LETTER[0],
            page_height=LETTER[1],
            columns=2,
            rows=5,
            margin_left=0.15625 * inch,
            margin_top=0.5 * inch,
            pitch_x=4.1875 * inch,
            pitch_y=2 * inch,
            description="10 large labels per page, for jars and bulk bags.",
        ),
        LabelFormat(
            key="avery-l7160",
            name="Avery L7160 sheet (A4)",
            kind="sheet",
            label_width=63.5 * mm,
            label_height=38.1 * mm,
            page_width=A4[0],
            page_height=A4[1],
            columns=3,
            rows=7,
            margin_left=7.21 * mm,
            margin_top=15.15 * mm,
            pitch_x=66.04 * mm,
            pitch_y=38.1 * mm,
            description="21 labels per A4 page.",
        ),
        LabelFormat(
            key="thermal-2.25x1.25",
            name="Thermal roll 2.25 × 1.25 in (Zebra, Rollo, DYMO 30334)",
            kind="thermal",
            label_width=2.25 * inch,
            label_height=1.25 * inch,
            description="One label per page; print at 100% with no scaling.",
        ),
        LabelFormat(
            key="thermal-62x29",
            name="Thermal roll 62 × 29 mm (Brother QL DK-11209)",
            kind="thermal",
            label_width=62 * mm,
            label_height=29 * mm,
            description="One label per page; print at 100% with no scaling.",
        ),
        LabelFormat(
            key="zpl-2.25x1.25",
            name="ZPL for Zebra printers, 2.25 × 1.25 in at 203 dpi",
            kind="zpl",
            label_width=2.25 * inch,
            label_height=1.25 * inch,
            dpi=203,
            description="Raw ZPL; send it to the printer with the Zebra Setup Utility or lp -o raw.",
        ),
    ]
}

DEFAULT_FORMAT = "avery-5160"


def get_format(key: str | None) -> LabelFormat:
    return FORMATS.get(key or "", FORMATS[DEFAULT_FORMAT])
