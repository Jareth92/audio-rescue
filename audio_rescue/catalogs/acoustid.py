"""AcoustID lookup provider for Audio Rescue.

External results are evidence candidates only.
They never establish identity or authorize a move.
"""

from __future__ import annotations

import json

from dataclasses import dataclass
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from audio_rescue.fingerprint import FingerprintResult


ACOUSTID_LOOKUP_URL = (
    "https://api.acoustid.org/v2/lookup"
)


class AcoustIDError(RuntimeError):
    """Raised when the AcoustID provider fails."""


@dataclass(frozen=True)
class AcoustIDCandidate:
    """One candidate returned by AcoustID."""

    acoustid_id: str
    score: float
    recording_ids: tuple[str, ...] = ()


def lookup_fingerprint(
    fingerprint: FingerprintResult,
    client_key: str,
    *,
    timeout_seconds: float = 20.0,
) -> tuple[AcoustIDCandidate, ...]:
    """Query AcoustID using a compressed fingerprint."""

    if fingerprint.raw:
        raise ValueError(
            "AcoustID lookup requires a compressed fingerprint."
        )

    if not isinstance(
        fingerprint.fingerprint,
        str,
    ):
        raise TypeError(
            "Compressed fingerprint must be text."
        )

    compressed = fingerprint.fingerprint.strip()

    if not compressed:
        raise ValueError(
            "Fingerprint cannot be empty."
        )

    client_key = client_key.strip()

    if not client_key:
        raise ValueError(
            "AcoustID client key cannot be empty."
        )

    if timeout_seconds <= 0:
        raise ValueError(
            "timeout_seconds must be positive."
        )

    params = urlencode(
        {
            "client": client_key,
            "meta": "recordingids",
            "duration": round(
                fingerprint.duration_seconds
            ),
            "fingerprint": compressed,
            "format": "json",
        }
    )

    url = (
        ACOUSTID_LOOKUP_URL
        + "?"
        + params
    )

    try:
        with urlopen(
            url,
            timeout=timeout_seconds,
        ) as response:
            payload = json.load(
                response
            )

    except (
        URLError,
        OSError,
        ValueError,
    ) as exc:
        raise AcoustIDError(
            f"AcoustID request failed: {exc}"
        ) from exc

    if payload.get("status") != "ok":

        error = payload.get(
            "error",
            {},
        )

        raise AcoustIDError(
            "AcoustID returned an error: "
            + str(error)
        )

    candidates = []

    for result in payload.get(
        "results",
        (),
    ):

        acoustid_id = str(
            result.get(
                "id",
                "",
            )
        ).strip()

        if not acoustid_id:
            continue

        try:
            score = float(
                result.get(
                    "score",
                    0.0,
                )
            )

        except (
            TypeError,
            ValueError,
        ):
            continue

        recording_ids = []

        for recording in result.get(
            "recordings",
            (),
        ):

            recording_id = str(
                recording.get(
                    "id",
                    "",
                )
            ).strip()

            if recording_id:
                recording_ids.append(
                    recording_id
                )

        candidates.append(
            AcoustIDCandidate(
                acoustid_id=acoustid_id,
                score=score,
                recording_ids=tuple(
                    recording_ids
                ),
            )
        )

    return tuple(
        candidates
    )
