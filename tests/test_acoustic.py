import pytest

from audio_rescue.acoustic import (
    compare_raw_fingerprints,
)
from audio_rescue.confidence import (
    classify_acoustic_evidence,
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


def test_identical_fingerprints_are_perfect():
    fingerprint = make_fingerprint()

    result = compare_raw_fingerprints(
        fingerprint,
        fingerprint,
    )

    assert result.score2 == 1.0
    assert result.score4 == 1.0
    assert result.error == 0.0
    assert result.frames == 240
    assert result.streak4 == 240


def test_one_bit_difference_stays_inside_score2():
    first = make_fingerprint()

    second = tuple(
        value ^ 0b1
        for value in first
    )

    result = compare_raw_fingerprints(
        first,
        second,
        max_offset=0,
    )

    assert result.score2 == 1.0
    assert result.score4 == 1.0
    assert result.error == 1.0


def test_three_bit_difference_fails_score2_but_passes_score4():
    first = make_fingerprint()

    second = tuple(
        value ^ 0b111
        for value in first
    )

    result = compare_raw_fingerprints(
        first,
        second,
        max_offset=0,
    )

    assert result.score2 == 0.0
    assert result.score4 == 1.0
    assert result.error == 3.0


def test_five_bit_difference_fails_score4():
    first = make_fingerprint()

    second = tuple(
        value ^ 0b11111
        for value in first
    )

    result = compare_raw_fingerprints(
        first,
        second,
        max_offset=0,
    )

    assert result.score2 == 0.0
    assert result.score4 == 0.0
    assert result.error == 5.0
    assert result.streak4 == 0


def test_temporal_shift_is_found():
    fingerprint = make_fingerprint()

    prefix = tuple(
        0xAAAAAAAA ^ index
        for index in range(
            12
        )
    )

    shifted = (
        prefix
        + fingerprint
    )

    result = compare_raw_fingerprints(
        fingerprint,
        shifted,
        max_offset=20,
    )

    assert result.score2 == 1.0
    assert result.score4 == 1.0
    assert result.error == 0.0
    assert result.frames == 240
    assert result.streak4 == 240


def test_unrelated_control_has_low_score():
    fingerprint = make_fingerprint()

    control = tuple(
        value ^ 0xFFFFFFFF
        for value in fingerprint
    )

    result = compare_raw_fingerprints(
        fingerprint,
        fingerprint,
        control=control,
        max_offset=0,
    )

    assert result.score4 == 1.0
    assert result.control_score4 == 0.0


def test_identical_control_is_detected():
    fingerprint = make_fingerprint()

    result = compare_raw_fingerprints(
        fingerprint,
        fingerprint,
        control=fingerprint,
        max_offset=0,
    )

    assert result.control_score4 == 1.0


def test_duration_delta_is_preserved():
    fingerprint = make_fingerprint()

    result = compare_raw_fingerprints(
        fingerprint,
        fingerprint,
        duration_delta=35.555,
    )

    assert result.duration_delta == pytest.approx(
        35.555
    )


def test_perfect_long_match_integrates_with_confidence():
    fingerprint = make_fingerprint()

    evidence = compare_raw_fingerprints(
        fingerprint,
        fingerprint,
    )

    assert classify_acoustic_evidence(
        evidence
    ) == ConfidenceLevel.STRONG


def test_empty_fingerprint_is_rejected():
    fingerprint = make_fingerprint()

    with pytest.raises(
        ValueError,
        match="empty",
    ):
        compare_raw_fingerprints(
            (),
            fingerprint,
        )


def test_non_integer_raw_value_is_rejected():
    fingerprint = make_fingerprint()

    invalid = (
        1,
        2,
        "three",
    )

    with pytest.raises(
        TypeError,
    ):
        compare_raw_fingerprints(
            invalid,
            fingerprint,
        )


def test_negative_max_offset_is_rejected():
    fingerprint = make_fingerprint()

    with pytest.raises(
        ValueError,
        match="max_offset",
    ):
        compare_raw_fingerprints(
            fingerprint,
            fingerprint,
            max_offset=-1,
        )


def test_middle_fragment_can_be_found_across_full_track():
    from audio_rescue.acoustic import (
        compare_raw_fragment,
    )

    full = make_fingerprint(
        900
    )

    fragment = full[
        400:621
    ]

    result = compare_raw_fragment(
        full,
        fragment,
    )

    assert result.score2 == 1.0
    assert result.score4 == 1.0
    assert result.error == 0.0
    assert result.frames == 221
    assert result.streak4 == 221


def test_middle_fragment_can_reach_strong_confidence():
    from audio_rescue.acoustic import (
        compare_raw_fragment,
    )

    full = make_fingerprint(
        900
    )

    fragment = full[
        500:721
    ]

    evidence = compare_raw_fragment(
        full,
        fragment,
    )

    assert classify_acoustic_evidence(
        evidence
    ) == ConfidenceLevel.STRONG
