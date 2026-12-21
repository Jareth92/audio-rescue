# Changes

## 1.0.1 - 2026-12-21

### Fixed
- Canonicalize Windows filesystem paths in generated manifests.
- Resolve temporary paths consistently in the demo and tests.
- Improve diagnostics for failed demo stages.

### Testing and CI
- Add two regression tests for Windows 8.3 path aliases.
- Validate Python 3.12 and 3.13 on Ubuntu and Windows.
- Update GitHub Actions dependencies and disable matrix fail-fast.
- Pass all 202 tests locally on Windows with Python 3.13.

### Compatibility
- Legacy manifests containing noncanonical Windows paths may
  still be blocked during rollback.
- Existing manifest and journal integrity checks remain enforced.
- No automatic migration of legacy manifests is performed.

## 1.0.0 — 2026-12-21

- RC2 was validated on Windows with 200 passing tests and a successful offline demonstration.
- Documented the final real-world backfill: 185 inserted fingerprints, five failures, 2,719 cache rows and an OK integrity check.
- Promoted the validated RC2 implementation with documentation and version metadata changes only.

## 1.0.0rc2

- Close every SQLite cache connection explicitly after commit or rollback.
- Close backup and move-journal connections even on failure.
- Added connection-lifetime tests that keep connection references alive and do not rely on garbage collection.
- RC1 passed 189 original tests on Windows; nine new tests failed during temporary database cleanup (WinError 32). RC2 fixes the identified resource leak; Windows revalidation is required.

## 1.0.0rc1

- Preserved the original Python core and tests.
- Added a reusable CLI, generic planner and journaled execution/reversal workflow.
- Replaced overwriting-move fallback with a same-volume no-replacement operation.
- Added a read-only collection inventory, damage audit and insert-only fingerprint-cache backfill with SQLite backup.
- Added a synthetic offline demo, integration/safety regression tests, documentation and CI configuration.
- Excluded private media, case-specific recognition scripts, API tokens, cache and reports from distribution.

Full target-platform validation is still required before v1.0.
