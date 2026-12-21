from pathlib import Path

import pytest

from audio_rescue.scanner import scan_mp3


def test_scanner_finds_mp3_files_recursively(
    tmp_path: Path,
):
    artist = tmp_path / "Grupo Firme"
    album = artist / "Album"

    album.mkdir(
        parents=True
    )

    first = artist / "uno.mp3"
    second = album / "dos.mp3"

    first.write_bytes(
        b"test"
    )

    second.write_bytes(
        b"test"
    )

    result = scan_mp3(
        tmp_path
    )

    assert set(result) == {
        first,
        second,
    }


def test_scanner_ignores_non_mp3_files(
    tmp_path: Path,
):
    mp3 = tmp_path / "song.mp3"
    txt = tmp_path / "notes.txt"
    jpg = tmp_path / "cover.jpg"

    mp3.write_bytes(
        b"test"
    )

    txt.write_text(
        "notes"
    )

    jpg.write_bytes(
        b"image"
    )

    assert scan_mp3(
        tmp_path
    ) == (
        mp3,
    )


def test_mp3_extension_is_case_insensitive(
    tmp_path: Path,
):
    upper = tmp_path / "UNO.MP3"
    mixed = tmp_path / "DOS.Mp3"

    upper.write_bytes(
        b"test"
    )

    mixed.write_bytes(
        b"test"
    )

    result = scan_mp3(
        tmp_path
    )

    assert set(result) == {
        upper,
        mixed,
    }


def test_scanner_order_is_deterministic(
    tmp_path: Path,
):
    tracks = (
        tmp_path / "zeta.mp3",
        tmp_path / "Beta.mp3",
        tmp_path / "alpha.mp3",
    )

    for track in tracks:
        track.write_bytes(
            b"test"
        )

    first_scan = scan_mp3(
        tmp_path
    )

    second_scan = scan_mp3(
        tmp_path
    )

    assert first_scan == second_scan

    assert [
        path.name
        for path in first_scan
    ] == [
        "alpha.mp3",
        "Beta.mp3",
        "zeta.mp3",
    ]


def test_missing_root_is_rejected(
    tmp_path: Path,
):
    missing = (
        tmp_path
        / "does-not-exist"
    )

    with pytest.raises(
        FileNotFoundError
    ):
        scan_mp3(
            missing
        )


def test_file_cannot_be_used_as_scan_root(
    tmp_path: Path,
):
    file_path = (
        tmp_path
        / "song.mp3"
    )

    file_path.write_bytes(
        b"test"
    )

    with pytest.raises(
        NotADirectoryError
    ):
        scan_mp3(
            file_path
        )
