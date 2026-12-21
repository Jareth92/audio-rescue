from pathlib import Path

from audio_rescue.fingerprint import (
    FingerprintResult,
)
from audio_rescue.fingerprint_cache import (
    FingerprintCache,
)


def make_result(
    path,
    values=(1, 2, 3),
):
    return FingerprintResult(
        path=Path(path),
        duration_seconds=123.45,
        fingerprint=tuple(values),
        raw=True,
    )


def test_empty_cache_returns_none(
    tmp_path,
):
    audio = (
        tmp_path
        / "song.mp3"
    )

    audio.write_bytes(
        b"audio"
    )

    cache = FingerprintCache(
        tmp_path
        / "cache.db"
    )

    assert cache.get(
        audio
    ) is None


def test_put_then_get(
    tmp_path,
):
    audio = (
        tmp_path
        / "song.mp3"
    )

    audio.write_bytes(
        b"audio"
    )

    cache = FingerprintCache(
        tmp_path
        / "cache.db"
    )

    cache.put(
        make_result(
            audio
        )
    )

    result = cache.get(
        audio
    )

    assert result is not None

    assert (
        result.fingerprint
        == (1, 2, 3)
    )

    assert (
        result.duration_seconds
        == 123.45
    )


def test_changed_file_invalidates_cache(
    tmp_path,
):
    audio = (
        tmp_path
        / "song.mp3"
    )

    audio.write_bytes(
        b"first"
    )

    cache = FingerprintCache(
        tmp_path
        / "cache.db"
    )

    cache.put(
        make_result(
            audio
        )
    )

    audio.write_bytes(
        b"something different"
    )

    assert cache.get(
        audio
    ) is None


def test_missing_file_returns_none(
    tmp_path,
):
    audio = (
        tmp_path
        / "missing.mp3"
    )

    cache = FingerprintCache(
        tmp_path
        / "cache.db"
    )

    assert cache.get(
        audio
    ) is None


def test_count(
    tmp_path,
):
    cache = FingerprintCache(
        tmp_path
        / "cache.db"
    )

    first = (
        tmp_path
        / "one.mp3"
    )

    second = (
        tmp_path
        / "two.mp3"
    )

    first.write_bytes(
        b"one"
    )

    second.write_bytes(
        b"two"
    )

    cache.put(
        make_result(
            first,
            (1,),
        )
    )

    cache.put(
        make_result(
            second,
            (2,),
        )
    )

    assert cache.count() == 2


def test_put_updates_existing_record(
    tmp_path,
):
    audio = (
        tmp_path
        / "song.mp3"
    )

    audio.write_bytes(
        b"audio"
    )

    cache = FingerprintCache(
        tmp_path
        / "cache.db"
    )

    cache.put(
        make_result(
            audio,
            (1, 2),
        )
    )

    cache.put(
        make_result(
            audio,
            (8, 9),
        )
    )

    result = cache.get(
        audio
    )

    assert result is not None

    assert (
        result.fingerprint
        == (8, 9)
    )

    assert cache.count() == 1


def test_non_raw_result_is_rejected(
    tmp_path,
):
    audio = (
        tmp_path
        / "song.mp3"
    )

    audio.write_bytes(
        b"audio"
    )

    cache = FingerprintCache(
        tmp_path
        / "cache.db"
    )

    result = FingerprintResult(
        path=audio,
        duration_seconds=10.0,
        fingerprint="compressed",
        raw=False,
    )

    try:

        cache.put(
            result
        )

    except ValueError:

        pass

    else:

        raise AssertionError(
            "Expected ValueError."
        )


def test_get_or_compute_uses_cache(
    tmp_path,
    monkeypatch,
):
    audio = (
        tmp_path
        / "song.mp3"
    )

    audio.write_bytes(
        b"audio"
    )

    cache = FingerprintCache(
        tmp_path
        / "cache.db"
    )

    calls = {
        "count": 0,
    }


    def fake_calculate(
        path,
        fpcalc_path,
        *,
        raw,
        timeout_seconds,
    ):

        calls["count"] += 1

        return FingerprintResult(
            path=Path(path),
            duration_seconds=55.0,
            fingerprint=(
                10,
                20,
                30,
            ),
            raw=True,
        )


    monkeypatch.setattr(
        "audio_rescue.fingerprint_cache.calculate_fingerprint",
        fake_calculate,
    )


    first, first_hit = (
        cache.get_or_compute(
            audio,
            tmp_path
            / "fpcalc.exe",
        )
    )


    second, second_hit = (
        cache.get_or_compute(
            audio,
            tmp_path
            / "fpcalc.exe",
        )
    )


    assert first_hit is False
    assert second_hit is True

    assert (
        first.fingerprint
        == second.fingerprint
    )

    assert calls["count"] == 1
