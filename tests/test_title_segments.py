from audio_rescue.title_segments import (
    split_title_segments,
)


def test_simple_artist_title():
    assert split_title_segments(
        "Grupo Firme - El Guero"
    ) == (
        "Grupo Firme",
        "El Guero",
    )


def test_marca_mp_case():
    assert split_title_segments(
        "Grupo Firme - @Marca MP - "
        "El Guero - (Official Music Video)"
    ) == (
        "Grupo Firme",
        "Marca MP",
        "El Guero",
    )


def test_pancho_villa_case():
    assert split_title_segments(
        "Grupo Firme - Jesus Chairez - "
        "Jose Gomez -Pancho Villa - "
        "(Official Video)"
    ) == (
        "Grupo Firme",
        "Jesus Chairez",
        "Jose Gomez",
        "Pancho Villa",
    )


def test_duele_tu_abandono_case():
    assert split_title_segments(
        "Grupo Firme - Grupo Marca Registrada - "
        "Duele Tu Abandono - Banda La Indicada - "
        "(Official Video)"
    ) == (
        "Grupo Firme",
        "Grupo Marca Registrada",
        "Duele Tu Abandono",
        "Banda La Indicada",
    )


def test_se_despide_juanito_case():
    assert split_title_segments(
        "Grupo Firme - La Ventaja - "
        "Se Despide Juanito - Banda La Indicada"
    ) == (
        "Grupo Firme",
        "La Ventaja",
        "Se Despide Juanito",
        "Banda La Indicada",
    )


def test_compact_hyphen_is_supported():
    assert split_title_segments(
        "MIGUEL MATEOS-CUANDO SEAS GRANDE"
    ) == (
        "MIGUEL MATEOS",
        "CUANDO SEAS GRANDE",
    )


def test_unicode_dash_is_supported():
    assert split_title_segments(
        "Los Bukis \u2013 Falso Amor"
    ) == (
        "Los Bukis",
        "Falso Amor",
    )


def test_plain_title_remains_one_segment():
    assert split_title_segments(
        "Usted Me Encanta"
    ) == (
        "Usted Me Encanta",
    )


def test_empty_input():
    assert split_title_segments(
        ""
    ) == ()

    assert split_title_segments(
        None
    ) == ()
