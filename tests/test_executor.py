from pathlib import Path

import pytest

from audio_rescue.executor import (
    execute_move_plan,
)
from audio_rescue.models import MovePlan
from audio_rescue.planner import (
    authorize_move_plan,
)


def make_library(tmp_path: Path):
    review = tmp_path / "_REVISAR"
    artist = tmp_path / "Grupo Firme"

    review.mkdir()
    artist.mkdir()

    return review, artist


def test_unauthorized_plan_cannot_move(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    source = review / "song.mp3"
    destination = artist / "song.mp3"

    source.write_bytes(
        b"audio-test"
    )

    plan = MovePlan(
        source=source,
        destination=destination,
        reason="test",
    )

    with pytest.raises(
        PermissionError
    ):
        execute_move_plan(
            plan,
            review,
        )

    assert source.exists()
    assert not destination.exists()


def test_authorized_plan_moves_file(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    source = review / "song.mp3"
    destination = artist / "song.mp3"

    payload = b"audio-test"

    source.write_bytes(
        payload
    )

    plan = MovePlan(
        source=source,
        destination=destination,
        reason="strong_identity",
    )

    authorized = authorize_move_plan(
        plan,
        review,
    )

    result = execute_move_plan(
        authorized,
        review,
    )

    assert result == destination

    assert not source.exists()
    assert destination.exists()

    assert destination.read_bytes() == payload


def test_execution_never_overwrites_existing_file(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    source = review / "song.mp3"
    destination = artist / "song.mp3"

    source.write_bytes(
        b"source"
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

    # Filesystem changes after authorization.
    destination.write_bytes(
        b"existing-destination"
    )

    with pytest.raises(
        RuntimeError
    ):
        execute_move_plan(
            authorized,
            review,
        )

    assert source.read_bytes() == b"source"

    assert (
        destination.read_bytes()
        == b"existing-destination"
    )


def test_execution_rechecks_source_exists(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    source = review / "song.mp3"
    destination = artist / "song.mp3"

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

    # Source disappears after authorization.
    source.unlink()

    with pytest.raises(
        RuntimeError
    ):
        execute_move_plan(
            authorized,
            review,
        )

    assert not destination.exists()


def test_execution_rechecks_destination_folder(
    tmp_path,
):
    review, artist = make_library(
        tmp_path
    )

    source = review / "song.mp3"
    destination = artist / "song.mp3"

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

    # Destination folder disappears after authorization.
    artist.rmdir()

    with pytest.raises(
        RuntimeError
    ):
        execute_move_plan(
            authorized,
            review,
        )

    assert source.exists()
