from urllib.error import URLError
from urllib.parse import parse_qs, urlparse

import pytest

from audio_rescue.catalogs.itunes import (
    ITunesError,
    search_tracks,
)


class FakeResponse:
    def __enter__(self):
        return self

    def __exit__(
        self,
        exc_type,
        exc_value,
        traceback,
    ):
        return False


def test_valid_song_result_is_parsed(
    monkeypatch,
):
    payload = {
        "resultCount": 1,
        "results": [
            {
                "kind": "song",
                "trackId": 123456,
                "artistName": "Grupo Frontera",
                "trackName": "La Ladrona",
                "trackTimeMillis": 181500,
                "previewUrl": (
                    "https://example.com/preview.m4a"
                ),
                "collectionName": "Album Test",
            }
        ],
    }

    monkeypatch.setattr(
        "audio_rescue.catalogs.itunes.urlopen",
        lambda url, timeout: FakeResponse(),
    )

    monkeypatch.setattr(
        "audio_rescue.catalogs.itunes.json.load",
        lambda response: payload,
    )

    result = search_tracks(
        "Grupo Frontera La Ladrona"
    )

    assert len(result) == 1

    candidate = result[0]

    assert candidate.track_id == 123456
    assert candidate.artist == "Grupo Frontera"
    assert candidate.title == "La Ladrona"

    assert candidate.duration_seconds == pytest.approx(
        181.5
    )

    assert (
        candidate.preview_url
        == "https://example.com/preview.m4a"
    )

    assert candidate.collection == "Album Test"


def test_request_contains_expected_parameters(
    monkeypatch,
):
    captured = {}

    def fake_urlopen(
        url,
        timeout,
    ):
        captured["url"] = url
        captured["timeout"] = timeout

        return FakeResponse()

    monkeypatch.setattr(
        "audio_rescue.catalogs.itunes.urlopen",
        fake_urlopen,
    )

    monkeypatch.setattr(
        "audio_rescue.catalogs.itunes.json.load",
        lambda response: {
            "resultCount": 0,
            "results": [],
        },
    )

    search_tracks(
        "Christian Nodal La Sinverguenza",
        country="MX",
        limit=7,
        timeout_seconds=12.5,
    )

    parsed = urlparse(
        captured["url"]
    )

    params = parse_qs(
        parsed.query
    )

    assert params["term"] == [
        "Christian Nodal La Sinverguenza"
    ]

    assert params["country"] == [
        "MX"
    ]

    assert params["media"] == [
        "music"
    ]

    assert params["entity"] == [
        "song"
    ]

    assert params["limit"] == [
        "7"
    ]

    assert captured["timeout"] == pytest.approx(
        12.5
    )


def test_empty_search_term_is_rejected():
    with pytest.raises(
        ValueError,
        match="Search term",
    ):
        search_tracks(
            "   "
        )


def test_invalid_country_is_rejected():
    with pytest.raises(
        ValueError,
        match="two-letter",
    ):
        search_tracks(
            "test",
            country="MEX",
        )


def test_limit_below_range_is_rejected():
    with pytest.raises(
        ValueError,
        match="limit",
    ):
        search_tracks(
            "test",
            limit=0,
        )


def test_limit_above_range_is_rejected():
    with pytest.raises(
        ValueError,
        match="limit",
    ):
        search_tracks(
            "test",
            limit=201,
        )


def test_network_error_is_wrapped(
    monkeypatch,
):
    def fake_urlopen(
        url,
        timeout,
    ):
        raise URLError(
            "network down"
        )

    monkeypatch.setattr(
        "audio_rescue.catalogs.itunes.urlopen",
        fake_urlopen,
    )

    with pytest.raises(
        ITunesError,
        match="request failed",
    ):
        search_tracks(
            "Grupo Frontera La Ladrona"
        )


def test_non_song_and_malformed_results_are_skipped(
    monkeypatch,
):
    payload = {
        "results": [
            {
                "kind": "music-video",
                "trackId": 1,
                "artistName": "Wrong",
                "trackName": "Wrong",
            },
            {
                "kind": "song",
                "trackId": 2,
                "artistName": "",
                "trackName": "Missing Artist",
            },
            {
                "kind": "song",
                "trackId": "bad-id",
                "artistName": "Artist",
                "trackName": "Bad ID",
            },
            {
                "kind": "song",
                "trackId": 99,
                "artistName": "Grupo Firme",
                "trackName": "Test Song",
                "trackTimeMillis": "bad-duration",
            },
        ],
    }

    monkeypatch.setattr(
        "audio_rescue.catalogs.itunes.urlopen",
        lambda url, timeout: FakeResponse(),
    )

    monkeypatch.setattr(
        "audio_rescue.catalogs.itunes.json.load",
        lambda response: payload,
    )

    result = search_tracks(
        "test"
    )

    assert len(result) == 1

    assert result[0].track_id == 99
    assert result[0].artist == "Grupo Firme"
    assert result[0].title == "Test Song"

    assert result[0].duration_seconds is None
