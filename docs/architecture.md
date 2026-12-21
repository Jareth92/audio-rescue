# Architecture and invariants

## Package boundaries

| Area | Modules |
| --- | --- |
| Domain | `models`, `confidence`, `decisions` |
| Media evidence | `metadata`, `fingerprint`, `acoustic`, `comparison` |
| Entity resolution | `normalize`, `identity`, `title_candidates`, `title_segments`, `strong_consensus` |
| Catalogs | `local_catalog`, `catalog_match`, `catalog_admission`, `preview_probe`, `title_only_probe`, `catalogs` |
| Persistence | `fingerprint_cache`, `cache_maintenance` |
| File planning | `destination`, `planner`, `organization` |
| Execution and audit | `executor`, `move_manifest`, `filesystem`, `inventory`, `damage_audit` |
| Interface | `__main__`, `demo` |

Raw fingerprint evidence is separate from an identity hypothesis. A candidate from a catalog is not authorization to move a file. A dry-run manifest records the reviewed decision, source fingerprint (SHA-256, size, modification timestamp) and destination. The manifest hash binds the SQLite journal to exactly that proposal. Explicit apply records intent before movement, verifies the observed outcome and records its status. A rollback checks the original path and byte identity, operates in the opposite direction without passing through the forward-only policy, and leaves both files untouched if a collision prevents safe restoration.

For the current same-volume collection, the executor uses no-replacement renaming on Windows and exclusive hard-link creation followed by unlinking on POSIX. If an outcome cannot be verified, it stops instead of guessing which path to delete. This is designed for an idle collection; a concurrent hostile writer is outside the threat model.

## Cache policy

The original SQLite schema stores a resolved path, size, mtime, observed duration and the raw fingerprint array. Cache maintenance matches a hash-backed inventory with current file signatures. It excludes workflow folders and stale rows from automatic backfill. The explicit apply creates a SQLite backup, checks file bytes before and after calculation, and inserts new rows only. Failed files remain in place and are reported.

## Damage audit

Contiguous MPEG Layer III frame headers are structural evidence, not proof of a playable recording. FFmpeg attempts bounded local decoding to 8 kHz mono PCM in memory (180 seconds maximum per file). The resulting signal and duration are approximate triage measurements. The tool never writes an audio output or concatenates fragments.

## Reproduction and limitations

The repository is not a replacement for TestDisk/PhotoRec and cannot recreate bytes absent from recovered files. The original practical rescue did not document a pre-format forensic disk image. Public tests and the demo use synthetic data and mock provider lookups; they do not estimate recognition accuracy across the private collection. AudD recognition runs from the real case were collection-specific and are not part of the default CLI.
