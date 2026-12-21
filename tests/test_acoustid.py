from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse

import pytest

from audio_rescue.catalogs.acoustid import (
    AcoustIDError,
    lookup_fingerprint,
)
from audio_rescue.fingerprint import (
    FingerprintResult,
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


def compressed_result(
    fingerprint="AQAA_TEST",
):
    return FingerprintResult(
        path=Path("song.mp3"),
        duration_seconds=123.4,
        fingerprint=fingerprint,
        raw=False,
    )


def test_valid_response_is_parsed(
    monkeypatch,
):
    payload = {
        "status": "ok",
        "results": [
            {
                "id": "acoustid-123",
                "score": 0.987,
                "recordings": [
                    {
                        "id": "recording-1",
                    },
                    {
                        "id": "recording-2",
                    },
                ],
            }
        ],
    }

    monkeypatch.setattr(
        "audio_rescue.catalogs.acoustid.urlopen",
        lambda url, timeout: FakeResponse(),
    )

    monkeypatch.setattr(
        "audio_rescue.catalogs.acoustid.json.load",
        lambda response: payload,
    )

    result = lookup_fingerprint(
        compressed_result(),
        "client-test",
    )

    assert len(result) == 1

    candidate = result[0]

    assert candidate.acoustid_id == "acoustid-123"
    assert candidate.score == pytest.approx(
        0.987
    )

    assert candidate.recording_ids == (
        "recording-1",
        "recording-2",
    )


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
        "audio_rescue.catalogs.acoustid.urlopen",
        fake_urlopen,
    )

    monkeypatch.setattr(
        "audio_rescue.catalogs.acoustid.json.load",
        lambda response: {
            "status": "ok",
            "results": [],
        },
    )

    lookup_fingerprint(
        compressed_result(),
        "abc123",
        timeout_seconds=7.5,
    )

    parsed = urlparse(
        captured["url"]
    )

    params = parse_qs(
        parsed.query
    )

    assert params["client"] == [
        "abc123"
    ]

    assert params["duration"] == [
        "123"
    ]

    assert params["fingerprint"] == [
        "AQAA_TEST"
    ]

    assert params["meta"] == [
        "recordingids"
    ]

    assert params["format"] == [
        "json"
    ]

    assert captured["timeout"] == pytest.approx(
        7.5
    )


def test_raw_fingerprint_is_rejected():
    raw = FingerprintResult(
        path=Path("song.mp3"),
        duration_seconds=100.0,
        fingerprint=(
            1,
            2,
            3,
        ),
        raw=True,
    )

    with pytest.raises(
        ValueError,
        match="compressed fingerprint",
    ):
        lookup_fingerprint(
            raw,
            "client-test",
        )


def test_empty_client_key_is_rejected():
    with pytest.raises(
        ValueError,
        match="client key",
    ):
        lookup_fingerprint(
            compressed_result(),
            "   ",
        )


def test_empty_fingerprint_is_rejected():
    with pytest.raises(
        ValueError,
        match="Fingerprint cannot be empty",
    ):
        lookup_fingerprint(
            compressed_result(
                "   "
            ),
            "client-test",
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
        "audio_rescue.catalogs.acoustid.urlopen",
        fake_urlopen,
    )

    with pytest.raises(
        AcoustIDError,
        match="request failed",
    ):
        lookup_fingerprint(
            compressed_result(),
            "client-test",
        )


def test_acoustid_error_status_is_rejected(
    monkeypatch,
):
    monkeypatch.setattr(
        "audio_rescue.catalogs.acoustid.urlopen",
        lambda url, timeout: FakeResponse(),
    )

    monkeypatch.setattr(
        "audio_rescue.catalogs.acoustid.json.load",
        lambda response: {
            "status": "error",
            "error": {
                "code": 4,
                "message": "invalid client",
            },
        },
    )

    with pytest.raises(
        AcoustIDError,
        match="returned an error",
    ):
        lookup_fingerprint(
            compressed_result(),
            "bad-client",
        )


def test_malformed_candidates_are_skipped(
    monkeypatch,
):
    payload = {
        "status": "ok",
        "results": [
            {
                "id": "",
                "score": 0.9,
            },
            {
                "id": "bad-score",
                "score": "not-a-number",
            },
            {
                "id": "good-id",
                "score": "0.75",
                "recordings": [
                    {
                        "id": "",
                    },
                    {
                        "id": "recording-good",
                    },
                ],
            },
        ],
    }

    monkeypatch.setattr(
        "audio_rescue.catalogs.acoustid.urlopen",
        lambda url, timeout: FakeResponse(),
    )

    monkeypatch.setattr(
        "audio_rescue.catalogs.acoustid.json.load",
        lambda response: payload,
    )

    result = lookup_fingerprint(
        compressed_result(),
        "client-test",
    )

    assert len(result) == 1

    assert result[0].acoustid_id == "good-id"
    assert result[0].score == pytest.approx(
        0.75
    )

    assert result[0].recording_ids == (
        "recording-good",
    )
