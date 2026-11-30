# TASK 005.2 — Final migration acceptance and release readiness

Date: 2026-11-08. TASK005.1 is approved by the owner. Analytics algorithm remains `vitalis-relative-wellness-0.2.1`; analytics database schema remains **2**. No analytics module, formula, weight, threshold, source fixture or historical result was changed.

## 1. Assessment

**PASS for the verified local development migration, startup and persistence checks.** A separate writable schema-2 working copy is prepared. The original legacy file and additional read-only backup are preserved. The environment is ready for owner review of the proposed frontend integration contract; frontend work is not started.

This acceptance is for the local synthetic-data development foundation. It is not a clinical validation or production deployment approval. Frontend implementation, analytics HTTP endpoints, AI and HealthKit remain outside this task. Owner approval is required before starting the next phase.

## 2. Migration review and verification

Reviewed `backend/app/analytics/storage_integrity.py` and the `AnalyticsStore` constructor/save/replay paths. The migration uses an explicit opt-in, `BEGIN IMMEDIATE`, additive tables, normalized identity/content checks, immutable/timeline guards, a migration receipt and transactional rollback. Ordinary store opening refuses legacy history before schema DDL. The migration does not rebuild or delete the historical tables.

The TASK005.1 disposable schema-2 artifact was inspected read-only. A fresh development file was copied from the original legacy history and migrated with `AnalyticsStore(working_path, migrate=True)`. The original and historical backup were never migration targets. Every old table was compared with the original; every data table in the new migrated file was compared with the accepted disposable artifact. The only permitted schema-2 table difference was the timestamped migration receipt.

| Verification | TASK005.1 disposable | Fresh working copy, before smoke writes |
| --- | ---: | ---: |
| Historical results | 541 | 541 |
| Historical runs | 543 | 543 |
| Normalized approvals | 15 | 15 |
| Component-approval links | 1,580 | 1,580 |
| Invalid component/anchor/approval relationships | 0 | 0 |
| Reference-bearing components without approval links | 0 | 0 |
| SQLite integrity | `ok` | `ok` |
| Foreign-key violations | 0 | 0 |

**All 541 historical replay checks passed again in TASK005.2 on the fresh development copy.** That copy was first shown equivalent to the accepted disposable artifact for every data table, including every immutable historical row. Thus the disposable artifact was reviewed without changing it and the independently migrated development file exercised the full replay path. Every replay ID is retained in `verification.json`. SQLite integrity and FK checks passed before and after the persistence test.

All previous rows are checked again after the development-only append test. Data comparisons include results, runs, baselines, reviews, snapshots, normalized members and approval/input relationships. Newer unrelated metadata is not substituted into frozen historical contexts.

## 3. Database locations and SHA-256 inventory

All paths below are absolute Windows paths. Files contain fictional synthetic data only.

| Role | Exact path | Protection/use |
| --- | --- | --- |
| Original legacy history | `C:\Projects\VITALIS\local-data\task004-verified\analytics.sqlite` | Unmigrated; original bytes preserved; Windows read-only attribute enabled |
| Additional historical backup | `C:\Projects\VITALIS\local-data\historical-backups\task0052\analytics-legacy.sqlite` | Separate byte-identical read-only backup; never opened for migration |
| Accepted TASK005.1 disposable migration | `C:\Projects\VITALIS\documentation\task0051-remediation\evidence-run1\migrated-original.sqlite` | Inspected read-only; original artifact preserved |
| Development working database | `C:\Projects\VITALIS\local-data\development\analytics.sqlite` | Separate writable schema-2 database; selected explicitly by the local launcher |

| File/state | SHA-256 |
| --- | --- |
| Original legacy history | `4b730f50872571abedb2748e7cfc4f6acfb30318a81b1c5b95977867b515d67a` |
| Additional read-only backup | `4b730f50872571abedb2748e7cfc4f6acfb30318a81b1c5b95977867b515d67a` |
| Accepted disposable schema-2 artifact | `7c65ea5d230597d0eb2b065cf1a0ce3010bc5604efcc677916da829c8060f8c3` |
| Working file immediately after migration | `2072dc2873b660e63e2518a93309fe37615d20518f98bceed75e89683e15d6b0` |
| Working file after save/retry checks (current) | `16e93f8394182e8682a624636e1fe52c473b37dab9fc2c2d006de0f33fb492fe` |

