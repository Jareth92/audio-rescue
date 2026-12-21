from pathlib import Path

import pytest

from audio_rescue.models import MovePlan
from audio_rescue.planner import (
    authorize_move_plan,
    preflight_move_plan,
)


def make_library(tmp_path: Path):
    review = (
        tmp_path
        / "_REVISAR"
    )

    artist = (
        tmp_path
        / "Grupo Firme"
    )

    review.mkdir()
    artist.mkdir()

    return review, artist


def test_clean_plan_has_no_preflight_problems(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    source = (
        review
        / "song.mp3"
    )

    source.write_bytes(
        b"audio-test"
    )

    plan = MovePlan(
        source=source,
        destination=(
            artist
            / source.name
        ),
        reason="strong_identity",
    )

    assert preflight_move_plan(
        plan,
        review,
    ) == ()


def test_authorization_does_not_move_file(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    source = (
        review
        / "song.mp3"
    )

    destination = (
        artist
        / "song.mp3"
    )

    source.write_bytes(
        b"audio-test"
    )

    plan = MovePlan(
        source=source,
        destination=destination,
        reason="test",
    )

    authorized = authorize_move_plan(
        plan,
        review,
    )

    assert authorized.authorized is True

    assert source.exists()
    assert not destination.exists()


def test_missing_source_is_rejected(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    plan = MovePlan(
        source=(
            review
            / "missing.mp3"
        ),
        destination=(
            artist
            / "missing.mp3"
        ),
        reason="test",
    )

    problems = preflight_move_plan(
        plan,
        review,
    )

    assert (
        "SOURCE_MISSING"
        in problems
    )


def test_source_outside_review_is_rejected(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    outside = (
        tmp_path
        / "outside.mp3"
    )

    outside.write_bytes(
        b"audio-test"
    )

    plan = MovePlan(
        source=outside,
        destination=(
            artist
            / outside.name
        ),
        reason="test",
    )

    problems = preflight_move_plan(
        plan,
        review,
    )

    assert (
        "SOURCE_OUTSIDE_REVIEW"
        in problems
    )


def test_destination_collision_is_rejected(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    source = (
        review
        / "song.mp3"
    )

    destination = (
        artist
        / "song.mp3"
    )

    source.write_bytes(
        b"source"
    )

    destination.write_bytes(
        b"existing"
    )

    plan = MovePlan(
        source=source,
        destination=destination,
        reason="test",
    )

    problems = preflight_move_plan(
        plan,
        review,
    )

    assert (
        "DESTINATION_COLLISION"
        in problems
    )

    with pytest.raises(
        ValueError
    ):
        authorize_move_plan(
            plan,
            review,
        )


def test_missing_destination_folder_is_rejected(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    source = (
        review
        / "song.mp3"
    )

    source.write_bytes(
        b"audio-test"
    )

    missing_folder = (
        tmp_path
        / "No Existe"
    )

    plan = MovePlan(
        source=source,
        destination=(
            missing_folder
            / "song.mp3"
        ),
        reason="test",
    )

    problems = preflight_move_plan(
        plan,
        review,
    )

    assert (
        "DESTINATION_FOLDER_MISSING"
        in problems
    )
