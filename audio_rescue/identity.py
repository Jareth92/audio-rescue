"""Artist identity utilities for Audio Rescue.

Candidate generation and identity resolution are different operations.

Substring containment may generate a candidate.
Only normalized exact identity or an explicit alias may establish
that two artist names represent the same identity.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import re

from audio_rescue.normalize import normalize_text


AliasMap = Mapping[str, Sequence[str]]


def build_alias_index(
    aliases: AliasMap | None = None,
) -> dict[str, str]:
    """Build normalized alias -> normalized canonical artist index."""

    if not aliases:
        return {}

    index: dict[str, str] = {}

    for canonical, artist_aliases in aliases.items():

        canonical_key = normalize_text(
            canonical
        )

        if not canonical_key:
            raise ValueError(
                "Canonical artist cannot be empty."
            )

        names = (
            canonical,
            *artist_aliases,
        )

        for name in names:

            alias_key = normalize_text(
                name
            )

            if not alias_key:
                raise ValueError(
                    "Artist alias cannot be empty."
                )

            previous = index.get(
                alias_key
            )

            if (
                previous is not None
                and previous != canonical_key
            ):
                raise ValueError(
                    f"Alias collision: {name!r}"
                )

            index[
                alias_key
            ] = canonical_key

    return index


def canonical_artist_key(
    artist: str | None,
    aliases: AliasMap | None = None,
) -> str:
    """Return normalized canonical key using explicit aliases only."""

    key = normalize_text(
        artist
    )

    if not key:
        return ""

    alias_index = build_alias_index(
        aliases
    )

    return alias_index.get(
        key,
        key
    )


def same_artist(
    left: str | None,
    right: str | None,
    aliases: AliasMap | None = None,
) -> bool:
    """Exact normalized identity or explicit alias only."""

    left_key = canonical_artist_key(
        left,
        aliases
    )

    right_key = canonical_artist_key(
        right,
        aliases
    )

    if not left_key or not right_key:
        return False

    return left_key == right_key


def contains_artist_candidate(
    text: str | None,
    artist: str | None,
) -> bool:
    """Bounded containment for candidate generation only."""

    normalized_text = normalize_text(
        text
    )

    normalized_artist = normalize_text(
        artist
    )

    if (
        not normalized_text
        or
        not normalized_artist
    ):
        return False

    pattern = (
        r"(?:^|\s)"
        + re.escape(
            normalized_artist
        )
        + r"(?:$|\s)"
    )

    return bool(
        re.search(
            pattern,
            normalized_text
        )
    )


_CREDIT_SEPARATOR_RE = re.compile(
    r"\s*(?:&|,|;)\s*"
)

_FEATURE_RE = re.compile(
    r"[\(\[]\s*"
    r"(?:feat\.?|ft\.?|featuring)"
    r"\s+([^\)\]]+)"
    r"[\)\]]",
    flags=re.I,
)


def _split_credit_entities(
    text: str,
) -> list[str]:

    return [
        part.strip()
        for part
        in _CREDIT_SEPARATOR_RE.split(
            text
        )
        if part.strip()
    ]


def credited_artists(
    artist_name: str | None,
    track_name: str | None = None,
) -> tuple[str, ...]:
    """Extract explicit credits from artistName and feat in trackName."""

    result: list[str] = []

    artist_text = str(
        artist_name or ""
    ).strip()

    if artist_text:

        result.extend(
            _split_credit_entities(
                artist_text
            )
        )

    title_text = str(
        track_name or ""
    )

    for match in _FEATURE_RE.finditer(
        title_text
    ):

        result.extend(
            _split_credit_entities(
                match.group(1)
            )
        )

    return tuple(
        result
    )


def collaborator_present(
    artist_name: str | None,
    track_name: str | None,
    collaborator: str | None,
    aliases: AliasMap | None = None,
) -> bool:

    if not normalize_text(
        collaborator
    ):
        return False

    return any(
        same_artist(
            credited,
            collaborator,
            aliases,
        )
        for credited
        in credited_artists(
            artist_name,
            track_name,
        )
    )
