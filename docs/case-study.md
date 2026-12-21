# Case study: recovering a damaged USB music collection

## Original incident

Windows could no longer handle a family music USB normally. Ubuntu detected the device; a TestDisk logical-recovery attempt was followed by PhotoRec file carving. The recovered material was copied off the device before it was formatted and reused. The original recovery was practical, not a fully documented forensic acquisition. A pre-format bitwise image and hash were not documented.

## Identification and organization

The recovered files included generic names, unusable tags, partial audio, artist aliases and title collisions. The project added metadata evidence, Chromaprint comparison, a local SQLite cache, catalog candidates and conservative identity adjudication. Local positive controls and an external recognition pilot led to a larger AudD case-specific review.

- 213 files in the initial review queue.
- 192 candidate identities; 21 no-match files.
- Two organization batches: 148 + 37 = 185 successful moves.
- SHA-256 checks passed for all 185 destination files; journals support checked reversal.
- 28 files remain in review: 21 no-match and 7 ambiguous identities.
- Similar identities and filename collisions were preserved separately, not deduplicated by title.

The case used 272 recorded recognition request attempts; this is an operational count, not a billing estimate or measured accuracy.

## Damaged and fragmented material

| Local decoder outcome | Files |
| --- | ---: |
| No decoded PCM and no contiguous frame-chain evidence | 544 |
| Signal under 5 seconds | 179 |
| Signal from 5 to under 30 seconds | 24 |
| Signal from 30 to under 120 seconds | 1 |
| Near-silent decoded PCM | 3 |
| Total | 751 |

The 204 files with detected signal yielded roughly 582.2 seconds of decoded signal in aggregate. This is not unique music, nor evidence that the segments form complete songs. All 751 byte hashes were later rechecked unchanged. No destructive repair or fragment concatenation was performed.

## Final read-only inventory (2026-12-21)

| Category | MP3 files |
| --- | ---: |
| Artist directories | 2,175 |
| Various artists | 512 |
| Special artist directories | 6 |
| Review | 28 |
| Short review | 21 |
| Damaged | 549 |
| Fragments | 202 |
| Total | 3,493 |

All 3,493 files were hashed successfully (10,754,469,335 bytes). No exact full-file duplicate groups were found. This does not rule out equivalent recordings encoded differently.

The SQLite fingerprint cache passed its integrity check, with 2,534 valid path/signature entries and no stale rows or orphans. The final audit identified 190 missing fingerprints in artist directories and various artists: the 185 newly organized files plus five previously uncacheable files. The subsequent insert-only backfill created a SQLite backup, inserted 185 records, and reported five calculation failures. The cache grew from 2,534 to 2,719 records and passed its integrity check. The scoped artist/_VARIOS selection contained 2,687 files: 2,497 valid entries before backfill, 185 inserted, and five unresolved fingerprint failures (2,682 of 2,687 covered, approximately 99.81%). The remaining workflow folders were intentionally excluded from that backfill.

The final release candidate passed 200 tests on Windows (Python 3.13, 2.52 seconds) and an offline end-to-end synthetic demo. The first candidate had passed 189 original tests but failed nine new integration tests during SQLite temporary-file cleanup; the fix explicitly closes every connection and adds connection-lifetime regression coverage. No real audio or SQLite cache is included in the public source distribution.

## Lessons

1. Preserve original recovered bytes before trying to infer identity.
2. Separate evidence from decisions and decisions from filesystem execution.
3. Use reversible, collision-safe plans and explicit review for uncertain cases.
4. Reconcile claims against observed hashes and logs.
5. A defensible recovery project documents unresolved cases rather than forcing 100% success.
