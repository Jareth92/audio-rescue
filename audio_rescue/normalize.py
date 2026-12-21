"""Text normalization utilities for Audio Rescue."""

from __future__ import annotations

import re
import unicodedata


_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_SPACE_RE = re.compile(r"\s+")

_INVISIBLE_TRANSLATION = {
    ord("\ufeff"): None,
    ord("\u200b"): None,
    ord("\u200c"): None,
    ord("\u200d"): None,
}


def normalize_text(value: str | None) -> str:
    if value is None:
        return ""

    text = str(value)

    text = text.translate(
        _INVISIBLE_TRANSLATION
    )

    text = unicodedata.normalize(
        "NFKD",
        text
    )

    text = "".join(
        character
        for character in text
        if not unicodedata.combining(character)
    )

    text = text.casefold()

    text = _NON_ALNUM_RE.sub(
        " ",
        text
    )

    text = _SPACE_RE.sub(
        " ",
        text
    )

    return text.strip()


def same_normalized_text(
    left: str | None,
    right: str | None,
) -> bool:
    return (
        normalize_text(left)
        ==
        normalize_text(right)
    )
