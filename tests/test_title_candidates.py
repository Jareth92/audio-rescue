from audio_rescue.title_candidates import (
    generate_title_candidates,
)


def forward(text):
    candidates = generate_title_candidates(
        text
    )

    return next(
        candidate
        for candidate in candidates
        if candidate.direction
        == "LEFT_TO_RIGHT"
    )


def test_christian_nodal_candidate_extracts_feature():
    candidate = forward(
        "Christian Nodal - "
        "La Sinverguenza ft. Banda MS "
        "(Letra/Lyrics)"
    )

    assert candidate.artist == "Christian Nodal"
    assert candidate.title == "La Sinverguenza"

    assert candidate.collaborators == (
        "Banda MS",
    )


def test_feature_can_be_on_artist_side():
    candidate = forward(
        "Gerardo Diaz ft. El Yaki "
        "- Soy Socializador "
        "(Video Oficial)"
    )

    assert candidate.artist == "Gerardo Diaz"

    assert candidate.collaborators == (
        "El Yaki",
    )

    assert candidate.title == "Soy Socializador"


def test_ampersand_creates_collaborator():
    candidate = forward(
        "Grupo Firme & Uziel Payan "
        "- Yo Diria"
    )

    assert candidate.artist == "Grupo Firme"

    assert candidate.collaborators == (
        "Uziel Payan",
    )


def test_compact_hyphen_can_generate_candidate():
    candidate = forward(
        "MIGUEL MATEOS-CUANDO SEAS GRANDE"
    )

    assert candidate.artist == "MIGUEL MATEOS"
    assert candidate.title == "CUANDO SEAS GRANDE"


def test_unicode_dash_can_generate_candidate():
    candidate = forward(
        "Los Bukis \u2013 Falso Amor"
    )

    assert candidate.artist == "Los Bukis"
    assert candidate.title == "Falso Amor"


def test_noise_only_right_side_is_rejected():
    candidates = generate_title_candidates(
        "Los Bukis Falso Amor - VIDEO ORIGINAL"
    )

    assert candidates == ()


def test_plain_title_has_no_candidate():
    candidates = generate_title_candidates(
        "Usted Me Encanta"
    )

    assert candidates == ()


def test_reverse_direction_is_also_generated():
    candidates = generate_title_candidates(
        "ABRAZADO DE UN POSTE "
        "- Banda El Cedro de Julio Barrera"
    )

    reverse = next(
        candidate
        for candidate in candidates
        if candidate.direction
        == "RIGHT_TO_LEFT"
    )

    assert (
        reverse.artist
        == "Banda El Cedro de Julio Barrera"
    )

    assert (
        reverse.title
        == "ABRAZADO DE UN POSTE"
    )


def test_candidates_are_never_authorized():
    candidates = generate_title_candidates(
        "Grupo Firme - El Guero"
    )

    assert candidates

    assert all(
        candidate.authorized is False
        for candidate in candidates
    )


def test_empty_input_has_no_candidates():
    assert generate_title_candidates(
        ""
    ) == ()

    assert generate_title_candidates(
        None
    ) == ()
