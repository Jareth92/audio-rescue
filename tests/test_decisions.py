from pathlib import Path

import pytest

from audio_rescue.decisions import (
    DecisionStrength,
    HistoricalDecision,
    may_reconsider,
    protect_parked_decision,
)


def parked(
    strength=DecisionStrength.MANUAL_REVIEW,
):
    return HistoricalDecision(
        path=Path("song.mp3"),
        action="PARKED",
        strength=strength,
        reason="previous investigation",
    )


def test_weaker_evidence_cannot_reconsider():
    decision = parked()

    assert may_reconsider(
        decision,
        DecisionStrength.TEXTUAL,
    ) is False


def test_equal_evidence_cannot_reconsider():
    decision = parked(
        DecisionStrength.ACOUSTIC_PARTIAL
    )

    assert may_reconsider(
        decision,
        DecisionStrength.ACOUSTIC_PARTIAL,
    ) is False


def test_stronger_evidence_can_reconsider():
    decision = parked(
        DecisionStrength.ACOUSTIC_PARTIAL
    )

    assert may_reconsider(
        decision,
        DecisionStrength.ACOUSTIC_STRONG,
    ) is True


def test_protected_parked_decision_raises():
    decision = parked()

    with pytest.raises(
        PermissionError,
        match="protected",
    ):
        protect_parked_decision(
            decision,
            DecisionStrength.HEURISTIC,
        )


def test_stronger_evidence_may_reopen_parked_case():
    decision = parked(
        DecisionStrength.CATALOG
    )

    protect_parked_decision(
        decision,
        DecisionStrength.ACOUSTIC_STRONG,
    )


def test_non_parked_decision_is_not_blocked():
    decision = HistoricalDecision(
        path=Path("song.mp3"),
        action="MOVE",
        strength=DecisionStrength.MANUAL_REVIEW,
    )

    protect_parked_decision(
        decision,
        DecisionStrength.HEURISTIC,
    )
