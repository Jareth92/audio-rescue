# Audio Rescue

Recover, inspect and organize fragmented music collections using metadata, acoustic evidence, explicit confidence decisions and verifiable file operations.

Audio Rescue was developed from a real USB data-recovery incident. The public code and offline demo are separated from the private collection and its case-specific recognition logs.

## Case study — December 2026

| Metric | Observed result |
| --- | ---: |
| Physical MP3 files inventoried | 3,493 |
| Bytes hashed with SHA-256 | 10,754,469,335 |
| Successful file hashes | 3,493 / 3,493 |
| Initial manual review queue | 213 files |
| AudD identity candidates | 192 |
| SHA-256-verified organization moves | 185 |
| Remaining identity exceptions | 28 (21 no match, 7 ambiguous) |
| Damaged / fragmented files audited and preserved | 751 / 751 |
| Files with decoded signal in the damage audit | 204 |
| Exact binary duplicate groups | 0 |
| Valid fingerprint cache entries before final backfill | 2,534 |
| Fingerprint records added during final backfill | 185 |
| Fingerprint cache records after backfill | 2,719 (integrity check: ok) |
| Fingerprint coverage in artist directories and various artists | 2,682 / 2,687 (99.81%) |
| Fingerprint calculation failures in eligible directories | 5 |
| Complete test suite, Windows / Python 3.13 | 200 passing (2.52 s) |

The 185 organization moves resolved 86.9% of the initial review queue. This is **not** an independently measured identity-accuracy rate or recovery rate for the original device. Hash verification establishes byte integrity, not the correctness of a song identification.

## Architecture

```mermaid
flowchart LR
    A[Recovered MP3 collection] --> B[Inventory and metadata]
    B --> C[Chromaprint and SQLite cache]
    B --> D[Local and external candidate catalogs]
    C --> E[Compare evidence]
    D --> E
    E --> F{Review and confidence}
    F -->|Approved| G[Dry-run move manifest]
    F -->|Unresolved or partial| H[Preserved review queues]
    G --> I[Explicit apply]
    I --> J[SHA-256 verification and SQLite journal]
    J --> K[Checked rollback]
    A --> L[MP3 structure and local decode audit]
    L --> H
```

- **Evidence:** metadata, normalization, Chromaprint, acoustic comparison, identity and confidence models.
- **Providers:** AcoustID and iTunes search clients, catalog validation and preview comparison.
- **Organization:** conservative folder selection, manifest planning, case-aware collision checks, journaled moves and reversal.
- **Auditing:** SHA-256 inventory, exact duplicates, fingerprint-cache maintenance and bounded local FFmpeg decoding.

Refer to [architecture](docs/architecture.md) and [case study](docs/case-study.md) for details.

## Getting started

Python 3.12 or 3.13 is recommended. Run from the repository root.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m audio_rescue --help
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m audio_rescue demo
```

On Linux, use `python3 -m venv .venv` and `.venv/bin/python` instead of the Windows interpreter path.

The demo creates two temporary synthetic byte payloads, not songs. It tests the organization workflow with explicitly fabricated identity evidence and never contacts a recognition service or touches a real music library.

Optional tools: Chromaprint's `fpcalc` is required for real fingerprints; FFmpeg (system executable or `imageio-ffmpeg`) is needed for damage audits. The demo and unit tests do not require an external service or API key.

## CLI

Every collection command takes an explicit music root. Put generated private reports and cache files **outside** that music root.

| Command | Purpose |
| --- | --- |
| `inventory` | Full SHA-256 inventory and exact duplicate groups |
| `cache-fill` | Dry-run or explicit insertion of missing fingerprints in artist folders and `_VARIOS` |
| `damage-audit` | Frame-chain inspection and local decoding of `_DANADOS` and `_FRAGMENTOS` |
| `plan` | Create a dry-run move manifest from reviewed identity rows |
| `move` | Check the manifest; explicitly apply or reverse recorded moves |
| `demo` | Run an offline, self-contained synthetic demonstration |

Examples:

```text
python -m audio_rescue inventory --root "D:/Music" --report-dir reports
python -m audio_rescue damage-audit --root "D:/Music" --report-dir reports
python -m audio_rescue plan --root "D:/Music" --review review.csv --report-dir reports
python -m audio_rescue move --root "D:/Music" --plan reports/organization_plan_TIMESTAMP.json --scope all
```

The last command only checks the plan. See `python -m audio_rescue move --help` for the explicit mutation and reversal options. Do not run an apply and a rollback consecutively unless you intend to undo the changes. Before a real move, back up your collection and stop other writers.

The planner expects direct MP3 files within `_REVISAR` and a CSV using these fields: `query,status,review_action,evidence,flags,artist,title,duration_seconds`. Only unflagged HIT rows with supported or single-excerpt candidate review actions are eligible. A candidate is not a guarantee of identity; an operator must review the evidence and destinations.

## Data preservation and privacy

- Do not publish private media, caches, reports, API keys, or recognition request logs.
- The CLI never uploads audio. Existing programmatic provider clients are separate, opt-in integrations.
- The real case also used a separate AudD recognition workflow. Its collection-specific orchestration and private results are **not** distributed here; the reviewed CSV is the integration boundary.
- No automatic deletion or exact-duplicate cleanup is implemented.
- Hashes and CSV reports contain paths and potentially sensitive metadata. Keep them local.
- The move executor refuses cross-volume copies and existing destinations, and checks file contents. It is not a concurrent-writer lock or a full forensic chain-of-custody system.

## Status

Version 1.0.0 is prepared from RC2, which passed all 200 tests and the offline demo on Windows with Python 3.13 on December 21, 2026. The runtime modules and tests are unchanged from RC2. RC1 exposed a SQLite connection-lifetime issue on Windows; RC2 fixed it and added explicit regression tests that do not rely on garbage collection.

The final cache backfill inserted 185 new rows, reported five calculation failures and passed the SQLite integrity check. The 28 unresolved identities and damaged/fragmented files remain preserved. No claim is made that every original USB file or song was recovered.

GitHub-hosted CI has passed on Ubuntu and Windows with Python 3.12 and 3.13.

### Version 1.0.1

This maintenance release fixes Windows short-path alias
inconsistencies and adds dedicated regression tests.

- 202 tests passed locally on Windows with Python 3.13.
- CI validated on Ubuntu and Windows with Python 3.12 and 3.13.
- Synthetic end-to-end demo with verified rollback.
- Existing safety and integrity checks remain enforced.

Legacy manifests with noncanonical Windows paths may still
be rejected during rollback. Preserve the original manifest
and execution journal; do not edit them manually.

## License

[MIT](LICENSE) for the project source and documentation. No private music or third-party audio recordings are distributed.
