from pathlib import Path

from mutagen.id3 import (
    ID3,
    TIT2,
    TPE1,
)

from audio_rescue.local_catalog import (
    build_local_catalog,
    find_exact_local_candidates,
)


def save_tags(
    path: Path,
    *,
    artist: str | None = None,
    title: str | None = None,
):
    tags = ID3()

    if artist is not None:
        tags.add(
            TPE1(
                encoding=3,
                text=[artist],
            )
        )

    if title is not None:
        tags.add(
            TIT2(
                encoding=3,
                text=[title],
            )
        )

    tags.save(
        path
    )


def test_complete_id3_in_varios_is_indexed(
    tmp_path: Path,
):
    varios = tmp_path / "_VARIOS"
    varios.mkdir()

    track = varios / "random.mp3"

    save_tags(
        track,
        artist="Grupo Frontera",
        title="La Ladrona",
    )

    catalog = build_local_catalog(
        tmp_path
    )

    hits = find_exact_local_candidates(
        catalog,
        artist="Grupo Frontera",
        title="La Ladrona",
    )

    assert len(hits) == 1
    assert hits[0].path == track
    assert hits[0].source == "ID3"


def test_artist_folder_plus_title_is_indexed(
    tmp_path: Path,
):
    folder = tmp_path / "Luis Miguel"
    folder.mkdir()

    track = folder / "random.mp3"

    save_tags(
        track,
        title="La Fiesta Del Mariachi",
    )

    catalog = build_local_catalog(
        tmp_path
    )

    hits = find_exact_local_candidates(
        catalog,
        artist="Luis Miguel",
        title="La Fiesta Del Mariachi",
    )

    assert len(hits) == 1
    assert hits[0].path == track


def test_filename_candidate_in_varios_is_available(
    tmp_path: Path,
):
    varios = tmp_path / "_VARIOS"
    varios.mkdir()

    track = (
        varios
        / "Grupo Frontera - La Ladrona.mp3"
    )

    track.write_bytes(
        b"fake-audio"
    )

    catalog = build_local_catalog(
        tmp_path
    )

    hits = find_exact_local_candidates(
        catalog,
        artist="Grupo Frontera",
        title="La Ladrona",
    )

    assert len(hits) == 1
    assert hits[0].path == track


def test_revisar_is_excluded(
    tmp_path: Path,
):
    revisar = tmp_path / "_REVISAR"
    revisar.mkdir()

    track = revisar / "song.mp3"

    save_tags(
        track,
        artist="Grupo Firme",
        title="Test Song",
    )

    catalog = build_local_catalog(
        tmp_path
    )

    hits = find_exact_local_candidates(
        catalog,
        artist="Grupo Firme",
        title="Test Song",
    )

    assert hits == ()


def test_artist_accents_are_normalized(
    tmp_path: Path,
):
    varios = tmp_path / "_VARIOS"
    varios.mkdir()

    track = varios / "song.mp3"

    save_tags(
        track,
        artist="Claudio Morán",
        title="Cancion Test",
    )

    catalog = build_local_catalog(
        tmp_path
    )

    hits = find_exact_local_candidates(
        catalog,
        artist="CLAUDIO MORAN",
        title="Cancion Test",
    )

    assert len(hits) == 1


def test_substring_artist_identity_is_forbidden(
    tmp_path: Path,
):
    varios = tmp_path / "_VARIOS"
    varios.mkdir()

    track = varios / "song.mp3"

    save_tags(
        track,
        artist="Grupo Control",
        title="La Pollera Colora",
    )

    catalog = build_local_catalog(
        tmp_path
    )

    hits = find_exact_local_candidates(
        catalog,
        artist="Control",
        title="La Pollera Colora",
    )

    assert hits == ()
