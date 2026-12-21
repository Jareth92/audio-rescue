"""Confidence policies for Audio Rescue."""

from __future__ import annotations

from dataclasses import dataclass

from audio_rescue.models import (
    AcousticEvidence,
    ConfidenceLevel,
)


@dataclass(frozen=True)
class AcousticThresholds:
    """Thresholds used to classify acoustic evidence."""

    strong_score2: float = 0.60
    strong_score4: float = 0.90
    strong_max_error: float = 2.5
    strong_min_frames: int = 200
    strong_min_streak4: int = 40
    max_control_score4: float = 0.10

    partial_score4: float = 0.15


DEFAULT_ACOUSTIC_THRESHOLDS = AcousticThresholds()


def classify_acoustic_evidence(
    evidence: AcousticEvidence,
    thresholds: AcousticThresholds = DEFAULT_ACOUSTIC_THRESHOLDS,
) -> ConfidenceLevel:
    """Classify acoustic comparison evidence."""

    control_ok = (
        evidence.control_score4
        <= thresholds.max_control_score4
    )

    strong = all([
        evidence.score2
        >= thresholds.strong_score2,

        evidence.score4
        >= thresholds.strong_score4,

        evidence.error
        <= thresholds.strong_max_error,

        evidence.frames
        >= thresholds.strong_min_frames,

        evidence.streak4
        >= thresholds.strong_min_streak4,

        control_ok,
    ])

    if strong:
        return ConfidenceLevel.STRONG

    partial = (
        evidence.score4
        >= thresholds.partial_score4
        and
        control_ok
    )

    if partial:
        return ConfidenceLevel.PARTIAL

    return ConfidenceLevel.WEAK
