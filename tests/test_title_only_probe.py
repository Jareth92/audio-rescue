from pathlib import Path

from audio_rescue.catalogs.itunes import (
    ITunesCandidate,
)
from audio_rescue.fingerprint import (
    FingerprintResult,
)
from audio_rescue.models import (
    ConfidenceLevel,
)
from audio_rescue.title_only_probe import (
    probe_title_only,
)


def make_full(
    length=900,
):
    return tuple(
        (
            index
            * 2654435761
        )
        & 0xFFFFFFFF
        for index in range(
            length
        )
    )


def candidate(
    *,
    track_id=1,
    artist="Grandeza Norte",
    title="Usted Me Encanta",
    preview_url="preview",
):
    return ITunesCandidate(
        track_id=track_id,
        artist=artist,
        title=title,
        duration_seconds=203.612,
        preview_url=preview_url,
        collection="Test",
    )


def install_audio_mocks(
    monkeypatch,
    full,
    preview_map,
):
    monkeypatch.setattr(
        "audio_rescue.title_only_probe.urlretrieve",
        lambda url, path: Path(path).write_text(
            url,
            encoding="utf-8",
        ),
    )

    def fake_fingerprint(
        path,
        fpcalc_path,
        *,
        raw,
        timeout_seconds,
    ):
        path = Path(path)

        if path.name.startswith(
            "preview_"
        ):
            index = int(
                path.stem.split("_")[1]
            )

            values = preview_map[
                index
            ]

            duration = 30.0

        else:
            values = full
            duration = 203.62

        return FingerprintResult(
            path=path,
            duration_seconds=duration,
            fingerprint=values,
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.title_only_probe.calculate_fingerprint",
        fake_fingerprint,
    )


def test_search_term_removes_uploader_noise(
    tmp_path,
    monkeypatch,
):
    captured = {}

    def fake_search(
        term,
        *,
        country,
        limit,
        timeout_seconds,
    ):
        captured["term"] = term
        return ()

    monkeypatch.setattr(
        "audio_rescue.title_only_probe.search_tracks",
        fake_search,
    )

    result = probe_title_only(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        raw_title=(
            "Usted Me Encanta Video Oficial"
        ),
    )

    assert (
        captured["term"]
        == "usted me encanta"
    )

    assert result.decision == "NO_CATALOG"


def test_one_strong_identity_is_clear_candidate(
    tmp_path,
    monkeypatch,
):
    full = make_full()
    fragment = full[400:621]

    monkeypatch.setattr(
        "audio_rescue.title_only_probe.search_tracks",
        lambda *args, **kwargs: (
            candidate(),
        ),
    )

    install_audio_mocks(
        monkeypatch,
        full,
        {
            1: fragment,
        },
    )

    result = probe_title_only(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        raw_title="Usted Me Encanta",
    )

    assert result.best is not None

    assert (
        result.best.confidence
        == ConfidenceLevel.STRONG
    )

    assert result.strong_identity_count == 1

    assert (
        result.decision
        == "CLEAR_STRONG_IDENTITY_CANDIDATE"
    )


def test_multiple_releases_same_identity_count_once(
    tmp_path,
    monkeypatch,
):
    full = make_full()

    first = full[300:521]
    second = full[500:721]

    monkeypatch.setattr(
        "audio_rescue.title_only_probe.search_tracks",
        lambda *args, **kwargs: (
            candidate(
                track_id=1,
                preview_url="first",
            ),
            candidate(
                track_id=2,
                preview_url="second",
            ),
        ),
    )

    install_audio_mocks(
        monkeypatch,
        full,
        {
            1: first,
            2: second,
        },
    )

    result = probe_title_only(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        raw_title="Usted Me Encanta",
    )

    assert len(
        result.tested_candidates
    ) == 2

    assert result.strong_identity_count == 1

    assert (
        result.decision
        == "CLEAR_STRONG_IDENTITY_CANDIDATE"
    )


def test_two_different_strong_identities_are_ambiguous(
    tmp_path,
    monkeypatch,
):
    full = make_full()

    first = full[300:521]
    second = full[500:721]

    monkeypatch.setattr(
        "audio_rescue.title_only_probe.search_tracks",
        lambda *args, **kwargs: (
            candidate(
                track_id=1,
                artist="Artist One",
                title="Same Song",
                preview_url="first",
            ),
            candidate(
                track_id=2,
                artist="Artist Two",
                title="Same Song",
                preview_url="second",
            ),
        ),
    )

    install_audio_mocks(
        monkeypatch,
        full,
        {
            1: first,
            2: second,
        },
    )

    result = probe_title_only(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        raw_title="Same Song",
    )

    assert result.strong_identity_count == 2

    assert (
        result.decision
        == "AMBIGUOUS_STRONG_IDENTITIES"
    )


def test_partial_only_is_not_promoted_to_strong(
    tmp_path,
    monkeypatch,
):
    full = make_full()

    partial = tuple(
        value ^ 0b111
        for value in full[400:621]
    )

    monkeypatch.setattr(
        "audio_rescue.title_only_probe.search_tracks",
        lambda *args, **kwargs: (
            candidate(),
        ),
    )

    install_audio_mocks(
        monkeypatch,
        full,
        {
            1: partial,
        },
    )

    result = probe_title_only(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        raw_title="Usted Me Encanta",
    )

    assert result.best is not None

    assert (
        result.best.confidence
        == ConfidenceLevel.PARTIAL
    )

    assert result.strong_identity_count == 0
    assert result.decision == "PARTIAL_ONLY"


def test_no_catalog_is_reported(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        "audio_rescue.title_only_probe.search_tracks",
        lambda *args, **kwargs: (),
    )

    result = probe_title_only(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        raw_title="Unknown Song",
    )

    assert result.catalog_candidates == 0
    assert result.decision == "NO_CATALOG"


def test_no_preview_skips_fingerprinting(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        "audio_rescue.title_only_probe.search_tracks",
        lambda *args, **kwargs: (
            candidate(
                preview_url=""
            ),
        ),
    )

    def forbidden(*args, **kwargs):
        raise AssertionError(
            "Fingerprinting must not run."
        )

    monkeypatch.setattr(
        "audio_rescue.title_only_probe.calculate_fingerprint",
        forbidden,
    )

    result = probe_title_only(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        raw_title="Usted Me Encanta",
    )

    assert result.preview_candidates == 0
    assert result.decision == "NO_PREVIEWS"


def test_temporary_preview_is_removed(
    tmp_path,
    monkeypatch,
):
    full = make_full()
    fragment = full[400:621]

    preview_paths = []

    monkeypatch.setattr(
        "audio_rescue.title_only_probe.search_tracks",
        lambda *args, **kwargs: (
            candidate(),
        ),
    )

    def fake_download(
        url,
        path,
    ):
        path = Path(path)

        preview_paths.append(
            path
        )

        path.write_bytes(
            b"temporary"
        )

    def fake_fingerprint(
        path,
        fpcalc_path,
        *,
        raw,
        timeout_seconds,
    ):
        path = Path(path)

        return FingerprintResult(
            path=path,
            duration_seconds=30.0,
            fingerprint=(
                fragment
                if path.name.startswith(
                    "preview_"
                )
                else full
            ),
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.title_only_probe.urlretrieve",
        fake_download,
    )

    monkeypatch.setattr(
        "audio_rescue.title_only_probe.calculate_fingerprint",
        fake_fingerprint,
    )

    probe_title_only(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        raw_title="Usted Me Encanta",
    )

    assert preview_paths

    assert all(
        not path.exists()
        for path in preview_paths
    )
