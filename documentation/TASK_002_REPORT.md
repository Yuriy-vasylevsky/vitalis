# Task 002 completion report

Date: 2026-11-07. Source: local generator and automated checks only. No personal health information or external health dataset was used.

## Delivered scope

Implemented all eight Pydantic entity contracts, typed SQLAlchemy mappings, canonical measurement units, UTC timestamps, optional sensitive profile biology, explicit provenance, missingness rules, cross-field validation, profile/evidence relationships, and duplicate/conflict detection. The normalized schema has eight entity tables and one insight-to-metric association table.

Baseline and AI Insight are contracts only. There is no baseline estimator, AI model, Recovery Score, frontend implementation, HealthKit connector, or paid infrastructure. Daily summaries are simple fixture aggregates, not the complete analytics engine.

## Files created

- `backend/app/schemas/health.py`: eight validated domain entities and shared units/types.
- `backend/app/models/health.py`: typed storage models, normalized evidence membership, aware UTC adapter.
- `backend/app/database/local.py`: explicit SQLite engine factory with foreign keys enabled.
- `backend/app/database/mapping.py`: validated mapping with semantic deduplication fingerprints.
- `backend/app/services/data_integrity.py`: duplicate, ownership, provenance, and evidence checks.
- `backend/app/services/synthetic.py`: generator and no-overwrite CLI.
- `backend/pytest.ini` and `backend/tests/{conftest,test_schemas,test_storage,test_synthetic}.py`.
- `test-data/.gitattributes`: LF preservation for checksum inputs; root .gitattributes unchanged.
- `test-data/synthetic/metadata.json`.
- For each of `profile_a`, `profile_b`, `profile_c`: `user.json`, `health_metrics.json`, `sleep_sessions.json`, `workouts.json`, `daily_summaries.json`, `lifestyle_logs.json`.
- This report.

## Files modified

README.md, CHANGELOG.md, backend/requirements.txt, backend/requirements-dev.txt, documentation/DATA_DICTIONARY.md, documentation/ARCHITECTURE.md, and documentation/TESTING.md. Existing empty package markers and reserved frontend directories are retained. tzdata 2026.6 and pytest 8.3.5 with its dependencies were installed locally and pinned.

## Generated records

Default seed: 20261107. Range: 2026-07-01 through 2026-09-28 inclusive, 90 local calendar dates per profile. Generator version: synthetic-v1. Nineteen JSON files, 2,300,070 bytes before any transport transformation. Records below exclude metadata.

| Entity | Profile A: stable | Profile B: disrupted sleep | Profile C: high activity | Total |
| --- | ---: | ---: | ---: | ---: |
| User profiles | 1 | 1 | 1 | 3 |
| Health metrics | 1055 | 1049 | 1090 | 3194 |
| Sleep sessions | 86 | 86 | 86 | 258 |
| Workouts | 39 | 29 | 74 | 142 |
| Daily summaries | 90 | 90 | 90 | 270 |
| Lifestyle logs | 239 | 251 | 237 | 727 |
| **All records** | **1510** | **1506** | **1578** | **4594** |

Each profile has 12 explicit null-valued metric records, 4 absent sleep sessions, and 12 partial sleep sessions. HRV has 11/9/12 completely absent daily records in A/B/C, in addition to the explicit null HRV records. Different frequencies and omitted HR sample slots are intentional. Absence is not zero, and the recorded metadata distinguishes these cases.

## Executed verification

```powershell
backend/.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests -q
backend/.venv/Scripts/python.exe -m pip check
```

Result: **76 tests passed**, no broken package requirements. Tests validate all exported records and exact agreement with freshly generated default data, identifiers, canonical units, timestamps, missingness, all 270 independently reconciled daily summaries, byte-level seed reproducibility, JSON checksums, non-overwrite behavior, DST boundary cases, all eight storage mappings, foreign keys, semantic duplicates across transactions, and fact/hypothesis separation.

The first sandboxed run had 73 passes and one fixture setup error because the system pytest temp directory was inaccessible; an authorized run resolved that access issue. Subsequent domain improvements added two tests; the final full suite has 76 passes. No domain-test failures remain. Package consistency and JSON Git attributes were checked. No frontend, sensor, clinical, migration, security, or production tests were executed.

## Known limitations and next step

Values are engineering fixtures and cannot establish clinical thresholds, accuracy, diagnoses, causal effects, or confidence calibration. Schema bounds express physical and structural constraints, not medical reference ranges. Sampling is sparse and not representative of continuous Apple sensor coverage. Synthetic correlations intentionally contain noise. Timezone-change history, cross-provider reconciliation, baseline estimators, and production persistence/migrations remain unresolved future work. Direct raw SQL/ORM writes do not replace domain and batch validation.

No personal health data was uploaded. Only package distribution services were contacted to install development dependencies. Dataset generation and verification stayed local. No commits or pushes were made.

Recommended next task, only after owner approval: define acceptance criteria for deterministic analytics on these fixtures, including missing-data behavior and baseline estimator choices, before implementing algorithms. Task 003 has not begun.
