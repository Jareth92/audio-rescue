"""Conservative segmentation of messy embedded title text.

Segmentation produces clues only.
It does not assign artist/title roles or establish identity.
"""

from __future__ import annotations

import re

from audio_rescue.normalize import normalize_text


_DASH_RE = re.compile(
    r"\s*(?:\u2013|\u2014)\s*"
    r"|\s*-\s*"
)

_SUFFIX_RE = re.compile(
    r"\s*[\(\[]([^\)\]]+)[\)\]]\s*$"
)

_NOISE = {
    "video original",
    "video oficial",
    "official video",
    "official music video",
    "audio",
    "official audio",
    "letra",
    "lyrics",
    "letra lyrics",
    "lyric video",
    "lyrics video",
}


def _clean_segment(
    value: str,
) -> str:
    result = " ".join(
        value.strip().strip("'\"").split()
    )

    result = result.lstrip(
        "@"
    ).strip()

    while True:
        match = _SUFFIX_RE.search(
            result
        )

        if match is None:
            break

        decoration = normalize_text(
            match.group(1)
        )

        if decoration not in _NOISE:
            break

        result = result[
            :match.start()
        ].strip()

    return result


def split_title_segments(
    value: str | None,
) -> tuple[str, ...]:
    """Split messy title text into neutral textual segments."""

    if value is None:
        return ()

    value = " ".join(
        value.strip().split()
    )

    if not value:
        return ()

    raw_segments = _DASH_RE.split(
        value
    )

    result = []

    for raw in raw_segments:
        segment = _clean_segment(
            raw
        )

        if not segment:
            continue

        if normalize_text(
            segment
        ) in _NOISE:
            continue

        result.append(
            segment
        )

    return tuple(
        result
    )
