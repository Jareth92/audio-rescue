"""Persistent SQLite cache for raw Chromaprint fingerprints."""

from __future__ import annotations

import json
import sqlite3

from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from audio_rescue.fingerprint import (
    FingerprintResult,
    calculate_fingerprint,
)


@dataclass(frozen=True)
class CachedFingerprint:
    path: Path
    size: int
    mtime_ns: int
    duration_seconds: float
    fingerprint: tuple[int, ...]


def _file_signature(
    path: Path,
) -> tuple[int, int]:

    stat = path.stat()

    return (
        stat.st_size,
        stat.st_mtime_ns,
    )


class FingerprintCache:

    def __init__(
        self,
        database_path: Path,
    ) -> None:

        self.database_path = Path(
            database_path
        )

        self.database_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self._initialize()


    def _connect(
        self,
    ) -> sqlite3.Connection:

        connection = sqlite3.connect(
            self.database_path
        )

        connection.row_factory = (
            sqlite3.Row
        )

        return connection


    def _initialize(
        self,
    ) -> None:

        with closing(self._connect()) as connection, connection:

            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS fingerprints (
                    path TEXT PRIMARY KEY,
                    size INTEGER NOT NULL,
                    mtime_ns INTEGER NOT NULL,
                    duration_seconds REAL NOT NULL,
                    fingerprint_json TEXT NOT NULL
                )
                """
            )


    def get(
        self,
        path: Path,
    ) -> CachedFingerprint | None:

        path = Path(path)

        if not path.exists():
            return None

        size, mtime_ns = (
            _file_signature(
                path
            )
        )

        with closing(self._connect()) as connection, connection:

            row = connection.execute(
                """
                SELECT
                    path,
                    size,
                    mtime_ns,
                    duration_seconds,
                    fingerprint_json
                FROM fingerprints
                WHERE path = ?
                """,
                (
                    str(
                        path.resolve()
                    ),
                ),
            ).fetchone()


        if row is None:
            return None


        if (
            row["size"] != size
            or row["mtime_ns"] != mtime_ns
        ):
            return None


        values = tuple(
            int(value)
            for value in json.loads(
                row["fingerprint_json"]
            )
        )


        return CachedFingerprint(
            path=path,
            size=size,
            mtime_ns=mtime_ns,
            duration_seconds=float(
                row["duration_seconds"]
            ),
            fingerprint=values,
        )


    def put(
        self,
        result: FingerprintResult,
    ) -> CachedFingerprint:

        path = Path(
            result.path
        )

        if not result.raw:

            raise ValueError(
                "Fingerprint cache requires raw fingerprints."
            )


        if not isinstance(
            result.fingerprint,
            tuple,
        ):

            raise TypeError(
                "Raw fingerprint must be a tuple."
            )


        size, mtime_ns = (
            _file_signature(
                path
            )
        )


        payload = json.dumps(
            list(
                result.fingerprint
            ),
            separators=(
                ",",
                ":",
            ),
        )


        with closing(self._connect()) as connection, connection:

            connection.execute(
                """
                INSERT INTO fingerprints (
                    path,
                    size,
                    mtime_ns,
                    duration_seconds,
                    fingerprint_json
                )
                VALUES (?, ?, ?, ?, ?)

                ON CONFLICT(path) DO UPDATE SET
                    size = excluded.size,
                    mtime_ns = excluded.mtime_ns,
                    duration_seconds = excluded.duration_seconds,
                    fingerprint_json = excluded.fingerprint_json
                """,
                (
                    str(
                        path.resolve()
                    ),
                    size,
                    mtime_ns,
                    result.duration_seconds,
                    payload,
                ),
            )


        return CachedFingerprint(
            path=path,
            size=size,
            mtime_ns=mtime_ns,
            duration_seconds=(
                result.duration_seconds
            ),
            fingerprint=(
                result.fingerprint
            ),
        )


    def get_or_compute(
        self,
        path: Path,
        fpcalc_path: Path,
        *,
        timeout_seconds: float = 60.0,
    ) -> tuple[
        CachedFingerprint,
        bool,
    ]:
        """Return fingerprint and whether cache was hit."""

        cached = self.get(
            path
        )

        if cached is not None:

            return (
                cached,
                True,
            )


        result = calculate_fingerprint(
            path,
            fpcalc_path,
            raw=True,
            timeout_seconds=(
                timeout_seconds
            ),
        )


        cached = self.put(
            result
        )


        return (
            cached,
            False,
        )


    def count(
        self,
    ) -> int:

        with closing(self._connect()) as connection, connection:

            row = connection.execute(
                """
                SELECT COUNT(*) AS total
                FROM fingerprints
                """
            ).fetchone()

        return int(
            row["total"]
        )
