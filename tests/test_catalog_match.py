from audio_rescue.catalog_match import (
    match_catalog_credits,
)


ALIASES = {
    "Banda Sinaloense MS de Sergio Lizarraga": (
        "Banda MS",
        "Banda MS de Sergio Lizarraga",
    ),
}


def test_nodal_banda_ms_catalog_match():
    result = match_catalog_credits(
        expected_artist="Christian Nodal",
        expected_title="La Sinverguenza",
        expected_collaborators=(
            "Banda MS",
        ),
        observed_artist=(
            "Christian Nodal & "
            "Banda MS de Sergio Lizarraga"
        ),
        observed_title="La Sinverguenza",
        aliases=ALIASES,
    )

    assert result.title_matches is True
    assert result.principal_present is True
    assert result.collaborators_present is True
    assert result.complete is True


def test_principal_substring_is_not_enough():
    result = match_catalog_credits(
        expected_artist="Control",
        expected_title="La Pollera Colora",
        observed_artist="Grupo Control",
        observed_title="La Pollera Colora",
    )

    assert result.title_matches is True
    assert result.principal_present is False
    assert result.complete is False


def test_missing_collaborator_blocks_complete_match():
    result = match_catalog_credits(
        expected_artist="Christian Nodal",
        expected_title="La Sinverguenza",
        expected_collaborators=(
            "Banda MS",
        ),
        observed_artist="Christian Nodal",
        observed_title="La Sinverguenza",
        aliases=ALIASES,
    )

    assert result.principal_present is True
    assert result.collaborators_present is False
    assert result.complete is False


def test_wrong_title_blocks_complete_match():
    result = match_catalog_credits(
        expected_artist="Christian Nodal",
        expected_title="La Sinverguenza",
        observed_artist=(
            "Christian Nodal & "
            "Banda MS de Sergio Lizarraga"
        ),
        observed_title="Otra Cancion",
        expected_collaborators=(
            "Banda MS",
        ),
        aliases=ALIASES,
    )

    assert result.title_matches is False
    assert result.complete is False
