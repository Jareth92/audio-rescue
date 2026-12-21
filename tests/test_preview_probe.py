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
from audio_rescue.preview_probe import (
    probe_itunes_previews,
)


ALIASES = {
    "Banda Sinaloense MS de Sergio Lizarraga": (
        "Banda MS",
        "Banda MS de Sergio Lizarraga",
    ),
}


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


def nodal_candidate(
    *,
    track_id=1,
    preview_url="https://example.test/a.m4a",
):
    return ITunesCandidate(
        track_id=track_id,
        artist=(
            "Christian Nodal & "
            "Banda MS de Sergio Lizarraga"
        ),
        title="La Sinverguenza",
        duration_seconds=198.529,
        preview_url=preview_url,
        collection="Test",
    )


def test_ascii_normalized_query_and_strong_preview(
    tmp_path,
    monkeypatch,
):
    full = make_full()
    fragment = full[400:621]

    captured = {}

    def fake_search(
        term,
        *,
        country,
        limit,
        timeout_seconds,
    ):
        captured["term"] = term

        return (
            nodal_candidate(),
        )

    def fake_download(
        url,
        path,
    ):
        Path(path).write_bytes(
            b"preview"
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
            values = fragment
            duration = 30.0
        else:
            values = full
            duration = 208.95

        return FingerprintResult(
            path=path,
            duration_seconds=duration,
            fingerprint=values,
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        fake_search,
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.urlretrieve",
        fake_download,
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.calculate_fingerprint",
        fake_fingerprint,
    )

    result = probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Christian Nodal",
        expected_title="La Sinverg\u00fcenza",
        expected_collaborators=(
            "Banda MS",
        ),
        aliases=ALIASES,
    )

    assert (
        captured["term"]
        == "christian nodal la sinverguenza"
    )

    assert result.best is not None

    assert (
        result.best.confidence
        == ConfidenceLevel.STRONG
    )

    assert result.best.evidence.score4 == 1.0


def test_best_candidate_prefers_strong_over_partial(
    tmp_path,
    monkeypatch,
):
    full = make_full()

    partial = tuple(
        value ^ 0b111
        for value in full[300:521]
    )

    strong = full[500:721]

    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        lambda *args, **kwargs: (
            nodal_candidate(
                track_id=1,
                preview_url="first",
            ),
            nodal_candidate(
                track_id=2,
                preview_url="second",
            ),
        ),
    )

    def fake_download(
        url,
        path,
    ):
        Path(path).write_text(
            url
        )

    def fake_fingerprint(
        path,
        fpcalc_path,
        *,
        raw,
        timeout_seconds,
    ):
        path = Path(path)

        if path.name == "preview_1.m4a":
            values = partial
            duration = 30.0

        elif path.name == "preview_2.m4a":
            values = strong
            duration = 30.0

        else:
            values = full
            duration = 200.0

        return FingerprintResult(
            path=path,
            duration_seconds=duration,
            fingerprint=values,
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.urlretrieve",
        fake_download,
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.calculate_fingerprint",
        fake_fingerprint,
    )

    result = probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Christian Nodal",
        expected_title="La Sinverguenza",
        expected_collaborators=(
            "Banda MS",
        ),
        aliases=ALIASES,
    )

    assert len(
        result.tested_candidates
    ) == 2

    assert result.best is not None
    assert result.best.track_id == 2

    assert (
        result.best.confidence
        == ConfidenceLevel.STRONG
    )


def test_no_text_valid_candidate_skips_fingerprinting(
    tmp_path,
    monkeypatch,
):
    wrong = ITunesCandidate(
        track_id=99,
        artist="Wrong Artist",
        title="Wrong Song",
        preview_url="preview",
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        lambda *args, **kwargs: (
            wrong,
        ),
    )

    def forbidden(*args, **kwargs):
        raise AssertionError(
            "Fingerprinting should not run."
        )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.calculate_fingerprint",
        forbidden,
    )

    result = probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Christian Nodal",
        expected_title="La Sinverguenza",
    )

    assert result.catalog_candidates == 1
    assert result.text_valid_with_preview == 0
    assert result.tested_candidates == ()
    assert result.best is None


