from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from audio_rescue.models import (
    AcousticEvidence,
    ConfidenceLevel,
    MovePlan,
    Resolution,
    TrackIdentity,
)


def test_acoustic_evidence_keeps_measurements():
    evidence = AcousticEvidence(
        score2=0.923077,
        score4=1.0,
        error=1.036,
        frames=221,
        streak4=221,
        control_score4=0.005674,
        duration_delta=35.555,
    )

    assert evidence.score4 == 1.0
    assert evidence.frames == 221
    assert evidence.streak4 == 221
    assert evidence.duration_delta == 35.555


def test_identity_and_recording_confidence_are_separate():
    identity = TrackIdentity(
        artist="Los Bukis",
        title="Falso Amor",
    )

    resolution = Resolution(
        identity=identity,
        identity_confidence=ConfidenceLevel.STRONG,
        recording_confidence=ConfidenceLevel.PARTIAL,
        reason="identity_confirmed_recording_not_confirmed",
    )

    assert (
        resolution.identity_confidence
        == ConfidenceLevel.STRONG
    )

    assert (
        resolution.recording_confidence
        == ConfidenceLevel.PARTIAL
    )


def test_track_identity_can_store_collaborators():
    identity = TrackIdentity(
        artist="Grupo Firme",
        title="Mi Pretexto de Borracho",
        collaborators=(
            "Enigma Norteno",
        ),
    )

    assert identity.artist == "Grupo Firme"

    assert identity.collaborators == (
        "Enigma Norteno",
    )


def test_move_plan_is_not_authorized_by_default():
    plan = MovePlan(
        source=Path(
            r"C:\Musica_Ordenada\_REVISAR\f0001.mp3"
        ),
        destination=Path(
            r"C:\Musica_Ordenada\Grupo Firme\f0001.mp3"
        ),
        reason="test",
    )

    assert plan.authorized is False


def test_domain_models_are_immutable():
    evidence = AcousticEvidence(
        score2=0.5,
        score4=0.8,
        error=3.0,
        frames=220,
        streak4=20,
        control_score4=0.01,
    )

    with pytest.raises(
        FrozenInstanceError
    ):
        evidence.score4 = 1.0
