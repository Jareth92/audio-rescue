"""Offline local music catalog for Audio Rescue.

The catalog generates local reference candidates.
It never establishes identity or authorizes filesystem actions.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from audio_rescue.identity import same_artist
from audio_rescue.metadata import read_metadata
from audio_rescue.normalize import normalize_text
from audio_rescue.scanner import scan_mp3
from audio_rescue.title_candidates import (
    generate_title_candidates,
)


@dataclass(frozen=True)
class LocalCatalogRecord:
    path: Path
    artist: str
    title: str
    source: str


def _add_record(
    records: list[LocalCatalogRecord],
    seen: set[tuple[str, str, str]],
    *,
    path: Path,
    artist: str,
    title: str,
    source: str,
) -> None:
    artist = artist.strip()
    title = title.strip()

    if not artist or not title:
        return

    key = (
        str(path.resolve()).casefold(),
        normalize_text(artist),
        normalize_text(title),
    )

    if key in seen:
        return

    seen.add(key)

    records.append(
        LocalCatalogRecord(
            path=path,
            artist=artist,
            title=title,
            source=source,
        )
    )


def build_local_catalog(
    root: Path,
    *,
    exclude_top_dirs: tuple[str, ...] = (
        "_REVISAR",
    ),
) -> tuple[LocalCatalogRecord, ...]:
    """Build a read-only catalog from the organized library."""

    root = Path(root)

    tracks = scan_mp3(
        root
    )

    records: list[
        LocalCatalogRecord
    ] = []

    seen: set[
        tuple[str, str, str]
    ] = set()

    excluded = {
        name.casefold()
        for name in exclude_top_dirs
    }

    for track in tracks:

        relative = track.relative_to(
            root
        )

        if (
            relative.parts
            and relative.parts[0].casefold()
            in excluded
        ):
            continue

        metadata = read_metadata(
            track
        )

        parent = track.parent.name

        # Strong local textual evidence:
        # complete ID3 artist + title.
        if (
            metadata.artist
            and metadata.title
        ):
            _add_record(
                records,
                seen,
                path=track,
                artist=metadata.artist,
                title=metadata.title,
                source="ID3",
            )

        # Inside a real artist folder, the folder can
        # provide the artist while TIT2 provides title.
        if (
            metadata.title
            and not parent.startswith("_")
        ):
            _add_record(
                records,
                seen,
                path=track,
                artist=parent,
                title=metadata.title,
                source="FOLDER_ID3_TITLE",
            )

        textual_sources = (
            (
                track.stem,
                "FILENAME",
            ),
            (
                metadata.title,
                "ID3_TITLE",
            ),
        )

        for text, prefix in textual_sources:

            if not text:
                continue

            candidates = (
                generate_title_candidates(
                    text
                )
            )

            for candidate in candidates:

                # Artist folder corroborates one orientation.
                if not parent.startswith("_"):

                    if same_artist(
                        candidate.artist,
                        parent,
                    ):
                        _add_record(
                            records,
                            seen,
                            path=track,
                            artist=parent,
                            title=candidate.title,
                            source=(
                                prefix
                                + "_FOLDER_CONFIRMED"
                            ),
                        )

                # _VARIOS has no artist folder.
                # Both parser directions remain candidates only.
                elif (
                    parent.casefold()
                    == "_varios"
                ):
                    _add_record(
                        records,
                        seen,
                        path=track,
                        artist=candidate.artist,
                        title=candidate.title,
                        source=(
                            prefix
                            + "_CANDIDATE"
                        ),
                    )

    return tuple(
        records
    )


def find_exact_local_candidates(
    catalog: tuple[LocalCatalogRecord, ...],
    *,
    artist: str,
    title: str,
) -> tuple[LocalCatalogRecord, ...]:
    """Find exact normalized artist/title candidates.

    Substring and fuzzy matching are deliberately forbidden here.
    """

    wanted_title = normalize_text(
        title
    )

    result = []

    for record in catalog:

        if not same_artist(
            record.artist,
            artist,
        ):
            continue

        if (
            normalize_text(
                record.title
            )
            != wanted_title
        ):
            continue

        result.append(
            record
        )

    return tuple(
        result
    )