def test_candidate_without_preview_is_not_tested(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        lambda *args, **kwargs: (
            nodal_candidate(
                preview_url=""
            ),
        ),
    )

    result = probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Christian Nodal",
        expected_title="La Sinverguenza",
        expected_collaborators=(
            "Banda MS",
        ),
        aliases=ALIASES,
    )

    assert result.text_valid_with_preview == 0
    assert result.best is None


def test_download_failure_is_recorded(
    tmp_path,
    monkeypatch,
):
    full = make_full()

    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        lambda *args, **kwargs: (
            nodal_candidate(),
        ),
    )

    def fail_download(
        url,
        path,
    ):
        raise OSError(
            "download failed"
        )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.urlretrieve",
        fail_download,
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.calculate_fingerprint",
        lambda *args, **kwargs: FingerprintResult(
            path=Path("query.mp3"),
            duration_seconds=200.0,
            fingerprint=full,
            raw=True,
        ),
    )

    result = probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Christian Nodal",
        expected_title="La Sinverguenza",
        expected_collaborators=(
            "Banda MS",
        ),
        aliases=ALIASES,
    )

    assert result.tested_candidates == ()
    assert len(result.errors) == 1
    assert "download failed" in result.errors[0]


def test_temporary_preview_is_removed_after_probe(
    tmp_path,
    monkeypatch,
):
    full = make_full()
    fragment = full[400:621]

    preview_paths = []

    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        lambda *args, **kwargs: (
            nodal_candidate(),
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
            duration_seconds=100.0,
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
        "audio_rescue.preview_probe.urlretrieve",
        fake_download,
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.calculate_fingerprint",
        fake_fingerprint,
    )

    probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Christian Nodal",
        expected_title="La Sinverguenza",
        expected_collaborators=(
            "Banda MS",
        ),
        aliases=ALIASES,
    )

    assert preview_paths

    assert all(
        not path.exists()
        for path in preview_paths
    )


def test_query_file_is_not_modified(
    tmp_path,
    monkeypatch,
):
    query = tmp_path / "query.mp3"

    query.write_bytes(
        b"original-query-bytes"
    )

    before = query.read_bytes()

    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        lambda *args, **kwargs: (),
    )

    probe_itunes_previews(
        query,
        tmp_path / "fpcalc.exe",
        expected_artist="Test Artist",
        expected_title="Test Title",
    )

    assert query.read_bytes() == before


