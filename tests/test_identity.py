import pytest

from audio_rescue.identity import (
    build_alias_index,
    collaborator_present,
    contains_artist_candidate,
    credited_artists,
    same_artist,
)


def test_normalized_exact_identity_matches():
    assert same_artist(
        "Enigma Norte\u00f1o",
        "ENIGMA NORTENO",
    )


def test_grupo_control_is_not_control():
    assert not same_artist(
        "Grupo Control",
        "Control",
    )


def test_ramon_ayala_jr_is_not_ramon_ayala():
    assert not same_artist(
        "Ramon Ayala Jr",
        "Ramon Ayala",
    )


def test_explicit_alias_can_establish_identity():
    aliases = {
        "Banda Sinaloense MS de Sergio Lizarraga": (
            "Banda MS",
        ),
    }

    assert same_artist(
        "Banda MS",
        "Banda Sinaloense MS de Sergio Lizarraga",
        aliases,
    )


def test_alias_collision_is_rejected():
    aliases = {
        "Artist One": (
            "Shared Alias",
        ),
        "Artist Two": (
            "Shared Alias",
        ),
    }

    with pytest.raises(
        ValueError
    ):
        build_alias_index(
            aliases
        )


def test_substring_can_generate_candidate_without_identity():
    assert contains_artist_candidate(
        "Grupo Control - La Pollera Colora",
        "Control",
    )

    assert not same_artist(
        "Grupo Control",
        "Control",
    )


def test_collaborator_can_be_in_artist_name():
    assert collaborator_present(
        "Grupo Firme & La Ventaja",
        "A Mi Modo",
        "La Ventaja",
    )


def test_collaborator_can_be_inside_track_name_feat():
    assert collaborator_present(
        "Grupo Firme",
        (
            "Mi Pretexto de Borracho "
            "(feat. Enigma Norte\u00f1o)"
        ),
        "Enigma Norteno",
    )


def test_substring_does_not_create_fake_collaborator():
    assert not collaborator_present(
        "Ramon Ayala Jr",
        "Cuanto Me Cuesta",
        "Ramon Ayala",
    )


def test_credit_parser_keeps_group_name_with_y():
    credits = credited_artists(
        (
            "Gerardo Diaz y su Gerarquia "
            "& Los Player's de Tuzantla"
        ),
        "Monedas y Billetes",
    )

    assert credits == (
        "Gerardo Diaz y su Gerarquia",
        "Los Player's de Tuzantla",
    )
