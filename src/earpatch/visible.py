"""Make terminal controls and bidirectional formatting controls explicit."""

from __future__ import annotations

import unicodedata


BIDI_CONTROLS = {
    "\u061c",
    "\u200e",
    "\u200f",
    "\u202a",
    "\u202b",
    "\u202c",
    "\u202d",
    "\u202e",
    "\u2066",
    "\u2067",
    "\u2068",
    "\u2069",
}


def is_presentation_control(character: str) -> bool:
    codepoint = ord(character)
    return codepoint < 0x20 or 0x7F <= codepoint <= 0x9F


def visible_text(value: str) -> str:
    """Replace controls with readable tokens that cannot affect presentation."""

    safe: list[str] = []
    for character in value:
        if is_presentation_control(character) or character in BIDI_CONTROLS:
            codepoint = f"U+{ord(character):04X}"
            name = unicodedata.name(character, "CONTROL")
            safe.append(f"<{codepoint} {name}>")
        else:
            safe.append(character)
    return "".join(safe)


def escape_json_presentation_controls(value: str) -> str:
    """Escape dangerous raw controls without changing parsed JSON values."""

    escaped: list[str] = []
    for character in value:
        codepoint = ord(character)
        # json.dumps already escapes C0 controls inside strings. Preserve its
        # formatting newlines and escape the raw controls it can still emit.
        if 0x7F <= codepoint <= 0x9F or character in BIDI_CONTROLS:
            escaped.append(f"\\u{ord(character):04x}")
        else:
            escaped.append(character)
    return "".join(escaped)
