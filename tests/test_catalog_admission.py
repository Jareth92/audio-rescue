from audio_rescue.catalog_admission import (
    admit_catalog_candidate,
    clean_catalog_hypothesis,
)


def test_video_oficial_is_uploader_noise():
    assert (
        clean_catalog_hypothesis(
            "Soy Socializador (Video Oficial)"
        )
        == "soy socializador"
    )


def test_year_with_letra_lyrics_is_removed():
    assert (
        clean_catalog_hypothesis(
            "Grupo Frontera 2022 Letra/Lyrics"
        )
        == "grupo frontera"
    )


def test_en_vivo_is_preserved():
    assert (
        clean_catalog_hypothesis(
            "Te Amo (En Vivo)"
        )
        == "te amo en vivo"
    )


def test_remaster_information_is_preserved():
    assert (
        clean_catalog_hypothesis(
            "La Ladrona Remasterizado 2009"
        )
        == "la ladrona remasterizado 2009"
    )


def test_strict_match_is_admitted():
    result = admit_catalog_candidate(
        expected_artist="Grupo Frontera",
        expected_title="La Ladrona",
        observed_artist="Grupo Frontera",
        observed_title="La Ladrona",
    )

    assert result.admitted is True
    assert result.strict_complete is True


def test_grupo_esencial_music_can_be_probed():
    result = admit_catalog_candidate(
        expected_artist="Grupo Esencial",
        expected_title="Te Amo (En Vivo)",
        observed_artist="Grupo Esencial Music",
        observed_title="Te Amo (En vivo)",
    )

    assert result.admitted is True
    assert result.strict_complete is False


def test_expanded_gerardo_diaz_credit_can_be_probed():
    result = admit_catalog_candidate(
        expected_artist="Gerardo Diaz",
        expected_title="Soy Socializador",
        expected_collaborators=(
            "El Yaki",
        ),
        observed_artist=(
            "Gerardo Diaz y su Gerarquia & "
            "Luis Alfonso Partida El Yaki"
        ),
        observed_title="Soy Socializador",
    )

    assert result.admitted is True
    assert result.strict_complete is False


def test_live_title_variant_can_be_probed():
    result = admit_catalog_candidate(
        expected_artist="Grupo Frontera",
        expected_title="La Ladrona",
        observed_artist="Grupo Frontera",
        observed_title="La Ladrona (En Vivo)",
    )

    assert result.admitted is True
    assert result.strict_complete is False


def test_single_word_control_is_not_phrase_matched():
    result = admit_catalog_candidate(
        expected_artist="Control",
        expected_title="La Pollera Colora",
        observed_artist="Grupo Control",
        observed_title="La Pollera Colora",
    )

    assert result.admitted is False


def test_ramon_ayala_jr_is_not_ramon_ayala():
    result = admit_catalog_candidate(
        expected_artist="Ramon Ayala",
        expected_title="Cuanto Me Cuesta",
        observed_artist="Ramon Ayala Jr",
        observed_title="Cuanto Me Cuesta",
    )

    assert result.admitted is False


def test_missing_collaborator_blocks_admission():
    result = admit_catalog_candidate(
        expected_artist="Gerardo Diaz",
        expected_title="Soy Socializador",
        expected_collaborators=(
            "El Yaki",
        ),
        observed_artist=(
            "Gerardo Diaz y su Gerarquia"
        ),
        observed_title="Soy Socializador",
    )

    assert result.admitted is False


def test_wrong_title_blocks_admission():
    result = admit_catalog_candidate(
        expected_artist="Grupo Frontera",
        expected_title="La Ladrona",
        observed_artist="Grupo Frontera",
        observed_title="No Se Va",
    )

    assert result.admitted is False
