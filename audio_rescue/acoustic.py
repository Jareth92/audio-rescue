"""Raw Chromaprint comparison for Audio Rescue.

This module compares acoustic fingerprints and produces measurements.
It does not establish track identity or authorize filesystem actions.
"""

from __future__ import annotations

import math

from dataclasses import dataclass
from typing import Sequence

from audio_rescue.models import AcousticEvidence


@dataclass(frozen=True)
class _AlignmentMetrics:
    score2: float
    score4: float
    error: float
    frames: int
    streak4: int
    offset: int


def _validate_fingerprint(
    fingerprint: Sequence[int],
) -> tuple[int, ...]:
    """Validate and freeze one raw Chromaprint fingerprint."""

    values = tuple(
        fingerprint
    )

    if not values:
        raise ValueError(
            "Fingerprint cannot be empty."
        )

    for value in values:
        if (
            not isinstance(value, int)
            or isinstance(value, bool)
        ):
            raise TypeError(
                "Raw fingerprint values must be integers."
            )

    return values


def _required_overlap(
    first_length: int,
    second_length: int,
    *,
    min_overlap_frames: int,
    min_overlap_ratio: float,
) -> int:
    """Calculate the minimum acceptable alignment overlap."""

    shorter = min(
        first_length,
        second_length,
    )

    ratio_requirement = math.ceil(
        shorter
        * min_overlap_ratio
    )

    return min(
        shorter,
        max(
            min_overlap_frames,
            ratio_requirement,
        ),
    )


def _alignment_distances(
    first: tuple[int, ...],
    second: tuple[int, ...],
    offset: int,
) -> tuple[int, ...]:
    """Return bit distances for one temporal alignment."""

    if offset >= 0:
        first_start = offset
        second_start = 0

    else:
        first_start = 0
        second_start = -offset

    available_first = (
        len(first)
        - first_start
    )

    available_second = (
        len(second)
        - second_start
    )

    frames = min(
        available_first,
        available_second,
    )

    if frames <= 0:
        return ()

    return tuple(
        (
            first[
                first_start + index
            ]
            ^ second[
                second_start + index
            ]
        ).bit_count()
        for index in range(
            frames
        )
    )


def _longest_streak(
    distances: Sequence[int],
    maximum_error: int,
) -> int:
    """Return longest consecutive acceptable frame streak."""

    longest = 0
    current = 0

    for distance in distances:

        if distance <= maximum_error:
            current += 1

            if current > longest:
                longest = current

        else:
            current = 0

    return longest


def _metrics_for_alignment(
    distances: tuple[int, ...],
    offset: int,
) -> _AlignmentMetrics:
    """Calculate acoustic metrics for one alignment."""

    frames = len(
        distances
    )

    score2 = (
        sum(
            distance <= 2
            for distance in distances
        )
        / frames
    )

    score4 = (
        sum(
            distance <= 4
            for distance in distances
        )
        / frames
    )

    error = (
        sum(
            distances
        )
        / frames
    )

    streak4 = _longest_streak(
        distances,
        4,
    )

    return _AlignmentMetrics(
        score2=score2,
        score4=score4,
        error=error,
        frames=frames,
        streak4=streak4,
        offset=offset,
    )


def _best_alignment(
    first: tuple[int, ...],
    second: tuple[int, ...],
    *,
    max_offset: int,
    min_overlap_frames: int,
    min_overlap_ratio: float,
) -> _AlignmentMetrics:
    """Find the strongest allowed temporal alignment."""

    required = _required_overlap(
        len(first),
        len(second),
        min_overlap_frames=min_overlap_frames,
        min_overlap_ratio=min_overlap_ratio,
    )

    candidates: list[
        _AlignmentMetrics
    ] = []

    for offset in range(
        -max_offset,
        max_offset + 1,
    ):
        distances = _alignment_distances(
            first,
            second,
            offset,
        )

        if len(distances) < required:
            continue

        candidates.append(
            _metrics_for_alignment(
                distances,
                offset,
            )
        )

    if not candidates:
        raise ValueError(
            "Fingerprints do not have enough overlap."
        )

    return max(
        candidates,
        key=lambda item: (
            item.score4,
            item.score2,
            -item.error,
            item.frames,
            -abs(item.offset),
        ),
    )


def compare_raw_fingerprints(
    first: Sequence[int],
    second: Sequence[int],
    *,
    control: Sequence[int] | None = None,
    max_offset: int = 120,
    min_overlap_frames: int = 20,
    min_overlap_ratio: float = 0.50,
    duration_delta: float | None = None,
) -> AcousticEvidence:
    """Compare two raw Chromaprint fingerprints.

    The optional control fingerprint is measured independently.
    Its score4 becomes control_score4.

    No identity decision is made here.
    """

    if max_offset < 0:
        raise ValueError(
            "max_offset cannot be negative."
        )

    if min_overlap_frames <= 0:
        raise ValueError(
            "min_overlap_frames must be positive."
        )

    if not (
        0.0
        < min_overlap_ratio
        <= 1.0
    ):
        raise ValueError(
            "min_overlap_ratio must be between 0 and 1."
        )

    first_values = _validate_fingerprint(
        first
    )

    second_values = _validate_fingerprint(
        second
    )

    best = _best_alignment(
        first_values,
        second_values,
        max_offset=max_offset,
        min_overlap_frames=min_overlap_frames,
        min_overlap_ratio=min_overlap_ratio,
    )

    control_score4 = 0.0

    if control is not None:
        control_values = _validate_fingerprint(
            control
        )

        control_metrics = _best_alignment(
            first_values,
            control_values,
            max_offset=max_offset,
            min_overlap_frames=min_overlap_frames,
            min_overlap_ratio=min_overlap_ratio,
        )

        control_score4 = (
            control_metrics.score4
        )

    return AcousticEvidence(
        score2=best.score2,
        score4=best.score4,
        error=best.error,
        frames=best.frames,
        streak4=best.streak4,
        control_score4=control_score4,
        duration_delta=duration_delta,
    )


def compare_raw_fragment(
    full_fingerprint,
    fragment_fingerprint,
    *,
    control=None,
    min_overlap_frames: int = 20,
    min_overlap_ratio: float = 0.90,
    duration_delta: float | None = None,
) -> AcousticEvidence:
    """Compare a short fragment against anywhere in a full fingerprint.

    This is intended for previews or excerpts whose temporal
    position inside the complete recording is unknown.
    """

    return compare_raw_fingerprints(
        full_fingerprint,
        fragment_fingerprint,
        control=control,

        # Search the entire full recording.
        max_offset=max(
            len(full_fingerprint),
            len(fragment_fingerprint),
        ),

        min_overlap_frames=min_overlap_frames,
        min_overlap_ratio=min_overlap_ratio,
        duration_delta=duration_delta,
    )
