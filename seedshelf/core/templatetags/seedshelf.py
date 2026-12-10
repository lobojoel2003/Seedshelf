"""Small template helpers used across Seedshelf pages."""

from __future__ import annotations

from urllib.parse import urlencode

import segno
from django import template
from django.utils.html import format_html
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def icon(name: str, extra_class: str = "") -> str:
    classes = f"icon {extra_class}".strip()
    return format_html(
        '<svg class="{}" aria-hidden="true" focusable="false"><use href="#i-{}"></use></svg>',
        classes,
        name,
    )


@register.simple_tag
def qr_svg(data: str, scale: int = 3, label: str = "QR code") -> str:
    qr = segno.make(data, error="m")
    svg = qr.svg_inline(scale=scale, border=2, dark="#1c211c", light="#ffffff", omitsize=True)
    return mark_safe(svg.replace("<svg ", f'<svg role="img" aria-label="{label}" ', 1))


@register.filter
def pct(value) -> str:
    if value is None or value == "":
        return "—"
    return f"{value}%"


@register.filter
def bar_width(value, maximum) -> str:
    """Percentage width for a chart bar, never fully zero for a non-zero value."""
    try:
        value, maximum = float(value or 0), float(maximum or 0)
    except (TypeError, ValueError):
        return "0%"
    if maximum <= 0 or value <= 0:
        return "0%"
    return f"{max(2.0, 100 * value / maximum):.1f}%"


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.simple_tag(takes_context=True)
def query(context, **changes) -> str:
    """Current query string with some parameters changed (``None`` removes one)."""
    params = context["request"].GET.copy()
    for key, value in changes.items():
        if value is None or value == "":
            params.pop(key, None)
        else:
            params[key] = value
    encoded = params.urlencode() if hasattr(params, "urlencode") else urlencode(params)
    return f"?{encoded}" if encoded else "?"


@register.inclusion_tag("includes/grade_badge.html")
def grade_badge(grade: str, size: str = "") -> dict:
    titles = {"A": "Library grade", "B": "Good", "C": "Grower's choice", "R": "Not accepted"}
    return {"grade": grade, "title": titles.get(grade, ""), "size": size}


@register.inclusion_tag("includes/difficulty_badge.html")
def difficulty_badge(crop) -> dict:
    return {"crop": crop}


@register.inclusion_tag("includes/lot_status.html")
def lot_status(lot) -> dict:
    return {"lot": lot}


@register.filter
def stars(value) -> str:
    try:
        number = int(value or 0)
    except (TypeError, ValueError):
        number = 0
    number = max(0, min(5, number))
    return "★" * number + "☆" * (5 - number)
