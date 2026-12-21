from pathlib import Path

import pytest

from audio_rescue.comparison import (
    compare_audio_files,
)
from audio_rescue.fingerprint import (
    FingerprintError,
    FingerprintResult,
)
from audio_rescue.models import (
    ConfidenceLevel,
)


def make_fingerprint(
    length: int = 240,
) -> tuple[int, ...]:
    return tuple(
        (
            index
            * 2654435761
        )
        & 0xFFFFFFFF
        for index in range(
            length
        )
    )


def test_identical_audio_comparison_is_strong(
    tmp_path: Path,
    monkeypatch,
):
    fingerprint = make_fingerprint()

    query = tmp_path / "query.mp3"
    reference = tmp_path / "reference.mp3"
    fpcalc = tmp_path / "fpcalc.exe"

    def fake_calculate(
        path,
        fpcalc_path,
        *,
        raw,
        timeout_seconds,
    ):
        duration = (
            100.0
            if Path(path) == query
            else 102.0
        )

        return FingerprintResult(
            path=Path(path),
            duration_seconds=duration,
            fingerprint=fingerprint,
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.comparison.calculate_fingerprint",
        fake_calculate,
    )

    result = compare_audio_files(
        query,
        reference,
        fpcalc,
    )

    assert result.confidence == ConfidenceLevel.STRONG
    assert result.evidence.score4 == 1.0
    assert result.evidence.score2 == 1.0

    assert result.evidence.duration_delta == pytest.approx(
        2.0
    )


def test_control_can_block_strong_match(
    tmp_path: Path,
    monkeypatch,
):
    fingerprint = make_fingerprint()

    query = tmp_path / "query.mp3"
    reference = tmp_path / "reference.mp3"
    control = tmp_path / "control.mp3"
    fpcalc = tmp_path / "fpcalc.exe"

    def fake_calculate(
        path,
        fpcalc_path,
        *,
        raw,
        timeout_seconds,
    ):
        return FingerprintResult(
            path=Path(path),
            duration_seconds=100.0,
            fingerprint=fingerprint,
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.comparison.calculate_fingerprint",
        fake_calculate,
    )

    result = compare_audio_files(
        query,
        reference,
        fpcalc,
        control_path=control,
    )

    assert result.evidence.score4 == 1.0
    assert result.evidence.control_score4 == 1.0
    assert result.confidence == ConfidenceLevel.WEAK


def test_unrelated_control_does_not_block_match(
    tmp_path: Path,
    monkeypatch,
):
    fingerprint = make_fingerprint()

    unrelated = tuple(
        value ^ 0xFFFFFFFF
        for value in fingerprint
    )

    query = tmp_path / "query.mp3"
    reference = tmp_path / "reference.mp3"
    control = tmp_path / "control.mp3"
    fpcalc = tmp_path / "fpcalc.exe"

    def fake_calculate(
        path,
        fpcalc_path,
        *,
        raw,
        timeout_seconds,
    ):
        values = (
            unrelated
            if Path(path) == control
            else fingerprint
        )

        return FingerprintResult(
            path=Path(path),
            duration_seconds=100.0,
            fingerprint=values,
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.comparison.calculate_fingerprint",
        fake_calculate,
    )

    result = compare_audio_files(
        query,
        reference,
        fpcalc,
        control_path=control,
    )

    assert result.evidence.control_score4 == 0.0
    assert result.confidence == ConfidenceLevel.STRONG


def test_comparison_always_requests_raw_fingerprints(
    tmp_path: Path,
    monkeypatch,
):
    fingerprint = make_fingerprint()
    calls = []

    def fake_calculate(
        path,
        fpcalc_path,
        *,
        raw,
        timeout_seconds,
    ):
        calls.append(
            (
                Path(path),
                raw,
                timeout_seconds,
            )
        )

        return FingerprintResult(
            path=Path(path),
            duration_seconds=100.0,
            fingerprint=fingerprint,
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.comparison.calculate_fingerprint",
        fake_calculate,
    )

    compare_audio_files(
        tmp_path / "query.mp3",
        tmp_path / "reference.mp3",
        tmp_path / "fpcalc.exe",
        timeout_seconds=17.0,
    )

    assert len(calls) == 2

    assert all(
        raw is True
        for _, raw, _ in calls
    )

    assert all(
        timeout == 17.0
        for _, _, timeout in calls
    )


def test_non_raw_result_is_rejected(
    tmp_path: Path,
    monkeypatch,
):
    def fake_calculate(
        path,
        fpcalc_path,
        *,
        raw,
        timeout_seconds,
    ):
        return FingerprintResult(
            path=Path(path),
            duration_seconds=100.0,
            fingerprint="COMPRESSED",
            raw=False,
        )

    monkeypatch.setattr(
        "audio_rescue.comparison.calculate_fingerprint",
        fake_calculate,
    )

    with pytest.raises(
        FingerprintError,
        match="raw fingerprint",
    ):
        compare_audio_files(
            tmp_path / "query.mp3",
            tmp_path / "reference.mp3",
            tmp_path / "fpcalc.exe",
        )