The read-only attribute is protection against accidental writes, not an administrator-proof access-control or cryptographic boundary. Setting it changes file metadata only; the original's content hash is unchanged. The accepted disposable artifact's hash is also unchanged. Working-file hashes are point-in-time evidence and naturally change when new calculations/runs are appended. No backup is selected as the writable development database.

## 4. Startup compatibility and local operation

Previously FastAPI had only a database-independent `/health` endpoint. This task adds an explicit lifecycle connection controlled by `VITALIS_ANALYTICS_DB`, outside the archived analytics code bundle. It checks an absolute existing file, schema version 2, all required analytics tables and a writable working file before opening `AnalyticsStore`; it closes the connection at shutdown.

No startup path installs packages, creates a missing database, chooses a backup automatically or opts into migration. A legacy database raises `MigrationRequiredError` with instructions to migrate a separate copy. Missing, relative, blank, read-only schema-2 or incomplete-schema selections fail clearly. Database-free foundation mode remains possible when the variable is absent; `/health` in that mode is not proof of database readiness. Use the launcher for database-backed development.

From `C:\Projects\VITALIS`:

```powershell
./scripts/start-development.ps1
```

Equivalent explicit invocation:

```powershell
$env:VITALIS_ANALYTICS_DB = 'C:\Projects\VITALIS\local-data\development\analytics.sqlite'
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --lifespan on
```

The PowerShell launcher uses the existing project venv and restores its previous environment-variable value when it exits. No persistent machine PATH/environment changes were made. Bind address is local loopback only.

Actual Uvicorn startup with the explicitly selected working database returned **HTTP 200**, `{"status":"ok"}`, from `/health`. Startup with the unmigrated original exited with code **3** and a clear `MigrationRequiredError`; its hash remained unchanged. The final startup code was rechecked after adding full-table and writable-file checks; see [final startup evidence](task0052-readiness/final-startup/startup.json). Unit tests also verify connection closure at lifecycle shutdown, missing-file noncreation, blank/relative configuration errors, incomplete schema rejection and read-only schema-2 rejection.

The working connection reported `user_version=2`, `foreign_keys=1`, `recursive_triggers=1`, `busy_timeout=5000` ms, `journal_mode=delete`, and `synchronous=2` (FULL). The managed connection retains default SQLite thread affinity. No WAL mode or new infrastructure was introduced.

## 5. Persistence and historical protection

A real synthetic Recovery calculation for 2026-08-13 was appended under algorithm 0.2.1 using the original frozen approval context and an explicit `supersedes` link. The new result and its previous 0.2.0 result both replayed successfully. An identical retry returned the same calculation identity and added only its execution-audit run. Final working counts are **542 results, 545 runs, 15 normalized approvals and 1,585 valid component-approval links**: the original 541/543 records remain intact, with one new result, two new runs and five component links. All prior rows are present unchanged. Final `integrity_check=ok`; `foreign_key_check=[]`.

The smoke calculation is deliberately retained as an auditable synthetic development append. It is not inserted into either backup or the accepted disposable artifact. Historical table rows are never deleted to restore a cosmetically identical count. Exact recorded IDs and post-test counts are included in the machine-readable verification evidence.

## 6. Validation and evidence

The complete backend suite passed **208/208 tests in 46.26 seconds**, including all 199 prior tests and nine startup cases. No failures or warnings were reported. A real local HTTP startup check passed for the final code. PowerShell launcher syntax validation passed. All **21 analytics Python modules** match their accepted TASK005.1 SHA-256 hashes; **49 protected original files** (schemas, original tests/specifications, synthetic exports and historical artifacts) also match. All **64 immutable/timeline triggers** in the working database match the accepted disposable migration. See `code_preservation.json` and `trigger_review.json` alongside the test output.

Migration/replay/persistence acceptance took **543.677 seconds** in this run, including exhaustive reconciliation; this is verification elapsed time, not a performance guarantee.

Evidence in [task0052-readiness/](task0052-readiness/):

