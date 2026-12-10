"""Render packet labels as PDF (sheet and thermal stock) or ZPL (Zebra printers)."""

from __future__ import annotations

import io
import logging
from collections.abc import Iterable
from functools import lru_cache
from pathlib import Path

import segno
from django.conf import settings
from reportlab.lib.colors import Color, black, white
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from .content import LabelContent
from .formats import LabelFormat

logger = logging.getLogger(__name__)

INK = Color(0.11, 0.13, 0.11)
MUTED = Color(0.33, 0.36, 0.33)

FONT_CANDIDATES = [
    (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ),
    ("/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
    ("/Library/Fonts/Arial Unicode.ttf", "/Library/Fonts/Arial Unicode.ttf"),
    ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
]


@lru_cache(maxsize=1)
def label_fonts() -> tuple[str, str, bool]:
    """(regular, bold, is_unicode). Prefers a TrueType font so any script prints."""
    candidates = []
    if settings.SEEDSHELF_LABEL_FONT:
        candidates.append(
            (
                settings.SEEDSHELF_LABEL_FONT,
                settings.SEEDSHELF_LABEL_FONT_BOLD or settings.SEEDSHELF_LABEL_FONT,
            )
        )
    candidates.extend(FONT_CANDIDATES)
    for regular, bold in candidates:
        if Path(regular).is_file() and Path(bold).is_file():
            try:
                pdfmetrics.registerFont(TTFont("SeedshelfSans", regular))
                pdfmetrics.registerFont(TTFont("SeedshelfSans-Bold", bold))
            except Exception:  # pragma: no cover - a broken font file
                logger.warning("Could not load label font %s", regular, exc_info=True)
                continue
            return "SeedshelfSans", "SeedshelfSans-Bold", True
    return "Helvetica", "Helvetica-Bold", False


def _safe(text: str, unicode_font: bool) -> str:
    if unicode_font:
        return text
    return text.encode("cp1252", errors="replace").decode("cp1252")


def _fit(canvas: Canvas, text: str, font: str, size: float, min_size: float, width: float):
    """Shrink ``text`` to fit ``width``; truncate with an ellipsis as a last resort."""
    while size > min_size and canvas.stringWidth(text, font, size) > width:
        size -= 0.25
    if canvas.stringWidth(text, font, size) <= width:
        return text, size
    while text and canvas.stringWidth(text + "…", font, size) > width:
        text = text[:-1]
    return text.rstrip() + "…", size


def draw_qr(canvas: Canvas, data: str, x: float, y: float, size: float) -> None:
    """Draw a QR code as vector rectangles (sharp at any printer resolution)."""
    qr = segno.make(data, error="m")
    matrix = [list(row) for row in qr.matrix]
    modules = len(matrix)
    cell = size / modules
    canvas.saveState()
    canvas.setFillColor(black)
    for row_index, row in enumerate(matrix):
        top = y + size - (row_index + 1) * cell
        run_start = None
        for col_index, dark in enumerate([*row, 0]):
            if dark and run_start is None:
                run_start = col_index
            elif not dark and run_start is not None:
                canvas.rect(x + run_start * cell, top, (col_index - run_start) * cell, cell, stroke=0, fill=1)
                run_start = None
    canvas.restoreState()


def draw_label(canvas: Canvas, label: LabelContent, x: float, y: float, w: float, h: float) -> None:
    regular, bold, unicode_font = label_fonts()
    scale = min(h / 72, w / 189 * 1.15, 2.0)
    pad = max(4.0, min(w, h) * 0.07)
    qr_size = min(h - 2 * pad, w * 0.42)
    draw_qr(canvas, label.qr_url, x + pad, y + (h - qr_size) / 2, qr_size)

    text_x = x + pad + qr_size + pad * 0.9
    text_w = x + w - pad - text_x
    small = 6.2 * scale
    title_max = 11.5 * scale

    # Lines from the top down.
    cursor = y + h - pad
    canvas.setFillColor(MUTED)
    library, size = _fit(
        canvas, _safe(label.library.upper(), unicode_font), regular, small * 0.92, 4.5, text_w
    )
    cursor -= size
    canvas.setFont(regular, size)
    canvas.drawString(text_x, cursor, library)

    canvas.setFillColor(INK)
    title, size = _fit(canvas, _safe(label.variety, unicode_font), bold, title_max, 6.5, text_w)
    cursor -= size * 1.18
    canvas.setFont(bold, size)
    canvas.drawString(text_x, cursor, title)

    lines = [
        (f"{label.crop} · {label.botanical}", MUTED),
        (label.detail_line, INK),
        (label.germination, INK),
    ]
    for text, color in lines:
        fitted, size = _fit(canvas, _safe(text, unicode_font), regular, small, 4.5, text_w)
        cursor -= size * 1.3
        canvas.setFillColor(color)
        canvas.setFont(regular, size)
        canvas.drawString(text_x, cursor, fitted)

    # Lot code and, when it applies, the "may be crossed" flag.
    cursor -= small * 1.45
    canvas.setFillColor(INK)
    canvas.setFont(bold, small * 1.05)
    canvas.drawString(text_x, cursor, label.code)
    if label.may_be_crossed:
        flag = "MAY BE CROSSED"
        code_w = canvas.stringWidth(label.code, bold, small * 1.05)
        flag_size = small * 0.82
        flag_w = canvas.stringWidth(flag, bold, flag_size) + 4
        flag_x = text_x + code_w + 4
        if flag_x + flag_w <= x + w - pad:
            canvas.setFillColor(INK)
            canvas.roundRect(flag_x, cursor - 1.6, flag_w, flag_size + 3, 1.5, stroke=0, fill=1)
            canvas.setFillColor(white)
            canvas.setFont(bold, flag_size)
            canvas.drawString(flag_x + 2, cursor, flag)

    if label.footer and cursor - small * 1.2 >= y + pad * 0.6:
        footer, size = _fit(canvas, _safe(label.footer, unicode_font), regular, small * 0.85, 4.2, text_w)
        canvas.setFillColor(MUTED)
        canvas.setFont(regular, size)
        canvas.drawString(text_x, y + pad * 0.75, footer)


def render_pdf(
    labels: Iterable[LabelContent], fmt: LabelFormat, *, skip: int = 0, outline: bool = False
) -> bytes:
    """Lay labels out on sheet stock (``skip`` leaves used positions blank) or one per page."""
    buffer = io.BytesIO()
    labels = list(labels)
    page_size = (fmt.page_width, fmt.page_height) if fmt.is_sheet else (fmt.label_width, fmt.label_height)
    canvas = Canvas(buffer, pagesize=page_size, pageCompression=1)
    canvas.setTitle("Seedshelf packet labels")
    canvas.setAuthor("Seedshelf")
    canvas.setCreator("Seedshelf")

    if not labels:
        canvas.showPage()
        canvas.save()
        return buffer.getvalue()

    if fmt.is_sheet:
        skip = max(0, min(skip, fmt.per_page - 1))
        for index, label in enumerate(labels):
            position = index + skip
            slot = position % fmt.per_page
            if position and slot == 0:
                canvas.showPage()
            column, row = slot % fmt.columns, slot // fmt.columns
            x = fmt.margin_left + column * fmt.pitch_x
            y = fmt.page_height - fmt.margin_top - row * fmt.pitch_y - fmt.label_height
            if outline:
                canvas.setStrokeColor(Color(0.8, 0.8, 0.8))
                canvas.setLineWidth(0.3)
                canvas.roundRect(x, y, fmt.label_width, fmt.label_height, 6, stroke=1, fill=0)
            draw_label(canvas, label, x, y, fmt.label_width, fmt.label_height)
    else:
        for index, label in enumerate(labels):
            if index:
                canvas.showPage()
            draw_label(canvas, label, 0, 0, fmt.label_width, fmt.label_height)
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def _zpl_text(text: str) -> str:
    # ^ and ~ are ZPL command prefixes; keep them out of field data.
    return text.replace("^", " ").replace("~", " ").replace("\n", " ")


def _zpl_field(x: int, y: int, size: int, width: int, lines: int, text: str) -> str:
    """A scalable-font text block, wrapped to ``width`` dots over at most ``lines`` lines."""
    return f"^FO{x},{y}^A0N,{size},{size}^FB{width},{lines},0,L,0^FD{_zpl_text(text)}^FS"


def render_zpl(labels: Iterable[LabelContent], fmt: LabelFormat) -> str:
    """ZPL II for Zebra printers. Uses the scalable font and UTF-8 (^CI28)."""
    dots_per_point = fmt.dpi / 72
    width = round(fmt.label_width * dots_per_point)
    height = round(fmt.label_height * dots_per_point)
    pad = round(height * 0.06)
    blocks = []
    for label in labels:
        modules = segno.make(label.qr_url, error="m").symbol_size(border=0)[0]
        magnification = max(1, min(10, (height - 2 * pad) // modules))
        qr_size = modules * magnification
        text_x = pad + qr_size + pad
        text_w = width - text_x - pad
        line = round(height * 0.085)
        title = round(height * 0.12)
        y = pad
        library_size = round(line * 0.85)
        parts = [
            "^XA",
            "^CI28",
            f"^PW{width}",
            f"^LL{height}",
            "^LH0,0",
            f"^FO{pad},{max(0, (height - qr_size) // 2 - 10)}^BQN,2,{magnification}^FDMA,{label.qr_url}^FS",
            _zpl_field(text_x, y, library_size, text_w, 1, label.library.upper()),
        ]
        y += round(line * 1.05)
        parts.append(_zpl_field(text_x, y, title, text_w, 2, label.variety))
        y += round(title * 1.15) * (2 if len(label.variety) > 18 else 1)
        for text in [f"{label.crop} · {label.botanical}", label.detail_line, label.germination]:
            parts.append(_zpl_field(text_x, y, line, text_w, 1, text))
            y += round(line * 1.2)
        code = label.code + ("  MAY BE CROSSED" if label.may_be_crossed else "")
        parts.append(_zpl_field(text_x, y, round(line * 1.1), text_w, 1, code))
        parts.append("^PQ1")
        parts.append("^XZ")
        blocks.append("\n".join(parts))
    return "\n".join(blocks) + ("\n" if blocks else "")
