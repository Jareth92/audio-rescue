"""Chromaprint/fpcalc integration for Audio Rescue.

This module generates acoustic fingerprints.
It does not decide whether two recordings are identical.
"""

from __future__ import annotations

import json
import subprocess

from dataclasses import dataclass
from pathlib import Path


class FingerprintError(RuntimeError):
    """Base error raised when fingerprint generation fails."""


class FingerprintTimeoutError(FingerprintError):
    """Raised when fpcalc exceeds the configured timeout."""


@dataclass(frozen=True)
class FingerprintResult:
    """Observed fingerprint data from fpcalc."""

    path: Path
    duration_seconds: float

    fingerprint: str | tuple[int, ...]

    raw: bool = False


def calculate_fingerprint(
    path: Path,
    fpcalc_path: Path,
    *,
    raw: bool = False,
    timeout_seconds: float = 60.0,
) -> FingerprintResult:
    """Generate one fingerprint using fpcalc.

    This function only produces evidence.
    It does not classify or compare recordings.
    """

    path = Path(path)
    fpcalc_path = Path(fpcalc_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Audio file does not exist: {path}"
        )

    if not path.is_file():
        raise IsADirectoryError(
            f"Audio path is not a file: {path}"
        )

    if not fpcalc_path.exists():
        raise FileNotFoundError(
            f"fpcalc does not exist: {fpcalc_path}"
        )

    if not fpcalc_path.is_file():
        raise IsADirectoryError(
            f"fpcalc path is not a file: {fpcalc_path}"
        )

    command = [
        str(fpcalc_path),
        "-json",
    ]

    if raw:
        command.append(
            "-raw"
        )

    command.append(
        str(path)
    )

    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
        )

    except subprocess.TimeoutExpired as exc:
        raise FingerprintTimeoutError(
            f"fpcalc timed out after "
            f"{timeout_seconds} seconds."
        ) from exc

    except OSError as exc:
        raise FingerprintError(
            f"Could not execute fpcalc: {exc}"
        ) from exc

    if completed.returncode != 0:
        stderr = (
            completed.stderr
            or ""
        ).strip()

        if not stderr:
            stderr = "no error message"

        raise FingerprintError(
            f"fpcalc failed with code "
            f"{completed.returncode}: {stderr}"
        )

    try:
        payload = json.loads(
            completed.stdout
        )

    except (
        json.JSONDecodeError,
        TypeError,
    ) as exc:
        raise FingerprintError(
            "fpcalc returned invalid JSON."
        ) from exc

    try:
        duration = float(
            payload["duration"]
        )

        fingerprint = payload[
            "fingerprint"
        ]

    except (
        KeyError,
        TypeError,
        ValueError,
    ) as exc:
        raise FingerprintError(
            "fpcalc JSON is missing required fields."
        ) from exc

    if duration < 0:
        raise FingerprintError(
            "fpcalc returned a negative duration."
        )

    if raw:
        if not isinstance(
            fingerprint,
            list,
        ):
            raise FingerprintError(
                "Raw fpcalc fingerprint is not a list."
            )

        if not fingerprint:
            raise FingerprintError(
                "fpcalc returned an empty fingerprint."
            )

        if not all(
            isinstance(value, int)
            and not isinstance(value, bool)
            for value in fingerprint
        ):
            raise FingerprintError(
                "Raw fingerprint contains invalid values."
            )

        parsed_fingerprint = tuple(
            fingerprint
        )

    else:
        if not isinstance(
            fingerprint,
            str,
        ):
            raise FingerprintError(
                "Compressed fpcalc fingerprint is not text."
            )

        fingerprint = (
            fingerprint.strip()
        )

        if not fingerprint:
            raise FingerprintError(
                "fpcalc returned an empty fingerprint."
            )

        parsed_fingerprint = fingerprint

    return FingerprintResult(
        path=path,
        duration_seconds=duration,
        fingerprint=parsed_fingerprint,
        raw=raw,
    )