def test_relaxed_grupo_esencial_candidate_reaches_acoustic_probe(
    tmp_path,
    monkeypatch,
):
    full = make_full()
    fragment = full[400:621]

    candidate = ITunesCandidate(
        track_id=201,
        artist="Grupo Esencial Music",
        title="Te Amo (En vivo)",
        duration_seconds=192.238,
        preview_url="preview",
        collection="Te Amo (En vivo) - Single",
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        lambda *args, **kwargs: (
            candidate,
        ),
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.urlretrieve",
        lambda url, path: Path(path).write_bytes(
            b"preview"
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

        return FingerprintResult(
            path=path,
            duration_seconds=(
                30.0
                if path.name.startswith("preview_")
                else 187.53
            ),
            fingerprint=(
                fragment
                if path.name.startswith("preview_")
                else full
            ),
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.calculate_fingerprint",
        fake_fingerprint,
    )

    result = probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Grupo Esencial",
        expected_title="Te Amo (En Vivo)",
    )

    assert result.best is not None
    assert result.best.track_id == 201
    assert result.best.strict_catalog_match is False
    assert (
        result.best.admission_reason
        == "relaxed_candidate_admission"
    )
    assert (
        result.best.confidence
        == ConfidenceLevel.STRONG
    )


def test_expanded_gerardo_credit_reaches_acoustic_probe(
    tmp_path,
    monkeypatch,
):
    full = make_full()
    fragment = full[500:721]

    candidate = ITunesCandidate(
        track_id=202,
        artist=(
            "Gerardo Diaz y su Gerarquia & "
            "Luis Alfonso Partida El Yaki"
        ),
        title="Soy Socializador",
        duration_seconds=255.697,
        preview_url="preview",
        collection="Soy Socializador - Single",
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        lambda *args, **kwargs: (
            candidate,
        ),
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.urlretrieve",
        lambda url, path: Path(path).write_bytes(
            b"preview"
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

        return FingerprintResult(
            path=path,
            duration_seconds=(
                30.0
                if path.name.startswith("preview_")
                else 281.91
            ),
            fingerprint=(
                fragment
                if path.name.startswith("preview_")
                else full
            ),
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.calculate_fingerprint",
        fake_fingerprint,
    )

    result = probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Gerardo Diaz",
        expected_title="Soy Socializador",
        expected_collaborators=(
            "El Yaki",
        ),
    )

    assert result.best is not None
    assert result.best.track_id == 202
    assert result.best.strict_catalog_match is False
    assert (
        result.best.confidence
        == ConfidenceLevel.STRONG
    )


def test_live_title_variant_reaches_acoustic_probe(
    tmp_path,
    monkeypatch,
):
    full = make_full()
    fragment = full[600:821]

    candidate = ITunesCandidate(
        track_id=203,
        artist="Grupo Frontera",
        title="La Ladrona (En Vivo)",
        duration_seconds=186.189,
        preview_url="preview",
        collection="En Vivo Vol 1",
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        lambda *args, **kwargs: (
            candidate,
        ),
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.urlretrieve",
        lambda url, path: Path(path).write_bytes(
            b"preview"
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

        return FingerprintResult(
            path=path,
            duration_seconds=(
                30.0
                if path.name.startswith("preview_")
                else 133.12
            ),
            fingerprint=(
                fragment
                if path.name.startswith("preview_")
                else full
            ),
            raw=True,
        )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.calculate_fingerprint",
        fake_fingerprint,
    )

    result = probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Grupo Frontera",
        expected_title="La Ladrona",
    )

    assert result.best is not None
    assert result.best.track_id == 203
    assert result.best.strict_catalog_match is False
    assert (
        result.best.confidence
        == ConfidenceLevel.STRONG
    )


def test_rejected_relaxed_candidate_never_reaches_fingerprint(
    tmp_path,
    monkeypatch,
):
    candidate = ITunesCandidate(
        track_id=204,
        artist="Grupo Control",
        title="La Pollera Colora",
        duration_seconds=180.0,
        preview_url="preview",
        collection="Test",
    )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.search_tracks",
        lambda *args, **kwargs: (
            candidate,
        ),
    )

    def forbidden(*args, **kwargs):
        raise AssertionError(
            "Rejected candidate must not be fingerprinted."
        )

    monkeypatch.setattr(
        "audio_rescue.preview_probe.calculate_fingerprint",
        forbidden,
    )

    result = probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Control",
        expected_title="La Pollera Colora",
    )

    assert result.text_valid_with_preview == 0
    assert result.tested_candidates == ()
    assert result.best is None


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
        "audio_rescue.preview_probe.search_tracks",
        fake_search,
    )

    probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist=(
            "Grupo Frontera 2022 Letra/Lyrics"
        ),
        expected_title="La Ladrona",
    )

    assert (
        captured["term"]
        == "grupo frontera la ladrona"
    )


def test_search_term_preserves_live_version(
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
        "audio_rescue.preview_probe.search_tracks",
        fake_search,
    )

    probe_itunes_previews(
        tmp_path / "query.mp3",
        tmp_path / "fpcalc.exe",
        expected_artist="Grupo Esencial",
        expected_title="Te Amo (En Vivo)",
    )

    assert (
        captured["term"]
        == "grupo esencial te amo en vivo"
    )
