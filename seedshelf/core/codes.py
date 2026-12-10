"""Short, unambiguous codes for receipts and return envelopes.

The alphabet leaves out 0/O, 1/I/L so codes survive being read aloud,
handwritten on an envelope or typed on a touch screen.
"""

from __future__ import annotations

import re
import secrets

ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
_CLEAN = re.compile(r"[^0-9A-Z]")


def random_code(length: int) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def checkout_code() -> str:
    raw = random_code(6)
    return f"{raw[:3]}-{raw[3:]}"


def return_code() -> str:
    return f"R-{random_code(5)}"


def normalize(text: str) -> str:
    """Uppercase and strip spaces/dashes; map look-alike characters into the alphabet."""
    cleaned = _CLEAN.sub("", (text or "").upper())
    return cleaned.replace("O", "0").replace("I", "1").replace("L", "1")


def normalize_checkout_code(text: str) -> str | None:
    cleaned = normalize(text)
    if len(cleaned) != 6 or any(ch not in ALPHABET for ch in cleaned):
        return None
    return f"{cleaned[:3]}-{cleaned[3:]}"


def normalize_return_code(text: str) -> str | None:
    cleaned = normalize(text)
    if cleaned.startswith("R"):
        cleaned = cleaned[1:]
    if len(cleaned) != 5 or any(ch not in ALPHABET for ch in cleaned):
        return None
    return f"R-{cleaned}"
