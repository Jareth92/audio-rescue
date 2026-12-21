"""Read-only MP3 metadata inspection for Audio Rescue."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from mutagen import MutagenError
from mutagen.id3 import (
    ID3,
    ID3NoHeaderError,
)
from mutagen.mp3 import MP3


@dataclass(frozen=True)
class TrackMetadata:
    """Metadata observed from one MP3 file."""

    path: Path

    artist: str = ""
    title: str = ""
    album: str = ""

    duration_seconds: float | None = None

    has_id3: bool = False
    id3_readable: bool = False
    audio_readable: bool = False

    errors: tuple[str, ...] = ()


def _frame_text(
    tags: ID3,
    frame_id: str,
) -> str:
    """Return the first text value for an ID3 frame."""

    frame = tags.get(
        frame_id
    )

    if frame is None:
        return ""

    values = getattr(
        frame,
        "text",
        (),
    )

    if not values:
        return ""

    return str(
        values[0]
    ).strip()


def read_metadata(
    path: Path,
) -> TrackMetadata:
    """Inspect one MP3 without modifying it."""

    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(
            f"Audio file does not exist: {path}"
        )

    if not path.is_file():
        raise IsADirectoryError(
            f"Audio path is not a file: {path}"
        )

    artist = ""
    title = ""
    album = ""

    has_id3 = False
    id3_readable = False
    audio_readable = False

    duration_seconds: float | None = None

    errors: list[str] = []

    # ID3 inspection is intentionally separate from
    # MPEG/audio inspection. A damaged audio stream may
    # still contain useful tags.
    try:
        tags = ID3(
            path
        )

        has_id3 = True
        id3_readable = True

        artist = _frame_text(
            tags,
            "TPE1",
        )

        title = _frame_text(
            tags,
            "TIT2",
        )

        album = _frame_text(
            tags,
            "TALB",
        )

    except ID3NoHeaderError:
        # No ID3 is not itself corruption.
        id3_readable = True

    except (
        MutagenError,
        OSError,
        ValueError,
    ):
        errors.append(
            "ID3_READ_ERROR"
        )

    # Audio inspection is independent.
    try:
        audio = MP3(
            path
        )

        duration_seconds = float(
            audio.info.length
        )

        audio_readable = True

    except (
        MutagenError,
        OSError,
        ValueError,
    ):
        errors.append(
            "AUDIO_READ_ERROR"
        )

    return TrackMetadata(
        path=path,
        artist=artist,
        title=title,
        album=album,
        duration_seconds=duration_seconds,
        has_id3=has_id3,
        id3_readable=id3_readable,
        audio_readable=audio_readable,
        errors=tuple(
            errors
        ),
    )
