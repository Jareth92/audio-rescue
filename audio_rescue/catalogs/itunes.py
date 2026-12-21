"""iTunes Search API provider for Audio Rescue.

External catalog results are candidates only.
They never establish identity or authorize filesystem actions.
"""

from __future__ import annotations

import json

from dataclasses import dataclass
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen


ITUNES_SEARCH_URL = (
    "https://itunes.apple.com/search"
)


class ITunesError(RuntimeError):
    """Raised when the iTunes provider fails."""


@dataclass(frozen=True)
class ITunesCandidate:
    track_id: int
    artist: str
    title: str

    duration_seconds: float | None = None
    preview_url: str = ""
    collection: str = ""


def search_tracks(
    term: str,
    *,
    country: str = "MX",
    limit: int = 10,
    timeout_seconds: float = 20.0,
) -> tuple[ITunesCandidate, ...]:
    """Search the iTunes music catalog."""

    term = term.strip()

    if not term:
        raise ValueError(
            "Search term cannot be empty."
        )

    country = country.strip().upper()

    if len(country) != 2:
        raise ValueError(
            "country must be a two-letter code."
        )

    if not 1 <= limit <= 200:
        raise ValueError(
            "limit must be between 1 and 200."
        )

    if timeout_seconds <= 0:
        raise ValueError(
            "timeout_seconds must be positive."
        )

    params = urlencode(
        {
            "term": term,
            "country": country,
            "media": "music",
            "entity": "song",
            "limit": limit,
        }
    )

    url = (
        ITUNES_SEARCH_URL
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
        raise ITunesError(
            f"iTunes request failed: {exc}"
        ) from exc

    results = payload.get(
        "results",
        (),
    )

    candidates = []

    for item in results:

        if item.get("kind") != "song":
            continue

        artist = str(
            item.get(
                "artistName",
                "",
            )
        ).strip()

        title = str(
            item.get(
                "trackName",
                "",
            )
        ).strip()

        if not artist or not title:
            continue

        try:
            track_id = int(
                item["trackId"]
            )

        except (
            KeyError,
            TypeError,
            ValueError,
        ):
            continue

        duration_seconds = None

        milliseconds = item.get(
            "trackTimeMillis"
        )

        if milliseconds is not None:
            try:
                duration_seconds = (
                    float(milliseconds)
                    / 1000.0
                )
            except (
                TypeError,
                ValueError,
            ):
                duration_seconds = None

        preview_url = str(
            item.get(
                "previewUrl",
                "",
            )
        ).strip()

        collection = str(
            item.get(
                "collectionName",
                "",
            )
        ).strip()

        candidates.append(
            ITunesCandidate(
                track_id=track_id,
                artist=artist,
                title=title,
                duration_seconds=duration_seconds,
                preview_url=preview_url,
                collection=collection,
            )
        )

    return tuple(
        candidates
    )
