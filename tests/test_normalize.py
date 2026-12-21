from audio_rescue.normalize import (
    normalize_text,
    same_normalized_text,
)


def test_accents_are_normalized():
    assert normalize_text(
        "Lim\u00f3n"
    ) == "limon"

    assert normalize_text(
        "Norte\u00f1o"
    ) == "norteno"

    assert normalize_text(
        "El G\u00fcero"
    ) == "el guero"


def test_case_does_not_matter():
    assert same_normalized_text(
        "GERARDO DIAZ Y SU GERARQUIA",
        "Gerardo Diaz y su Gerarquia",
    )


def test_unicode_dashes_do_not_break_normalization():
    text = (
        "Grupo Firme "
        "\u2013 "
        "La Ventaja "
        "\u2014 "
        "A Mi Modo"
    )

    assert normalize_text(text) == (
        "grupo firme la ventaja a mi modo"
    )


def test_invisible_characters_are_removed():
    text = "\ufeffGrupo\u200b Firme"

    assert normalize_text(text) == "grupo firme"


def test_grupo_control_is_not_control():
    assert normalize_text(
        "Grupo Control"
    ) != normalize_text(
        "Control"
    )


def test_ramon_ayala_jr_is_not_ramon_ayala():
    assert normalize_text(
        "Ramon Ayala Jr"
    ) != normalize_text(
        "Ramon Ayala"
    )
