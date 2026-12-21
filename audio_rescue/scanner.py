"""Read-only filesystem scanning for Audio Rescue."""

from __future__ import annotations

from pathlib import Path


def scan_mp3(root: Path) -> tuple[Path, ...]:
    """Return every MP3 below root in deterministic order.

    This function is read-only:
    - no files are created
    - no files are renamed
    - no files are deleted
    - no directories are modified
    """

    root = Path(root)

    if not root.exists():
        raise FileNotFoundError(
            f"Scan root does not exist: {root}"
        )

    if not root.is_dir():
        raise NotADirectoryError(
            f"Scan root is not a directory: {root}"
        )

    tracks = tuple(
        sorted(
            (
                path
                for path in root.rglob("*")
                if (
                    path.is_file()
                    and path.suffix.casefold() == ".mp3"
                )
            ),
            key=lambda path: str(path).casefold(),
        )
    )

    return tracks