- `verification.json`: absolute paths/hashes, counts, all replay IDs, connection settings, persistence IDs and preservation results.
- `startup.json`, `startup-schema2.txt`, `startup-legacy.txt`: initial local Uvicorn process/HTTP checks and legacy refusal; `final-startup/` repeats these against the final startup code.
- `pytest.txt`: final complete test output.
- `execution.txt`: migration/replay/persistence verification execution output.

Provisioning is implemented in `scripts/accept_task0052.py`. It intentionally refuses existing output/backup/working targets and must not be rerun over the accepted development database. `scripts/check_task0052_startup.py` performs actual local HTTP startup probes without installing an HTTP client dependency. The existing full test command remains:

```powershell
backend/.venv/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider
```

## 7. Recommended frontend integration contract — proposal only

No analytics transport/DTO or frontend code is implemented here. Before frontend work, approve a server-side, versioned read contract with these rules:

| Contract area | Required behavior |
| --- | --- |
| Identity/revisions | Return immutable calculation ID, optional `supersedes`, score kind and an opaque synthetic profile ID. The backend selects an explicit revision/version; the client must not merge duplicate target dates or guess the current revision from array order. |
| Time | Return target local date, IANA timezone, source epoch, UTC observation start/end, calculation time and input `as_of`. These dates have distinct meanings. |
| Availability | Return `available`/`unavailable`, nullable numeric value, exact reason codes and full/core variant. Unavailable is a gap, never zero or a carried-forward value. Return all requested dates, including gaps. |
| Versions/references | Return algorithm version and baseline version, selected baseline identities/effectivity and review/expiry state. Preserve historical 0.2.0 and new 0.2.1 identities distinctly. Never relabel old records as recalculated/current. |
| Evidence | Return completeness, nominal support index, component availability/reasons and configured source identity/provenance. Support is not a calibrated probability, clinical confidence or medical reliability guarantee. |
| Semantics | Backend owns calculations, gating, source selection and activation policy. The client displays results and does not recompute scores, fill missing measurements or automatically approve/replace baselines. |
| Interpretation | Mark every profile/result as synthetic. Explain that 100 reflects absence of selected personal-relative penalties, not perfect health or medical clearance. Distinguish full and core-only Recovery. |
| Errors | Use explicit schema/version/integrity/not-found failures. A corrupt or runtime-incompatible historical record is an error, not an empty successful result or an invitation to substitute current code. |
| Privacy | Expose only the metadata needed by the view; keep raw snapshot payloads, local paths and source health records out of default responses. No external upload, telemetry or AI processing of health records. |
| Writes | Keep proposed frontend reads separate from approval/cancellation/migration operations. Future write APIs need explicit actor/reason/acknowledgment, authorization and transactional persistence. |

Only `/health` exists today. Transport routes, pagination/date limits, DTO schemas and frontend acceptance tests require a separate approved task. Integration should use request/operation-scoped SQLite connections or an explicitly serialized worker: the startup-owned `sqlite3` connection has default thread affinity and must not be passed into arbitrary FastAPI threadpool handlers. Do not disable thread checks as an implicit concurrency policy.

## 8. Known limitations and release boundary

- The data remains three synthetic profiles and does not establish scientific/clinical validity, real-device comparability or calibrated confidence.
- Legacy replay uses the exact audited-archive compatibility policy and matching runtime/parameters. It does not restore arbitrary historical runtimes.
- TASK005 M2 review-scan performance remains deferred. Exhaustive acceptance-check elapsed time is not a frontend latency or database-throughput benchmark.
- SQLite constraints/triggers and replay checks are not a defense against an administrator coherently rewriting every artifact and removing guards.
- Windows read-only attributes are not a substitute for independent/offline backups or access controls. No external backup service was introduced.
- Startup table/version checks are not an exhaustive integrity scan on every HTTP request; the complete acceptance checks and immutable-write guards are separate evidence.
- The launcher prepares local backend development only. Analytics read endpoints, public response schemas, authentication and frontend remain unimplemented.

**Submitted for owner acceptance:** migration verification, original-data protection, database-backed startup and development persistence/replay checks pass. No required TASK005.2 check remains unexecuted. Approve the proposed integration contract and the next task before implementing analytics transport or frontend. Original history remains read-only and unmigrated.
