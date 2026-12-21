"""Destination policy for Audio Rescue.

Identity resolution and filesystem destination are separate decisions.
"""

from __future__ import annotations

from collections.abc import Iterable

from audio_rescue.identity import same_artist


VARIOS = "_VARIOS"


def _find_canonical(
    artist: str,
    canonical_artists: Iterable[str],
) -> str | None:
    """Return the matching canonical folder name."""

    matches = [
        canonical
        for canonical in canonical_artists
        if same_artist(
            artist,
            canonical,
        )
    ]

    if len(matches) == 1:
        return matches[0]

    return None


def choose_destination(
    credits: tuple[str, ...],
    canonical_artists: Iterable[str],
    principal_artist: str | None = None,
) -> str:
    """Choose an organizational destination.

    Rules:

    - Explicit principal wins if it has a canonical folder.
    - A single canonical artist goes to that artist folder.
    - In a co-credit, a sole canonical artist may win only
      when it is the first credit.
    - Multiple canonical co-credits are ambiguous.
    - Otherwise the destination is _VARIOS.
    """

    canonical = tuple(
        canonical_artists
    )

    clean_credits = tuple(
        credit.strip()
        for credit in credits
        if credit and credit.strip()
    )

    # Explicit principal, such as:
    # Grupo Firme feat. Enigma Norteno
    if principal_artist:

        principal = _find_canonical(
            principal_artist,
            canonical,
        )

        if principal is not None:
            return principal

        return VARIOS

    if not clean_credits:
        return VARIOS

    # Only one credited artist.
    if len(clean_credits) == 1:

        match = _find_canonical(
            clean_credits[0],
            canonical,
        )

        if match is not None:
            return match

        return VARIOS

    canonical_matches: list[
        tuple[int, str]
    ] = []

    for position, credit in enumerate(
        clean_credits
    ):

        match = _find_canonical(
            credit,
            canonical,
        )

        if match is not None:

            canonical_matches.append(
                (
                    position,
                    match,
                )
            )

    # Two or more canonical artists:
    # do not invent a principal.
    if len(canonical_matches) > 1:
        return VARIOS

    # Exactly one canonical artist in a co-credit:
    # it may win only when it is the first artist.
    if len(canonical_matches) == 1:

        position, artist = canonical_matches[0]

        if position == 0:
            return artist

    return VARIOS
