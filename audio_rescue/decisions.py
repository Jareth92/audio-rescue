"""Decision protection for Audio Rescue.

A stronger historical decision must not be silently overridden
by weaker later evidence.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum
from pathlib import Path


class DecisionStrength(IntEnum):
    """Relative strength of a decision or evidence source."""

    NONE = 0
    HEURISTIC = 10
    TEXTUAL = 20
    CATALOG = 30
    ACOUSTIC_PARTIAL = 40
    ACOUSTIC_STRONG = 50
    MANUAL_REVIEW = 60


@dataclass(frozen=True)
class HistoricalDecision:
    """Previously established disposition for one track."""

    path: Path
    action: str
    strength: DecisionStrength
    reason: str = ""


def may_reconsider(
    historical: HistoricalDecision,
    new_strength: DecisionStrength,
) -> bool:
    """Return whether new evidence is strong enough to reconsider.

    Equal strength is not enough. Reconsideration requires
    strictly stronger evidence.
    """

    return new_strength > historical.strength


def protect_parked_decision(
    historical: HistoricalDecision,
    new_strength: DecisionStrength,
) -> None:
    """Raise when weaker/equal evidence attempts to revive PARKED."""

    if historical.action.casefold() != "parked":
        return

    if not may_reconsider(
        historical,
        new_strength,
    ):
        raise PermissionError(
            "Historical PARKED decision is protected."
        )
