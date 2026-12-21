from audio_rescue.strong_consensus import (
    StrongIdentityCandidate,
    base_identity_title,
    resolve_strong_consensus,
)


def candidate(
    artist,
    title,
):
    return StrongIdentityCandidate(
        artist=artist,
        title=title,
    )


def test_plain_title_is_unchanged():
    assert (
        base_identity_title(
            "Quiero Volver"
        )
        == "Quiero Volver"
    )


def test_live_suffix_is_removed_only_for_base_identity():
    assert (
        base_identity_title(
            "Quiero Volver (Live)"
        )
        == "Quiero Volver"
    )


def test_en_vivo_suffix_is_removed():
    assert (
        base_identity_title(
            "La Ladrona (En Vivo)"
        )
        == "La Ladrona"
    )


def test_same_artist_same_base_title_resolves_identity():
    result = resolve_strong_consensus(
        (
            candidate(
                "Banda Maguey",
                "Quiero Volver",
            ),
            candidate(
                "Banda Maguey",
                "Quiero Volver (Live)",
            ),
        )
    )

    assert (
        result.identity_resolved
        is True
    )

    assert (
        result.recording_resolved
        is False
    )

    assert (
        result.artist
        == "Banda Maguey"
    )

    assert (
        result.base_title
        == "Quiero Volver"
    )

    assert (
        result.reason
        == "STRONG_BASE_IDENTITY_WITH_VERSION_AMBIGUITY"
    )


def test_giles_credit_conflict_stays_unresolved():
    result = resolve_strong_consensus(
        (
            candidate(
                "Giles",
                "Gitana Quiereme",
            ),
            candidate(
                "Vero & Kike Giles",
                "Gitana Quiereme",
            ),
        )
    )

    assert (
        result.identity_resolved
        is False
    )

    assert (
        result.recording_resolved
        is False
    )

    assert (
        result.reason
        == "STRONG_IDENTITY_CONFLICT"
    )


def test_same_exact_identity_resolves_recording_level():
    result = resolve_strong_consensus(
        (
            candidate(
                "Banda Maguey",
                "Quiero Volver",
            ),
            candidate(
                "Banda Maguey",
                "Quiero Volver",
            ),
        )
    )

    assert result.identity_resolved is True
    assert result.recording_resolved is True

    assert (
        result.reason
        == "STRONG_IDENTITY_AND_RECORDING_CONSENSUS"
    )


def test_different_base_titles_do_not_collapse():
    result = resolve_strong_consensus(
        (
            candidate(
                "Example Artist",
                "Cancion Uno",
            ),
            candidate(
                "Example Artist",
                "Cancion Dos (Live)",
            ),
        )
    )

    assert (
        result.identity_resolved
        is False
    )


def test_no_candidates_is_unresolved():
    result = resolve_strong_consensus(
        ()
    )

    assert (
        result.identity_resolved
        is False
    )

    assert (
        result.recording_resolved
        is False
    )

    assert (
        result.reason
        == "NO_STRONG_CANDIDATES"
    )
