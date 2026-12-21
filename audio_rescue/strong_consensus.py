"""Consensus analysis across multiple acoustically strong catalog candidates.

Identity consensus and recording/version consensus are deliberately
separate concepts.

Examples:
    Banda Maguey - Quiero Volver
    Banda Maguey - Quiero Volver (Live)

may share a strong base identity while the exact recording/version
remains ambiguous.

This module never authorizes file movement.
"""

from __future__ import annotations

import re

from dataclasses import dataclass

from audio_rescue.normalize import (
    normalize_text,
)


_VERSION_SUFFIX_RE = re.compile(
    r"""
    \s*
    (?:
        \(
            \s*
            (?:
                live
                | en\s+vivo
                | acoustic
                | acoustico
                | remaster(?:ed)?
                | remasterizado
                | version\s+en\s+vivo
            )
            [^)]*
        \)
        |
        \[
            \s*
            (?:
                live
                | en\s+vivo
                | acoustic
                | acoustico
                | remaster(?:ed)?
                | remasterizado
                | version\s+en\s+vivo
            )
            [^\]]*
        \]
    )
    \s*$
    """,
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True)
class StrongIdentityCandidate:
    artist: str
    title: str


@dataclass(frozen=True)
class StrongConsensus:
    identity_resolved: bool
    recording_resolved: bool

    artist: str
    base_title: str

    artist_keys: tuple[str, ...]
    base_title_keys: tuple[str, ...]
    exact_title_keys: tuple[str, ...]

    reason: str


def base_identity_title(
    value: str,
) -> str:
    """Remove only narrowly defined trailing recording qualifiers."""

    text = (
        value
        or ""
    ).strip()

    previous = None

    while (
        text
        and text != previous
    ):

        previous = text

        text = _VERSION_SUFFIX_RE.sub(
            "",
            text,
        ).strip()

    return text


def resolve_strong_consensus(
    candidates: tuple[
        StrongIdentityCandidate,
        ...
    ],
) -> StrongConsensus:
    """Resolve identity separately from exact recording/version."""

    if not candidates:

        return StrongConsensus(
            identity_resolved=False,
            recording_resolved=False,
            artist="",
            base_title="",
            artist_keys=(),
            base_title_keys=(),
            exact_title_keys=(),
            reason="NO_STRONG_CANDIDATES",
        )


    artist_keys = tuple(
        sorted(
            {
                normalize_text(
                    candidate.artist
                )
                for candidate in candidates
            }
        )
    )


    base_title_keys = tuple(
        sorted(
            {
                normalize_text(
                    base_identity_title(
                        candidate.title
                    )
                )
                for candidate in candidates
            }
        )
    )


    exact_title_keys = tuple(
        sorted(
            {
                normalize_text(
                    candidate.title
                )
                for candidate in candidates
            }
        )
    )


    identity_resolved = (
        len(artist_keys) == 1
        and len(base_title_keys) == 1
        and bool(artist_keys[0])
        and bool(base_title_keys[0])
    )


    recording_resolved = (
        identity_resolved
        and len(exact_title_keys) == 1
    )


    if not identity_resolved:

        reason = (
            "STRONG_IDENTITY_CONFLICT"
        )

        artist = ""
        base_title = ""

    else:

        artist = candidates[0].artist

        base_title = base_identity_title(
            candidates[0].title
        )

        if recording_resolved:

            reason = (
                "STRONG_IDENTITY_AND_RECORDING_CONSENSUS"
            )

        else:

            reason = (
                "STRONG_BASE_IDENTITY_WITH_VERSION_AMBIGUITY"
            )


    return StrongConsensus(
        identity_resolved=identity_resolved,
        recording_resolved=recording_resolved,
        artist=artist,
        base_title=base_title,
        artist_keys=artist_keys,
        base_title_keys=base_title_keys,
        exact_title_keys=exact_title_keys,
        reason=reason,
    )
