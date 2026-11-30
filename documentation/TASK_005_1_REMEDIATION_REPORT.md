# TASK 005.1 — Analytics reliability remediation

Date: 2026-11-08. Scope: approved H1-H4 and M1 corrections. Algorithm: `vitalis-relative-wellness-0.2.1`. Analytics SQLite schema: **2**.

## 1. Assessment and scope

The four HIGH findings and the approved activation-monotonicity policy are corrected within the exercised synthetic regression and independent-audit scope. Original mathematics, component weights, normalization, maturity/completeness/expiry thresholds, source schemas and synthetic exports are unchanged. No original historical result was rewritten. Owner acceptance is still required. TASK006, frontend, AI and HealthKit were not started.

This is an engineering reliability result, not scientific or clinical validation. The limitations recorded in TASK005 still apply except for the specifically remediated defects.

## 2. Findings, causes and implemented corrections

| Finding | Root cause | Correction | Verification |
| --- | --- | --- | --- |
| H1 — HIGH | Deduplication treated old append-only pending rows as still unresolved after resolution | Resolve episode identities explicitly; retain pending/resolution history; append deterministic recovery/re-arming evidence and a new episode identity | First detection, same-episode retry, resolution, recovery, recurrence, old/new acknowledgment and no-recovery cases |
| H2 — HIGH | `INSERT OR IGNORE` swallowed different activations under one logical key | Exact-content retries; serialized `BEGIN IMMEDIATE` writes; normalized approval ledger and component-to-approval relation; conflicting logical activations abort | Independent books, conflicting writers, identical concurrent retries, normalized context checks and rollback |
| H3 — HIGH | UPDATE/DELETE guards missed replacement; replay compared explanations alone | BEFORE INSERT identity guards plus UPDATE/DELETE guards, recursive triggers/FKs on managed connections; full persisted representation reconciliation | REPLACE/UPDATE/DELETE rejection, header/payload/component/identity/algorithm/baseline/support/completeness/status/input/approval tampering, valid retries and crash recovery |
| H4 — HIGH | Quarantine keys omitted measurement stream identity | Feature/date/full identifiable stream quarantine, with explicit partial-identity wildcards | Device/method/band/source isolation; malformed-value/time isolation; unchanged selected observations, hashes, references, support and both scores; real engine/save/replay test |
| M1 — MEDIUM | Registration order and effective order were inconsistent | Validate complete effective timelines; reject backwards/same-instant conflicts; explicit audited cancellation; SQL enforces the union of independently registered schedules | Older scheduled/newer immediate, two future schedules, valid reverse registration, cancellation, concurrent schedules and replay across activation boundaries |

### H1 episode and recovery boundaries

An unresolved episode remains one episode regardless of repeated monitoring. Resolution appends evidence and preserves its original pending row. Resolution alone does **not** re-arm the detector.

After resolution, re-arming requires a later completed local date with a valid observation, sufficient known observations in the detector's existing window, and a false detector condition. The first such date is retained as a re-arming boundary. Fast review requires at least five known dates in seven with fewer than five adverse deviations; sustained review requires at least 21 known dates in 28 with median adverse deviation below .5. These are the existing detector boundaries, not new score thresholds. Missing data alone cannot re-arm an episode. Monitoring through `review_day()` rejects incomplete/future dates.

A new qualifying departure after re-arming gets a distinct event ID referencing the prior episode and boundary. All unresolved event IDs for the feature/stream must be acknowledged before replacement; acknowledging the old episode does not acknowledge the new one. Sparse monitoring can derive an intervening recovery boundary from retained daily observations without inventing measurements.

### M1 cancellation and timeline policy

For each user/feature/stream, reference window ends cannot decrease in effective-time order. Two different approvals cannot share an effective instant. The entire scheduled timeline is checked, including future activations, rather than merely today's selected reference.

`BaselineBook.cancel_activation(approval_id, actor=..., reason=..., at=...)` accepts only a known approval cancelled at or after its decision and strictly before its activation. It retains the original approval and appends actor/reason/time/identity evidence. Identical cancellation retries are idempotent. Cancellation becomes durable with `AnalyticsStore.save()` in the same transaction as normalized cancellation/review records. Reusing an old book that omits a persisted cancellation fails for new results; verified retries of already retained history remain possible. Historical replay uses its frozen context and never substitutes later approvals or rewrites earlier calculations.

### H4 incomplete identity policy

Known metric stream dimensions are user, source, device, method, canonical unit, explicit epoch and measurement band. Sleep/workout streams retain the dimensions actually present in their contracts. Known date/identity fields limit the affected slice. Unknown time broadens only the identifiable stream; unknown identity fields are wildcards within the affected record family. Completely unidentifiable malformed data uses a conservative family scope. Malformed values are never repaired or counted as observations.

