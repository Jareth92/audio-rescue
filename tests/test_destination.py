from audio_rescue.destination import (
    VARIOS,
    choose_destination,
)


CANONICAL = (
    "Grupo Firme",
    "Grupo Recluta",
    "Los Bukis",
)


def test_single_canonical_artist_goes_to_artist_folder():
    assert choose_destination(
        credits=(
            "Grupo Firme",
        ),
        canonical_artists=CANONICAL,
    ) == "Grupo Firme"


def test_unknown_single_artist_goes_to_varios():
    assert choose_destination(
        credits=(
            "Carin Leon",
        ),
        canonical_artists=CANONICAL,
    ) == VARIOS


def test_grupo_firme_and_la_ventaja_goes_to_grupo_firme():
    assert choose_destination(
        credits=(
            "Grupo Firme",
            "La Ventaja",
        ),
        canonical_artists=CANONICAL,
    ) == "Grupo Firme"


def test_carin_leon_and_grupo_firme_goes_to_varios():
    assert choose_destination(
        credits=(
            "Carin Leon",
            "Grupo Firme",
        ),
        canonical_artists=CANONICAL,
    ) == VARIOS


def test_two_canonical_cocredits_go_to_varios():
    assert choose_destination(
        credits=(
            "Grupo Firme",
            "Grupo Recluta",
        ),
        canonical_artists=CANONICAL,
    ) == VARIOS


def test_explicit_principal_artist_wins():
    assert choose_destination(
        credits=(
            "Grupo Firme",
            "Uziel Payan",
        ),
        canonical_artists=CANONICAL,
        principal_artist="Grupo Firme",
    ) == "Grupo Firme"


def test_feat_principal_does_not_depend_on_collaborator_folder():
    assert choose_destination(
        credits=(
            "Grupo Firme",
            "Enigma Norteno",
        ),
        canonical_artists=CANONICAL,
        principal_artist="Grupo Firme",
    ) == "Grupo Firme"


def test_unknown_explicit_principal_does_not_fall_through():
    assert choose_destination(
        credits=(
            "Unknown Artist",
            "Grupo Firme",
        ),
        canonical_artists=CANONICAL,
        principal_artist="Unknown Artist",
    ) == VARIOS


def test_empty_credits_go_to_varios():
    assert choose_destination(
        credits=(),
        canonical_artists=CANONICAL,
    ) == VARIOS
