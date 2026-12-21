"""Read-only audio comparison orchestration for Audio Rescue.

This module connects fingerprint generation, acoustic comparison,
and confidence classification.

It does not establish artist identity and never modifies files.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from audio_rescue.acoustic import (
    compare_raw_fingerprints,
)
from audio_rescue.confidence import (
    classify_acoustic_evidence,
)
from audio_rescue.fingerprint import (
    FingerprintError,
    FingerprintResult,
    calculate_fingerprint,
)
from audio_rescue.models import (
    AcousticEvidence,
    ConfidenceLevel,
)


@dataclass(frozen=True)
class AudioComparison:
    """Result of comparing one audio file with one reference."""

    query_path: Path
    reference_path: Path

    evidence: AcousticEvidence
    confidence: ConfidenceLevel

    control_path: Path | None = None


def _raw_values(
    result: FingerprintResult,
) -> tuple[int, ...]:
    """Require a raw fingerprint result."""

    if not result.raw:
        raise FingerprintError(
            "Expected a raw fingerprint result."
        )

    if not isinstance(
        result.fingerprint,
        tuple,
    ):
        raise FingerprintError(
            "Raw fingerprint is not a tuple."
        )

    return result.fingerprint


def compare_audio_files(
    query_path: Path,
    reference_path: Path,
    fpcalc_path: Path,
    *,
    control_path: Path | None = None,
    timeout_seconds: float = 60.0,
    max_offset: int = 120,
    min_overlap_frames: int = 20,
    min_overlap_ratio: float = 0.50,
) -> AudioComparison:
    """Compare a query MP3 against a reference MP3.

    All fingerprinting is performed in raw mode.

    The optional control is compared independently against
    the query and becomes control_score4.

    No filesystem mutation occurs.
    """

    query_path = Path(
        query_path
    )

    reference_path = Path(
        reference_path
    )

    fpcalc_path = Path(
        fpcalc_path
    )

    if control_path is not None:
        control_path = Path(
            control_path
        )

    query_result = calculate_fingerprint(
        query_path,
        fpcalc_path,
        raw=True,
        timeout_seconds=timeout_seconds,
    )

    reference_result = calculate_fingerprint(
        reference_path,
        fpcalc_path,
        raw=True,
        timeout_seconds=timeout_seconds,
    )

    control_values = None

    if control_path is not None:

        control_result = calculate_fingerprint(
            control_path,
            fpcalc_path,
            raw=True,
            timeout_seconds=timeout_seconds,
        )

        control_values = _raw_values(
            control_result
        )

    duration_delta = abs(
        query_result.duration_seconds
        - reference_result.duration_seconds
    )

    evidence = compare_raw_fingerprints(
        _raw_values(
            query_result
        ),
        _raw_values(
            reference_result
        ),
        control=control_values,
        max_offset=max_offset,
        min_overlap_frames=min_overlap_frames,
        min_overlap_ratio=min_overlap_ratio,
        duration_delta=duration_delta,
    )

    confidence = classify_acoustic_evidence(
        evidence
    )

    return AudioComparison(
        query_path=query_path,
        reference_path=reference_path,
        control_path=control_path,
        evidence=evidence,
        confidence=confidence,
    )