Malformed raw-input checks exercise `validate_inputs` → aggregation → the score components. The typed `ProfileDataset` boundary remains strict and rejects schema-invalid exports; no permissive raw ingestion/persistence API was added. Semantic duplicates that satisfy the schema are additionally exercised end to end through the actual engine, SQLite save and replay. Original source provenance and original fixture files are preserved.

## 3. Files changed

Existing production modules: `baseline_engine.py`, `data_quality.py`, `aggregation.py`, `engine.py`, `persistence.py`, `versioning.py`, all under `backend/app/analytics/`. New production modules: `storage_integrity.py`, `replay_integrity.py`, `historical_compatibility.py`.

New tests: `backend/tests/test_analytics_remediation.py`. Reproduction: `scripts/validate_task0051.py`. Documentation: this report, README and CHANGELOG. Inspectable evidence is under [task0051-remediation/](task0051-remediation/). Existing TASK005 reports/probes, existing tests, approved specifications, source schemas, requirements and original fixtures are preserved.

Algorithm identity changes to 0.2.1 to distinguish corrected behavior. The parameter fingerprint remains `e3ec7ddfc944d806b7c8408135c0d8b52455cad4ce6a4e0cb8947d90995f025c`; no component formula changed.

## 4. Migration and backward compatibility

The original unversioned schema was inspected before persistence changes. Ordinary opening of a legacy database now raises `MigrationRequiredError`. Opt-in migration uses `AnalyticsStore(copied_path, migrate=True)`. The validation runner refuses an existing output path, copies the original database and migrates only that copy.

Schema 2 adds four tables without changing legacy rows:

- `analytics_approval_ledger`: exact approved identity/content and effective/window chronology.
- `analytics_activation_cancellations`: immutable cancellation evidence linked to its approval.
- `analytics_component_approvals`: each reference-bearing component linked to a normalized approval.
- `analytics_schema_migrations`: explicit migration receipt.

The migration checks legacy approval hashes/content, header-versus-payload values, component identity/content, baseline versions and approval context agreement. It backfills relations, adds write/timeline guards, sets `user_version=2`, checks FKs and commits atomically. Inconsistent legacy data is rejected rather than silently repaired. Future approvals use the new ledger; the legacy `analytics_approvals` table is retained as archival data. Consequently the old audit probe's `approval_rows` field counts only the archival table and is zero for a fresh schema-2 run; it is not the current approval count.

The disposable migrated original retains **541 results, 543 runs, 15 legacy approvals and 15 normalized approvals**, with **1,580 component-approval links**. All ten original tables have unchanged logical row hashes. Every original baseline, review and input relationship is retained.

The exact original 0.2.0 archive hash is explicitly allowlisted for mathematically compatible replay only when its archived bundle checksum, parameters and runtime agree. Recalculation must then match the entire retained result. Unknown archives/runtime changes fail closed. This compatibility adapter does not execute arbitrary archived source or demonstrate restoration of a different historical runtime.

## 5. Tests and independent evidence

The existing **165 tests** remain unchanged. **34 new regression cases** cover all remediation areas, including separate concurrent SQLite connections, transaction rollback, cancellation persistence and stale books, repeated episodes, source invariance, and deliberate tampering only on fresh scratch databases with guards explicitly removed for the replay tests. The final full run in `C:/Projects/VITALIS` passed **199/199 tests in 32.68 seconds**, with no failures or warnings; see [pytest output](task0051-remediation/final-checks/pytest.txt).

Final full-suite result and log are retained in [final-checks/](task0051-remediation/final-checks/). Earlier intermediate runs found two test-fixture setup errors (a foreign-key guard prevented the intended deliberate corruption, and the chosen alternate method equalled the original); these were corrected before acceptance. They were not engine defects or accepted failures. An initial sandbox-only run lacked Windows temp-directory access; subsequent authorized runs completed normally.

The unchanged TASK005 audit functions were rerun from exact script copies in the new evidence directory. Both recurring-episode reproductions now retain a new unresolved event and reject replacement without fresh acknowledgment. The original activation-conflict probe rejects the second write atomically. The original replacement probe rejects overwrite, retains **87.84367898497177** and replays the same value. Its hardcoded `replay_detected_disagreement=false` field is not a failure: replacement was blocked, so no disagreement exists. Dedicated guard-disabled tampering regressions verify actual disagreement detection. The scheduled-rollback reproduction now raises the expected non-monotonicity rejection.

