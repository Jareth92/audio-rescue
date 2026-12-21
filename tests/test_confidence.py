from audio_rescue.confidence import (
    classify_acoustic_evidence,
)
from audio_rescue.models import (
    AcousticEvidence,
    ConfidenceLevel,
)


def test_el_panal_is_strong_despite_large_duration_delta():
    evidence = AcousticEvidence(
        score2=0.923077,
        score4=1.0,
        error=1.036,
        frames=221,
        streak4=221,
        control_score4=0.005674,
        duration_delta=35.555,
    )

    assert (
        classify_acoustic_evidence(evidence)
        == ConfidenceLevel.STRONG
    )


def test_gerardo_monedas_is_strong():
    evidence = AcousticEvidence(
        score2=0.733032,
        score4=0.972851,
        error=1.819,
        frames=221,
        streak4=116,
        control_score4=0.003945,
        duration_delta=9.096,
    )

    assert (
        classify_acoustic_evidence(evidence)
        == ConfidenceLevel.STRONG
    )


def test_grupo_control_is_only_partial():
    evidence = AcousticEvidence(
        score2=0.063636,
        score4=0.240909,
        error=6.477,
        frames=220,
        streak4=7,
        control_score4=0.005814,
        duration_delta=9.122,
    )

    assert (
        classify_acoustic_evidence(evidence)
        == ConfidenceLevel.PARTIAL
    )


def test_el_guero_is_partial_not_strong():
    evidence = AcousticEvidence(
        score2=0.588235,
        score4=0.895928,
        error=2.425,
        frames=221,
        streak4=24,
        control_score4=0.038793,
        duration_delta=30.516,
    )

    assert (
        classify_acoustic_evidence(evidence)
        == ConfidenceLevel.PARTIAL
    )


def test_noise_level_match_is_weak():
    evidence = AcousticEvidence(
        score2=0.0,
        score4=0.009091,
        error=15.7,
        frames=220,
        streak4=2,
        control_score4=0.005877,
        duration_delta=9.546,
    )

    assert (
        classify_acoustic_evidence(evidence)
        == ConfidenceLevel.WEAK
    )


def test_high_control_blocks_strong_classification():
    evidence = AcousticEvidence(
        score2=0.95,
        score4=0.99,
        error=1.0,
        frames=221,
        streak4=150,
        control_score4=0.25,
    )

    assert (
        classify_acoustic_evidence(evidence)
        == ConfidenceLevel.WEAK
    )


def test_threshold_boundary_is_strong():
    evidence = AcousticEvidence(
        score2=0.60,
        score4=0.90,
        error=2.5,
        frames=200,
        streak4=40,
        control_score4=0.10,
    )

    assert (
        classify_acoustic_evidence(evidence)
        == ConfidenceLevel.STRONG
    )
