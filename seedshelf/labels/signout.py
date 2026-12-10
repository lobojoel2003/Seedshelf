"""A printable paper sign-out sheet for when the kiosk is offline."""

from __future__ import annotations

import io

from reportlab.lib.colors import Color
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.pdfgen.canvas import Canvas

from .render import _safe, label_fonts

COLUMNS = [
    ("Date", 0.9),
    ("Library card # (or ZIP code)", 2.0),
    ("Variety", 2.1),
    ("Lot code (on packet)", 1.4),
    ("Packets", 0.7),
]


def render_signout_sheet(library_name: str, rows: int = 22) -> bytes:
    regular, bold, unicode_font = label_fonts()
    buffer = io.BytesIO()
    height = LETTER[1]
    canvas = Canvas(buffer, pagesize=LETTER)
    canvas.setTitle("Seed sign-out sheet")
    left = 0.45 * inch
    top = height - 0.6 * inch

    canvas.setFont(bold, 16)
    canvas.drawString(left, top, _safe(f"{library_name}: seed sign-out sheet", unicode_font))
    canvas.setFont(regular, 9.5)
    canvas.setFillColor(Color(0.3, 0.3, 0.3))
    canvas.drawString(
        left,
        top - 16,
        "The kiosk is resting. Please write down each packet you take; a volunteer will enter it later.",
    )
    canvas.drawString(
        left,
        top - 29,
        "Grow it, save some seed if you can, and bring it back at the end of the season. Thank you!",
    )

    table_top = top - 50
    row_h = 0.37 * inch
    x = left
    canvas.setFillColor(Color(0.92, 0.94, 0.9))
    canvas.rect(left, table_top - row_h, sum(w for _, w in COLUMNS) * inch, row_h, stroke=0, fill=1)
    canvas.setFillColor(Color(0.1, 0.1, 0.1))
    canvas.setFont(bold, 9)
    for title, col_w in COLUMNS:
        canvas.drawString(x + 5, table_top - row_h + 9, title)
        x += col_w * inch
    canvas.setStrokeColor(Color(0.6, 0.6, 0.6))
    canvas.setLineWidth(0.5)
    total_w = sum(w for _, w in COLUMNS) * inch
    for index in range(rows + 2):
        y = table_top - index * row_h
        canvas.line(left, y, left + total_w, y)
    x = left
    bottom = table_top - (rows + 1) * row_h
    for _, col_w in [*COLUMNS, ("", 0)]:
        canvas.line(x, table_top, x, bottom)
        x += col_w * inch
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()