The original crash worker exited with code **73** after in-transaction result/component/link writes and before the final run insert. Reopening retained exactly one committed August 22 result and one run, with `integrity_check=ok` and no FK violations. No interrupted August 23 result remained.

Independent original-data oracle results:

| Check | Result |
| --- | --- |
| Original 540 profile/date/score attempts | **540 checked, zero discrepancies**, including unavailable states/reasons and archived values |
| Independent baseline statistics | **105 comparisons**, no discrepancy above 1e-9 |
| Original independent golden calculations/edge checks | **34/34 passed** |
| Maximum score error against Decimal oracle | 1.5631940186722204e-13 |
| Maximum support-index error | 1.1102230246251565e-16 |

Golden mathematics is unchanged; only its output directory was redirected. The original oracle calculations are imported unchanged and its output directory redirected. Original audit outputs are not overwritten. See [oracle evidence](task0051-remediation/evidence-run1/independent_oracle.json), [540-date ledger](task0051-remediation/evidence-run1/availability_540.csv), [golden checks](task0051-remediation/evidence-run1/golden_results.json), and [original probes](task0051-remediation/evidence-run1/original_probes.json).

## 6. Availability and historical integrity

| Profile | Recovery available / 90 | VITAL available / 90 | Change from TASK004/005 |
| --- | ---: | ---: | --- |
| A | 38 | 37 | None |
| B | 33 | 32 | None |
| C | 36 | 36 | None |

Every original unavailable state and archived numerical value/reason array still agrees. Missing-data gates, reference maturity and expiry were not relaxed. Correct isolation of an added conflicting unselected device is verified separately and is not represented as increasing the original fixture availability.

**All 541 original results replayed successfully** on the migrated disposable copy, checking header/full score/component values, identities, versions, support, completeness, status, immutable snapshot members and input/approval links. `integrity_check=ok`; `foreign_key_check=[]`. The original database remained byte-identical, SHA-256 `4b730f50872571abedb2748e7cfc4f6acfb30318a81b1c5b95977867b515d67a` before and after. [Migration/replay evidence](task0051-remediation/evidence-run1/summary.json) records the copy path and unchanged legacy-table inventory.

A final-source recheck repeated the original adversarial probes, all 540 oracle attempts and 34 golden checks, plus nine representative available/unavailable historical replays. All passed. SHA-256 preservation checked all **120 pre-existing files** and found changes only in authorized implementation files; approved source schemas, old tests/specifications/audit artifacts, fixtures and original historical files remained unchanged. Final production files in both working locations matched byte for byte. See [final-source evidence](task0051-remediation/final-checks/summary.json) and [verification script](task0051-remediation/final_checks.py). README/CHANGELOG updates were subsequently synchronized as documented metadata changes.

Migration plus exhaustive replay took **550.476 seconds** in this run. That includes validation and evidence work and is not a production throughput benchmark. No new 365/1000-day performance or SQLite throughput claim is made.

## 7. Reproduction

From the project root, with the existing venv and original local TASK004 artifacts:

```powershell
backend/.venv/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider
backend/.venv/Scripts/python.exe scripts/validate_task0051.py --output documentation/task0051-remediation/my-review
```

Use a new output directory. Original audit functions still identify `C:/Projects/VITALIS` explicitly. No original fixture or historical database is a write target. Do not point an opt-in migration at the original history before reviewing and accepting the migrated copy.

## 8. Remaining risks, exclusions and acceptance boundary

- M2's previously measured superlinear review scans remain a deferred improvement; no score/performance optimization was introduced here.
- Real-device comparability, source acquisition/authentication, scientific validity, correlated-input/selection effects and clinical validation remain unestablished.
- Strict unknown-archive/runtime refusal is intentional. The explicit known-archive adapter is not a deployment system for arbitrary historical implementations.
- SQLite guards protect managed writes and replay detects inconsistent retained representations. They cannot prevent an administrator from deleting guards and coherently rewriting every artifact; no such security boundary is claimed.
- Completely unidentified malformed records require conservative quarantine. Raw schema-invalid export persistence remains outside the typed dataset contract.
- Cancellation is durable only after its book is transactionally persisted; no frontend, authentication workflow or external review service was added.
- The original database is intentionally **not migrated in place**. The owner must review the disposable migrated artifact before adopting a schema-2 working copy.

No approved H1-H4/M1 requirement is intentionally deferred within these API/testing boundaries. Broader live-device, historical-runtime and clinical work remains outside TASK005.1. The implementation is submitted for owner acceptance; permission to begin TASK006 or frontend work is not inferred.
