"""Candidate generation from messy title text.

Candidates are heuristic only.
They never establish identity or authorize a move.
"""

from __future__ import annotations

import re

from dataclasses import dataclass

from audio_rescue.normalize import normalize_text


@dataclass(frozen=True)
class TitleCandidate:
    raw_text: str
    artist: str
    title: str
    collaborators: tuple[str, ...] = ()
    direction: str = ""
    authorized: bool = False


_DASH_RE = re.compile(
    r"\s*(?:\u2013|\u2014)\s*"
    r"|\s+-\s+"
    r"|(?<=[A-Za-z0-9])-(?=[A-Za-z0-9])"
)

_FEAT_RE = re.compile(
    r"\s+(?:feat|ft|featuring)\.?\s+(.+)$",
    re.IGNORECASE,
)

_SUFFIX_RE = re.compile(
    r"\s*[\(\[]([^\)\]]+)[\)\]]\s*$"
)

_NOISE_ONLY = {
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


def _clean_piece(
    value: str,
) -> str:
    value = value.strip()

    value = value.strip(
        "'\""
    )

    return " ".join(
        value.split()
    )


def _clean_artist(
    value: str,
) -> str:
    value = _clean_piece(
        value
    )

    return value.lstrip(
        "@"
    ).strip()


def _is_noise_only(
    value: str,
) -> bool:
    return (
        normalize_text(value)
        in _NOISE_ONLY
    )


def _strip_noise_suffix(
    value: str,
) -> str:
    """Remove only obvious presentation/upload suffixes."""

    result = _clean_piece(
        value
    )

    while True:
        match = _SUFFIX_RE.search(
            result
        )

        if match is None:
            break

        decoration = normalize_text(
            match.group(1)
        )

        if decoration not in _NOISE_ONLY:
            break

        result = result[
            :match.start()
        ].strip()

    return result


def _extract_feature(
    value: str,
) -> tuple[str, tuple[str, ...]]:
    """Separate a trailing feat/ft credit."""

    value = _clean_piece(
        value
    )

    match = _FEAT_RE.search(
        value
    )

    if match is None:
        return value, ()

    main = value[
        :match.start()
    ].strip()

    featured = _clean_artist(
        match.group(1)
    )

    if not featured:
        return main, ()

    return main, (
        featured,
    )


def _artist_credit(
    value: str,
) -> tuple[str, tuple[str, ...]]:
    """Extract principal and explicit co-credits."""

    value, featured = _extract_feature(
        value
    )

    parts = [
        _clean_artist(part)
        for part in value.split("&")
    ]

    parts = [
        part
        for part in parts
        if part
    ]

    if not parts:
        return "", featured

    principal = parts[0]

    collaborators = tuple(
        parts[1:]
    ) + featured

    return principal, collaborators


def _build_candidate(
    *,
    raw_text: str,
    artist_side: str,
    title_side: str,
    direction: str,
) -> TitleCandidate | None:

    artist_side = _clean_piece(
        artist_side
    )

    title_side = _strip_noise_suffix(
        title_side
    )

    if (
        not artist_side
        or not title_side
    ):
        return None

    if (
        _is_noise_only(artist_side)
        or _is_noise_only(title_side)
    ):
        return None

    artist, artist_collaborators = (
        _artist_credit(
            artist_side
        )
    )

    title, title_collaborators = (
        _extract_feature(
            title_side
        )
    )

    title = _strip_noise_suffix(
        title
    )

    if (
        not artist
        or not title
    ):
        return None

    collaborators = (
        artist_collaborators
        + title_collaborators
    )

    return TitleCandidate(
        raw_text=raw_text,
        artist=artist,
        title=title,
        collaborators=collaborators,
        direction=direction,
        authorized=False,
    )


def generate_title_candidates(
    value: str | None,
) -> tuple[TitleCandidate, ...]:
    """Generate conservative candidates from embedded title text."""

    if value is None:
        return ()

    raw_text = _clean_piece(
        value
    )

    if not raw_text:
        return ()

    parts = _DASH_RE.split(
        raw_text,
        maxsplit=1,
    )

    if len(parts) != 2:
        return ()

    left, right = parts

    candidates = []

    forward = _build_candidate(
        raw_text=raw_text,
        artist_side=left,
        title_side=right,
        direction="LEFT_TO_RIGHT",
    )

    if forward is not None:
        candidates.append(
            forward
        )

    reverse = _build_candidate(
        raw_text=raw_text,
        artist_side=right,
        title_side=left,
        direction="RIGHT_TO_LEFT",
    )

    if reverse is not None:
        candidates.append(
            reverse
        )

    unique = []

    seen = set()

    for candidate in candidates:
        key = (
            normalize_text(
                candidate.artist
            ),
            normalize_text(
                candidate.title
            ),
            tuple(
                normalize_text(item)
                for item in candidate.collaborators
            ),
        )

        if key in seen:
            continue

        seen.add(
            key
        )

        unique.append(
            candidate
        )

    return tuple(
        unique
    )
