"""Title-only catalog probing for Audio Rescue.

This module is used when a recovered track has a plausible title
but no trustworthy artist identity.

The catalog generates identity candidates. Acoustic evidence then
evaluates them.

This module never authorizes identity or file movement.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import URLError
from urllib.request import urlretrieve

from audio_rescue.acoustic import (
    compare_raw_fragment,
)
from audio_rescue.catalog_admission import (
    clean_catalog_hypothesis,
)
from audio_rescue.catalogs.itunes import (
    search_tracks,
)
from audio_rescue.confidence import (
    classify_acoustic_evidence,
)
from audio_rescue.fingerprint import (
    FingerprintError,
    calculate_fingerprint,
)
from audio_rescue.models import (
    AcousticEvidence,
    ConfidenceLevel,
)
from audio_rescue.normalize import (
    normalize_text,
)


_CONFIDENCE_RANK = {
    ConfidenceLevel.UNKNOWN: 0,
    ConfidenceLevel.WEAK: 1,
    ConfidenceLevel.PARTIAL: 2,
    ConfidenceLevel.STRONG: 3,
}


@dataclass(frozen=True)
class TitleOnlyProbeCandidate:
    track_id: int
    artist: str
    title: str
    collection: str
    duration_seconds: float | None

    evidence: AcousticEvidence
    confidence: ConfidenceLevel


@dataclass(frozen=True)
class TitleOnlyProbeResult:
    query_path: Path
    raw_title: str
    search_term: str

    catalog_candidates: int
    preview_candidates: int

    tested_candidates: tuple[
        TitleOnlyProbeCandidate,
        ...
    ] = ()

    errors: tuple[str, ...] = ()

    @property
    def best(
        self,
    ) -> TitleOnlyProbeCandidate | None:

        if not self.tested_candidates:
            return None

        return max(
            self.tested_candidates,
            key=lambda item: (
                _CONFIDENCE_RANK[
                    item.confidence
                ],
                item.evidence.score4,
                item.evidence.score2,
                item.evidence.streak4,
                -item.evidence.error,
                item.evidence.frames,
            ),
        )

    @property
    def strong_identity_keys(
        self,
    ) -> tuple[
        tuple[str, str],
        ...
    ]:

        keys = {
            (
                normalize_text(
                    item.artist
                ),
                normalize_text(
                    item.title
                ),
            )
            for item
            in self.tested_candidates
            if (
                item.confidence
                == ConfidenceLevel.STRONG
            )
        }

        return tuple(
            sorted(keys)
        )

    @property
    def strong_identity_count(
        self,
    ) -> int:

        return len(
            self.strong_identity_keys
        )

    @property
    def decision(
        self,
    ) -> str:

        if self.strong_identity_count == 1:
            return (
                "CLEAR_STRONG_IDENTITY_CANDIDATE"
            )

        if self.strong_identity_count > 1:
            return (
                "AMBIGUOUS_STRONG_IDENTITIES"
            )

        if any(
            item.confidence
            == ConfidenceLevel.PARTIAL
            for item
            in self.tested_candidates
        ):
            return "PARTIAL_ONLY"

        if self.catalog_candidates == 0:
            return "NO_CATALOG"

        if self.preview_candidates == 0:
            return "NO_PREVIEWS"

        if (
            self.errors
            and not self.tested_candidates
        ):
            return "PREVIEW_ERROR"

        return "UNRESOLVED"


def probe_title_only(
    query_path: Path,
    fpcalc_path: Path,
    *,
    raw_title: str,
    country: str = "MX",
    limit: int = 10,
    timeout_seconds: float = 20.0,
) -> TitleOnlyProbeResult:
    """Search a title and acoustically test returned identities."""

    query_path = Path(
        query_path
    )

    fpcalc_path = Path(
        fpcalc_path
    )

    raw_title = raw_title.strip()

    if not raw_title:
        raise ValueError(
            "raw_title cannot be empty."
        )

    cleaned_title = (
        clean_catalog_hypothesis(
            raw_title
        )
    )

    search_term = normalize_text(
        cleaned_title
    )

    if not search_term:
        raise ValueError(
            "raw_title becomes empty after cleaning."
        )

    catalog = search_tracks(
        search_term,
        country=country,
        limit=limit,
        timeout_seconds=timeout_seconds,
    )

    previews = tuple(
        candidate
        for candidate in catalog
        if candidate.preview_url
    )

    if not previews:

        return TitleOnlyProbeResult(
            query_path=query_path,
            raw_title=raw_title,
            search_term=search_term,
            catalog_candidates=len(
                catalog
            ),
            preview_candidates=0,
        )

    query_fp = calculate_fingerprint(
        query_path,
        fpcalc_path,
        raw=True,
        timeout_seconds=60.0,
    )

    tested = []
    errors = []

    with TemporaryDirectory() as temp_dir:

        temp_root = Path(
            temp_dir
        )

        for index, candidate in enumerate(
            previews,
            start=1,
        ):

            preview_path = (
                temp_root
                / f"preview_{index}.m4a"
            )

            try:

                urlretrieve(
                    candidate.preview_url,
                    preview_path,
                )

                preview_fp = calculate_fingerprint(
                    preview_path,
                    fpcalc_path,
                    raw=True,
                    timeout_seconds=60.0,
                )

                duration_delta = None

                if (
                    candidate.duration_seconds
                    is not None
                ):
                    duration_delta = abs(
                        query_fp.duration_seconds
                        - candidate.duration_seconds
                    )

                evidence = compare_raw_fragment(
                    query_fp.fingerprint,
                    preview_fp.fingerprint,
                    duration_delta=duration_delta,
                )

                confidence = (
                    classify_acoustic_evidence(
                        evidence
                    )
                )

                tested.append(
                    TitleOnlyProbeCandidate(
                        track_id=(
                            candidate.track_id
                        ),
                        artist=(
                            candidate.artist
                        ),
                        title=(
                            candidate.title
                        ),
                        collection=(
                            candidate.collection
                        ),
                        duration_seconds=(
                            candidate.duration_seconds
                        ),
                        evidence=evidence,
                        confidence=confidence,
                    )
                )

            except (
                OSError,
                URLError,
                FingerprintError,
                ValueError,
            ) as exc:

                errors.append(
                    f"{candidate.track_id}: "
                    f"{type(exc).__name__}: "
                    f"{exc}"
                )

    return TitleOnlyProbeResult(
        query_path=query_path,
        raw_title=raw_title,
        search_term=search_term,
        catalog_candidates=len(
            catalog
        ),
        preview_candidates=len(
            previews
        ),
        tested_candidates=tuple(
            tested
        ),
        errors=tuple(
            errors
        ),
    )
