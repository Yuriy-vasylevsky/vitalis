# Testing

## Verification layers

- Environment: executable versions, PATH resolution, available space, venv and pip availability.
- Backend: Pytest for deterministic domain behavior, validation, missing data, and persistence isolation when these features exist.
- Frontend: Vitest when frontend behavior exists; Playwright later for selected end-to-end journeys.
- Analytics: labeled synthetic fixtures, boundary values, units, timestamps, missingness, duplicate handling, and reproducibility.

## Commands

```powershell
./scripts/check-environment.ps1
backend/.venv/Scripts/python.exe -m pip check
backend/.venv/Scripts/python.exe -m pytest backend/tests
```

If script execution is restricted, run environment commands directly; do not weaken machine-wide policy. Install test dependencies via `backend/requirements-dev.txt`. Collecting zero tests is not a passing test suite.

Task 001 verification results and limitations are recorded in `ENVIRONMENT_AUDIT.md`. A health endpoint smoke check confirms wiring only, not health analytics, security readiness, or production fitness.

## Task 002 suite

From the repository root:

```powershell
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt
backend/.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests -q
```

Coverage includes valid/invalid measurements, explicit null versus observed zero, unit contracts, non-finite and boolean values, timezone normalization, naive/invalid timestamp rejection, optional profile biology, sleep stage arithmetic and missing stages, workout durations and missing sensor fields, summary bounds, baseline contracts, lifestyle unit/score rules, fact/hypothesis separation, semantic duplicates, orphans and cross-user evidence.

Dataset tests check all exported records, 90 distinct dates per user, all twelve metric types, synthetic provenance, missing HRV and sleep, multiple workout types, different sampling frequencies, independently reconstructed daily summaries, fixed-seed equality, byte-identical output in separate directories, checksums, no-overwrite behavior, and DST boundaries. Scenario checks only verify intended fictional differences; they do not validate medical interpretation.

In-memory SQLite tests cover all eight entity mappings, normalized evidence links, foreign-key enforcement, UTC round trips, naive timestamp rejection, and duplicate rejection across transactions. No persistent user database is touched. Pytest tmp_path writes only disposable generated artifacts. A sandbox restricting the system temp directory may require an allowed temporary location or authorized execution outside that restriction; this is not a domain-test failure.

Actual final command and results are recorded in TASK_002_REPORT.md. No frontend, native Apple, AI, Recovery Score, clinical, migration, production-security, or load tests are claimed.

## Task 004 analytics verification

The full command above runs both the original 76 tests and the analytics suite. No new test dependencies are required. Separate test modules cover every required analytics module, plus shared normalization, integration, persistence and edge cases. Fictional edge-case records are explicitly synthetic; negative tests deliberately simulate invalid flags/values.

Coverage includes exact median/MAD/log1p arithmetic, distinct-date minima, constant references/floors, approved activation and candidate replacement, valid-date review cadence, persistent deviations, reference expiry boundaries, prospective reference selection, missing/zero data, incompatible source separation, midnight/DST and overnight duplicate handling, circular timing, partial stages, score weights/masks/support thresholds, explanation contribution sums, local transactions, input corrections, immutable history, version changes and historical replay.

The synthetic evaluation CLI in ANALYTICS_IMPLEMENTATION.md additionally runs all 90 dates for all three profiles, persists 540 date/kind results and any distinct review-context revisions, and replays saved examples. The delivered run contains 541 logical results and 543 execution attempts: one distinct review-context revision and two idempotent retries. These are synthetic engineering checks, not clinical or native-sensor validation. Full test counts, execution observations, availability and artifact locations are in TASK_004_REPORT.md. No frontend, HealthKit, AI, subscription, load benchmark or security certification is implied.
