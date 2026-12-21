"""iTunes preview probing for Audio Rescue.

This module combines textual catalog validation with temporary
preview fingerprint comparison.

It produces evidence only. It never moves or modifies music files.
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
    CatalogAdmission,
    admit_catalog_candidate,
    clean_catalog_hypothesis,
)
from audio_rescue.catalogs.itunes import (
    ITunesCandidate,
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
class PreviewProbeCandidate:
    track_id: int
    artist: str
    title: str
    collection: str

    duration_seconds: float | None

    evidence: AcousticEvidence
    confidence: ConfidenceLevel

    strict_catalog_match: bool = False
    admission_reason: str = ""


@dataclass(frozen=True)
class PreviewProbeResult:
    query_path: Path
    search_term: str

    catalog_candidates: int
    text_valid_with_preview: int

    tested_candidates: tuple[
        PreviewProbeCandidate,
        ...
    ] = ()

    errors: tuple[str, ...] = ()

    @property
    def best(
        self,
    ) -> PreviewProbeCandidate | None:
        """Return the strongest tested preview candidate."""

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


def probe_itunes_previews(
    query_path: Path,
    fpcalc_path: Path,
    *,
    expected_artist: str,
    expected_title: str,
    expected_collaborators: tuple[str, ...] = (),
    aliases=None,
    search_term: str | None = None,
    country: str = "MX",
    limit: int = 20,
    timeout_seconds: float = 20.0,
) -> PreviewProbeResult:
    """Probe text-compatible iTunes previews acoustically."""

    query_path = Path(
        query_path
    )

    fpcalc_path = Path(
        fpcalc_path
    )

    expected_artist = expected_artist.strip()
    expected_title = expected_title.strip()

    if not expected_artist:
        raise ValueError(
            "expected_artist cannot be empty."
        )

    if not expected_title:
        raise ValueError(
            "expected_title cannot be empty."
        )

    if search_term is None:
        # Search uses cleaned candidate text.
        #
        # This removes uploader noise such as
        # 'Video Oficial' or 'Letra/Lyrics' while
        # preserving meaningful version information
        # such as 'En Vivo'.
        search_artist = clean_catalog_hypothesis(
            expected_artist
        )

        search_title = clean_catalog_hypothesis(
            expected_title
        )

        term = normalize_text(
            f"{search_artist} {search_title}"
        )
    else:
        term = search_term.strip()

    if not term:
        raise ValueError(
            "search_term cannot be empty."
        )

    catalog = search_tracks(
        term,
        country=country,
        limit=limit,
        timeout_seconds=timeout_seconds,
    )

    valid: list[
        tuple[
            ITunesCandidate,
            CatalogAdmission,
        ]
    ] = []

    for candidate in catalog:

        admission = admit_catalog_candidate(
            expected_artist=expected_artist,
            expected_title=expected_title,
            expected_collaborators=(
                expected_collaborators
            ),
            observed_artist=candidate.artist,
            observed_title=candidate.title,
            aliases=aliases,
        )

        if (
            admission.admitted
            and candidate.preview_url
        ):
            valid.append(
                (
                    candidate,
                    admission,
                )
            )

    # Do not fingerprint the query if the catalog has
    # nothing worth testing.
    if not valid:
        return PreviewProbeResult(
            query_path=query_path,
            search_term=term,
            catalog_candidates=len(
                catalog
            ),
            text_valid_with_preview=0,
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

        for index, item in enumerate(
            valid,
            start=1,
        ):

            candidate, admission = item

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
                    PreviewProbeCandidate(
                        track_id=(
                            candidate.track_id
                        ),
                        artist=candidate.artist,
                        title=candidate.title,
                        collection=(
                            candidate.collection
                        ),
                        duration_seconds=(
                            candidate.duration_seconds
                        ),
                        evidence=evidence,
                        confidence=confidence,
                        strict_catalog_match=(
                            admission.strict_complete
                        ),
                        admission_reason=(
                            admission.reason
                        ),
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

    return PreviewProbeResult(
        query_path=query_path,
        search_term=term,
        catalog_candidates=len(
            catalog
        ),
        text_valid_with_preview=len(
            valid
        ),
        tested_candidates=tuple(
            tested
        ),
        errors=tuple(
            errors
        ),
    )
