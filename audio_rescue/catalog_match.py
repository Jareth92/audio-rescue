"""Textual validation of external catalog candidates.

Catalog agreement is evidence only.
It never authorizes identity or filesystem actions.
"""

from __future__ import annotations

from dataclasses import dataclass

from audio_rescue.identity import (
    credited_artists,
    same_artist,
)
from audio_rescue.normalize import normalize_text


@dataclass(frozen=True)
class CatalogTextMatch:
    title_matches: bool
    principal_present: bool
    collaborators_present: bool

    @property
    def complete(self) -> bool:
        return (
            self.title_matches
            and self.principal_present
            and self.collaborators_present
        )


def match_catalog_credits(
    *,
    expected_artist: str,
    expected_title: str,
    observed_artist: str,
    observed_title: str,
    expected_collaborators: tuple[str, ...] = (),
    aliases=None,
) -> CatalogTextMatch:
    """Compare expected identity clues with catalog credits."""

    observed_credits = credited_artists(
        observed_artist,
        observed_title,
    )

    title_matches = (
        normalize_text(expected_title)
        == normalize_text(observed_title)
    )

    principal_present = any(
        same_artist(
            expected_artist,
            credit,
            aliases,
        )
        for credit in observed_credits
    )

    collaborators_present = all(
        any(
            same_artist(
                collaborator,
                credit,
                aliases,
            )
            for credit in observed_credits
        )
        for collaborator in expected_collaborators
    )

    return CatalogTextMatch(
        title_matches=title_matches,
        principal_present=principal_present,
        collaborators_present=collaborators_present,
    )
