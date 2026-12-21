"""Conservative catalog candidate admission.

Admission is weaker than identity resolution.

This module may decide that an external catalog result is worth
testing acoustically. It never authorizes identity or file movement.
"""

from __future__ import annotations

from dataclasses import dataclass
import re

from audio_rescue.catalog_match import (
    match_catalog_credits,
)
from audio_rescue.normalize import (
    normalize_text,
)


_NOISE_PHRASES = (
    "official music video",
    "video oficial",
    "official video",
    "lyric video",
    "lyrics video",
    "letra lyrics",
)

_TRAILING_NOISE = {
    "official",
    "oficial",
    "letra",
    "lyrics",
    "audio",
}

_YEAR_RE = re.compile(
    r"^(?:19|20)\d{2}$"
)

_VERSION_SUFFIXES = (
    re.compile(
        r"\s+en vivo$"
    ),
    re.compile(
        r"\s+live$"
    ),
    re.compile(
        r"\s+live version$"
    ),
    re.compile(
        r"\s+version en vivo$"
    ),
    re.compile(
        r"\s+remasterizado(?: \d{4})?$"
    ),
    re.compile(
        r"\s+remastered(?: \d{4})?$"
    ),
)

_GENERATIONAL_SUFFIXES = {
    "jr",
    "junior",
    "sr",
    "senior",
    "ii",
    "iii",
    "iv",
}


@dataclass(frozen=True)
class CatalogAdmission:
    admitted: bool

    strict_complete: bool

    principal_candidate: bool
    collaborators_candidate: bool
    title_candidate: bool

    cleaned_expected_artist: str
    cleaned_expected_title: str

    reason: str


def clean_catalog_hypothesis(
    value: str | None,
) -> str:
    """Remove uploader noise for candidate generation only.

    Musical version information such as 'en vivo' or
    'remasterizado' is intentionally preserved.
    """

    text = normalize_text(
        value
    )

    removed_noise = False

    for phrase in _NOISE_PHRASES:

        pattern = re.compile(
            rf"\b{re.escape(phrase)}\b"
        )

        new_text = pattern.sub(
            " ",
            text,
        )

        if new_text != text:
            removed_noise = True

        text = new_text


    tokens = text.split()


    while (
        tokens
        and tokens[-1]
        in _TRAILING_NOISE
    ):
        tokens.pop()
        removed_noise = True


    if removed_noise:
        tokens = [
            token
            for token in tokens
            if not _YEAR_RE.fullmatch(
                token
            )
        ]


    return " ".join(
        tokens
    )


def _title_base(
    value: str | None,
) -> str:

    text = clean_catalog_hypothesis(
        value
    )

    previous = None

    while (
        text
        and text != previous
    ):

        previous = text

        for pattern in _VERSION_SUFFIXES:
            text = pattern.sub(
                "",
                text,
            ).strip()

    return text


def _has_generational_conflict(
    expected: str,
    observed: str,
) -> bool:

    expected_tokens = expected.split()
    observed_tokens = observed.split()

    expected_suffix = (
        expected_tokens[-1]
        if expected_tokens
        and expected_tokens[-1]
        in _GENERATIONAL_SUFFIXES
        else ""
    )

    observed_suffix = (
        observed_tokens[-1]
        if observed_tokens
        and observed_tokens[-1]
        in _GENERATIONAL_SUFFIXES
        else ""
    )

    return (
        expected_suffix
        != observed_suffix
        and (
            expected_suffix
            or observed_suffix
        )
    )


def _contains_token_phrase(
    expected: str,
    observed: str,
) -> bool:

    expected_tokens = expected.split()
    observed_tokens = observed.split()

    # Single-word artist names are deliberately not
    # admitted through relaxed phrase matching.
    if len(
        expected_tokens
    ) < 2:
        return False


    width = len(
        expected_tokens
    )

    for index in range(
        0,
        len(observed_tokens)
        - width
        + 1,
    ):

        if (
            observed_tokens[
                index:index + width
            ]
            == expected_tokens
        ):
            return True

    return False


def _artist_candidate(
    expected: str | None,
    observed: str | None,
) -> bool:

    expected_clean = (
        clean_catalog_hypothesis(
            expected
        )
    )

    observed_clean = normalize_text(
        observed
    )

    if (
        not expected_clean
        or not observed_clean
    ):
        return False


    if (
        expected_clean
        == observed_clean
    ):
        return True


    if _has_generational_conflict(
        expected_clean,
        observed_clean,
    ):
        return False


    return _contains_token_phrase(
        expected_clean,
        observed_clean,
    )


def _title_candidate(
    expected: str | None,
    observed: str | None,
) -> bool:

    expected_clean = (
        clean_catalog_hypothesis(
            expected
        )
    )

    observed_clean = normalize_text(
        observed
    )

    if (
        not expected_clean
        or not observed_clean
    ):
        return False


    if (
        expected_clean
        == observed_clean
    ):
        return True


    return (
        _title_base(
            expected_clean
        )
        == _title_base(
            observed_clean
        )
    )


def admit_catalog_candidate(
    *,
    expected_artist: str,
    expected_title: str,
    observed_artist: str,
    observed_title: str,
    expected_collaborators: tuple[
        str,
        ...
    ] = (),
    aliases=None,
) -> CatalogAdmission:
    """Decide whether a catalog result deserves acoustic probing."""

    strict = match_catalog_credits(
        expected_artist=expected_artist,
        expected_title=expected_title,
        observed_artist=observed_artist,
        observed_title=observed_title,
        expected_collaborators=(
            expected_collaborators
        ),
        aliases=aliases,
    )


    cleaned_artist = (
        clean_catalog_hypothesis(
            expected_artist
        )
    )

    cleaned_title = (
        clean_catalog_hypothesis(
            expected_title
        )
    )


    if strict.complete:

        return CatalogAdmission(
            admitted=True,
            strict_complete=True,
            principal_candidate=True,
            collaborators_candidate=True,
            title_candidate=True,
            cleaned_expected_artist=(
                cleaned_artist
            ),
            cleaned_expected_title=(
                cleaned_title
            ),
            reason="strict_catalog_match",
        )


    principal_ok = _artist_candidate(
        cleaned_artist,
        observed_artist,
    )


    collaborators_ok = all(
        _artist_candidate(
            collaborator,
            observed_artist,
        )
        for collaborator
        in expected_collaborators
    )


    title_ok = _title_candidate(
        cleaned_title,
        observed_title,
    )


    admitted = (
        principal_ok
        and collaborators_ok
        and title_ok
    )


    return CatalogAdmission(
        admitted=admitted,
        strict_complete=False,
        principal_candidate=(
            principal_ok
        ),
        collaborators_candidate=(
            collaborators_ok
        ),
        title_candidate=title_ok,
        cleaned_expected_artist=(
            cleaned_artist
        ),
        cleaned_expected_title=(
            cleaned_title
        ),
        reason=(
            "relaxed_candidate_admission"
            if admitted
            else "candidate_rejected"
        ),
    )
