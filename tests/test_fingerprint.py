import subprocess

from pathlib import Path

import pytest

from audio_rescue.fingerprint import (
    FingerprintError,
    FingerprintTimeoutError,
    calculate_fingerprint,
)


def make_files(
    tmp_path: Path,
):
    audio = tmp_path / "song.mp3"
    fpcalc = tmp_path / "fpcalc.exe"

    audio.write_bytes(
        b"fake-audio"
    )

    fpcalc.write_bytes(
        b"fake-executable"
    )

    return audio, fpcalc


def test_compressed_fingerprint_is_parsed(
    tmp_path: Path,
    monkeypatch,
):
    audio, fpcalc = make_files(
        tmp_path
    )

    def fake_run(
        command,
        **kwargs,
    ):
        assert command == [
            str(fpcalc),
            "-json",
            str(audio),
        ]

        return subprocess.CompletedProcess(
            command,
            0,
            stdout=(
                '{"duration": 123.45, '
                '"fingerprint": "AQAA_TEST"}'
            ),
            stderr="",
        )

    monkeypatch.setattr(
        "audio_rescue.fingerprint.subprocess.run",
        fake_run,
    )

    result = calculate_fingerprint(
        audio,
        fpcalc,
    )

    assert result.path == audio

    assert result.duration_seconds == pytest.approx(
        123.45
    )

    assert result.fingerprint == "AQAA_TEST"
    assert result.raw is False


def test_raw_fingerprint_is_parsed_as_tuple(
    tmp_path: Path,
    monkeypatch,
):
    audio, fpcalc = make_files(
        tmp_path
    )

    def fake_run(
        command,
        **kwargs,
    ):
        assert command == [
            str(fpcalc),
            "-json",
            "-raw",
            str(audio),
        ]

        return subprocess.CompletedProcess(
            command,
            0,
            stdout=(
                '{"duration": 10.5, '
                '"fingerprint": [1, 2, 3, 4]}'
            ),
            stderr="",
        )

    monkeypatch.setattr(
        "audio_rescue.fingerprint.subprocess.run",
        fake_run,
    )

    result = calculate_fingerprint(
        audio,
        fpcalc,
        raw=True,
    )

    assert result.fingerprint == (
        1,
        2,
        3,
        4,
    )

    assert result.raw is True


def test_missing_audio_is_rejected(
    tmp_path: Path,
):
    fpcalc = tmp_path / "fpcalc.exe"

    fpcalc.write_bytes(
        b"fake"
    )

    with pytest.raises(
        FileNotFoundError
    ):
        calculate_fingerprint(
            tmp_path / "missing.mp3",
            fpcalc,
        )


def test_missing_fpcalc_is_rejected(
    tmp_path: Path,
):
    audio = tmp_path / "song.mp3"

    audio.write_bytes(
        b"fake"
    )

    with pytest.raises(
        FileNotFoundError
    ):
        calculate_fingerprint(
            audio,
            tmp_path / "missing.exe",
        )


def test_nonzero_fpcalc_exit_is_error(
    tmp_path: Path,
    monkeypatch,
):
    audio, fpcalc = make_files(
        tmp_path
    )

    def fake_run(
        command,
        **kwargs,
    ):
        return subprocess.CompletedProcess(
            command,
            1,
            stdout="",
            stderr="decode failed",
        )

    monkeypatch.setattr(
        "audio_rescue.fingerprint.subprocess.run",
        fake_run,
    )

    with pytest.raises(
        FingerprintError,
        match="decode failed",
    ):
        calculate_fingerprint(
            audio,
            fpcalc,
        )


def test_timeout_is_specific_error(
    tmp_path: Path,
    monkeypatch,
):
    audio, fpcalc = make_files(
        tmp_path
    )

    def fake_run(
        command,
        **kwargs,
    ):
        raise subprocess.TimeoutExpired(
            cmd=command,
            timeout=60,
        )

    monkeypatch.setattr(
        "audio_rescue.fingerprint.subprocess.run",
        fake_run,
    )

    with pytest.raises(
        FingerprintTimeoutError
    ):
        calculate_fingerprint(
            audio,
            fpcalc,
        )


def test_invalid_json_is_rejected(
    tmp_path: Path,
    monkeypatch,
):
    audio, fpcalc = make_files(
        tmp_path
    )

    def fake_run(
        command,
        **kwargs,
    ):
        return subprocess.CompletedProcess(
            command,
            0,
            stdout="this is not json",
            stderr="",
        )

    monkeypatch.setattr(
        "audio_rescue.fingerprint.subprocess.run",
        fake_run,
    )

    with pytest.raises(
        FingerprintError,
        match="invalid JSON",
    ):
        calculate_fingerprint(
            audio,
            fpcalc,
        )


def test_empty_fingerprint_is_rejected(
    tmp_path: Path,
    monkeypatch,
):
    audio, fpcalc = make_files(
        tmp_path
    )

    def fake_run(
        command,
        **kwargs,
    ):
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=(
                '{"duration": 42, '
                '"fingerprint": ""}'
            ),
            stderr="",
        )

    monkeypatch.setattr(
        "audio_rescue.fingerprint.subprocess.run",
        fake_run,
    )

    with pytest.raises(
        FingerprintError,
        match="empty fingerprint",
    ):
        calculate_fingerprint(
            audio,
            fpcalc,
        )
