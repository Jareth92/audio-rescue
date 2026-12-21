from pathlib import Path

import pytest

from mutagen.id3 import (
    ID3,
    TALB,
    TIT2,
    TPE1,
)

from audio_rescue.metadata import (
    read_metadata,
)


def make_tagged_file(
    path: Path,
    *,
    artist: str = "Grupo Firme",
    title: str = "El Amor Sonado",
    album: str | None = "Album Test",
):
    tags = ID3()

    tags.add(
        TPE1(
            encoding=3,
            text=[artist],
        )
    )

    tags.add(
        TIT2(
            encoding=3,
            text=[title],
        )
    )

    if album is not None:
        tags.add(
            TALB(
                encoding=3,
                text=[album],
            )
        )

    tags.save(
        path
    )


def test_reads_artist_title_and_album(
    tmp_path: Path,
):
    track = tmp_path / "song.mp3"

    make_tagged_file(
        track
    )

    result = read_metadata(
        track
    )

    assert result.artist == "Grupo Firme"
    assert result.title == "El Amor Sonado"
    assert result.album == "Album Test"

    assert result.has_id3 is True
    assert result.id3_readable is True


def test_missing_album_becomes_empty_string(
    tmp_path: Path,
):
    track = tmp_path / "song.mp3"

    make_tagged_file(
        track,
        album=None,
    )

    result = read_metadata(
        track
    )

    assert result.artist == "Grupo Firme"
    assert result.title == "El Amor Sonado"
    assert result.album == ""


def test_file_without_id3_is_not_called_corrupt(
    tmp_path: Path,
):
    track = tmp_path / "song.mp3"

    track.write_bytes(
        b"not-real-audio"
    )

    result = read_metadata(
        track
    )

    assert result.has_id3 is False
    assert result.id3_readable is True

    assert (
        "ID3_READ_ERROR"
        not in result.errors
    )


def test_duration_can_be_read_independently(
    tmp_path: Path,
    monkeypatch,
):
    track = tmp_path / "song.mp3"

    make_tagged_file(
        track
    )

    class FakeInfo:
        length = 123.45

    class FakeMP3:
        def __init__(
            self,
            path,
        ):
            self.info = FakeInfo()

    monkeypatch.setattr(
        "audio_rescue.metadata.MP3",
        FakeMP3,
    )

    result = read_metadata(
        track
    )

    assert result.duration_seconds == pytest.approx(
        123.45
    )

    assert result.audio_readable is True


def test_tag_only_file_reports_unreadable_audio(
    tmp_path: Path,
):
    track = tmp_path / "song.mp3"

    make_tagged_file(
        track
    )

    result = read_metadata(
        track
    )

    assert result.audio_readable is False

    assert (
        "AUDIO_READ_ERROR"
        in result.errors
    )


def test_missing_file_is_rejected(
    tmp_path: Path,
):
    track = tmp_path / "missing.mp3"

    with pytest.raises(
        FileNotFoundError
    ):
        read_metadata(
            track
        )


def test_directory_is_rejected(
    tmp_path: Path,
):
    with pytest.raises(
        IsADirectoryError
    ):
        read_metadata(
            tmp_path
        )


def test_metadata_read_is_read_only(
    tmp_path: Path,
):
    track = tmp_path / "song.mp3"

    make_tagged_file(
        track
    )

    before = track.read_bytes()

    read_metadata(
        track
    )

    after = track.read_bytes()

    assert after == before
