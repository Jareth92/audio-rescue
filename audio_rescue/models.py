"""Domain models used across Audio Rescue."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from pathlib import Path


class ConfidenceLevel(str, Enum):
    """Generic confidence level for a resolution."""

    UNKNOWN = "unknown"
    WEAK = "weak"
    PARTIAL = "partial"
    STRONG = "strong"


@dataclass(frozen=True)
class AcousticEvidence:
    """Measurements produced by an acoustic comparison."""

    score2: float
    score4: float
    error: float
    frames: int
    streak4: int
    control_score4: float
    duration_delta: float | None = None


@dataclass(frozen=True)
class TrackIdentity:
    """Resolved or proposed musical identity."""

    artist: str
    title: str
    album: str = ""
    collaborators: tuple[str, ...] = ()


@dataclass(frozen=True)
class Resolution:
    """Result of the identity-resolution stage.

    Identity confidence and recording confidence are intentionally
    independent.
    """

    identity: TrackIdentity | None

    identity_confidence: ConfidenceLevel = (
        ConfidenceLevel.UNKNOWN
    )

    recording_confidence: ConfidenceLevel = (
        ConfidenceLevel.UNKNOWN
    )

    reason: str = ""


@dataclass(frozen=True)
class MovePlan:
    """A proposed filesystem operation.

    Creating this object does not mean the move is authorized.
    """

    source: Path
    destination: Path
    reason: str
    authorized: bool = False
