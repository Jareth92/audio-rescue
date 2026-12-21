"""Preflight planning for Audio Rescue.

This module may inspect filesystem state and authorize a MovePlan.
It must never move, rename, delete, or overwrite files.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from audio_rescue.models import MovePlan


def preflight_move_plan(
    plan: MovePlan,
    review_root: Path,
) -> tuple[str, ...]:
    """Return every safety problem found in a proposed move."""

    problems: list[str] = []

    source = plan.source
    destination = plan.destination

    if not source.exists():
        problems.append(
            "SOURCE_MISSING"
        )

    if source.exists():
        try:
            source_parent = source.parent.resolve()
            expected_parent = review_root.resolve()

            if source_parent != expected_parent:
                problems.append(
                    "SOURCE_OUTSIDE_REVIEW"
                )

        except OSError:
            problems.append(
                "SOURCE_RESOLUTION_ERROR"
            )

    if not destination.parent.is_dir():
        problems.append(
            "DESTINATION_FOLDER_MISSING"
        )

    if destination.exists():
        problems.append(
            "DESTINATION_COLLISION"
        )

    try:
        if source.resolve() == destination.resolve():
            problems.append(
                "SOURCE_EQUALS_DESTINATION"
            )

    except OSError:
        problems.append(
            "PATH_RESOLUTION_ERROR"
        )

    return tuple(
        problems
    )


def authorize_move_plan(
    plan: MovePlan,
    review_root: Path,
) -> MovePlan:
    """Authorize a copy of the plan only when preflight is clean.

    This function does NOT execute the move.
    """

    problems = preflight_move_plan(
        plan,
        review_root,
    )

    if problems:
        joined = ", ".join(
            problems
        )

        raise ValueError(
            f"Move plan rejected: {joined}"
        )

    return replace(
        plan,
        authorized=True,
    )
