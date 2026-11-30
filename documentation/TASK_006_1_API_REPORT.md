# TASK 006.1 — Read-only analytics API implementation

Date: 2026-11-08. Status: **implemented and verified for local synthetic development; awaiting owner acceptance**. This task continues TASK006 after the approved dependency installation and stops before dashboard implementation.

## 1. Outcome and preserved boundaries

All eight versioned GET endpoints are implemented. The existing `/health` response remains `{"status":"ok"}`. DTO contracts and a local API reference are available without external assets. The frontend remains the earlier dependency-verification scaffold; no Today/product dashboard, AI, HealthKit, authentication, subscription or write API was added.

No analytics module, archived source schema, mathematical formula, Python dependency, SQLite schema or historical record changed. All 21 analytics modules match the accepted TASK005.1 hashes. The installed analytics/schema source bundle still matches the manifest of the saved 0.2.1 result, so adding transport contracts has not invalidated its archived identity.

## 2. Implemented endpoints

| GET endpoint | Response / behavior |
| --- | --- |
| `/api/v1/health` | `HealthDTO`: read-only schema/table readiness, schema 2, synthetic-development mode |
| `/api/v1/profiles` | `ProfilesDTO`: the three approved synthetic identities, labels, zones, units and stored date bounds |
| `/api/v1/profiles/{profile_id}/dashboard` | `DashboardDTO`: selected local date, immutable score selections and persisted domain projections |
| `/api/v1/profiles/{profile_id}/scores` | `ScoresDTO`: date pages, all matching stored score revisions, explicit selected IDs and ambiguity |
| `/api/v1/profiles/{profile_id}/sleep` | `DomainDTO`: recorded sessions, nullable `SleepStagesDTO`, stored duration/regularity components |
| `/api/v1/profiles/{profile_id}/activity` | `DomainDTO`: recorded steps/energy/workouts, labeled fixture summary and stored adherence/load components |
| `/api/v1/profiles/{profile_id}/heart` | `DomainDTO`: source-matched SDNN/RHR measurements, stored components and reference metadata |
| `/api/v1/profiles/{profile_id}/history` | `HistoryDTO`: all matching immutable revisions, descending stable keyset pagination |
| `/health` | Backward-compatible foundation process health |

`/openapi.json` contains the exact response/request schemas. `/docs` is a self-contained local HTML reference linking to it; external Swagger/ReDoc CDN assets are disabled. No public write operations are registered. POST to an existing read route returns 405.

### Queries and errors

- UUID profile IDs are validated; unknown profiles return 404.
- Range endpoints accept inclusive `start_date`/`end_date`; maximum span is 366 dates. Omitted end defaults to the latest persisted local date; omitted start defaults to up to 28 dates ending there.
- `limit` is 1–100: dates for scores/domains, records for history. A response includes a bounded page and `next_cursor`; follow it with the same profile/range/version/domain filters.
- Date-page cursors encode the next date; history uses the explicit `(target_date, kind, calculation_id)` descending key. Cursors are scoped to their endpoint/profile/range/version and validated, not used as interpolated SQL.
- Optional `algorithm_version` is an exact stored-version filter; it does not relabel records. A filter without matching records returns empty date wrappers, not substituted results.
- Dashboard accepts `date`, optional `algorithm_version`, `recovery_id` and `vital_id`. An explicitly chosen ID must belong to that profile/kind/date/version selection.
- Invalid parameters/cursors return 422; unavailable/unconfigured/incomplete-schema databases return 503. Persisted representation disagreement returns a sanitized 500 `persisted_integrity_error`. Ambiguous domain/dashboard selection returns 409 `ambiguous_revision` or `ambiguous_snapshot`.
- Stored unavailable scores are successful data responses with exact saved reasons and null values. They are not HTTP failures or zero scores.

## 3. DTO schemas

Contracts live in `backend/app/api/contracts.py`, deliberately outside the directories archived as analytics/schema code. Models forbid extra fields and nonfinite numbers, and use typed dates, aware timestamps, UUIDs, bounded scores/support/completeness and explicit literals.

| DTO | Public fields |
| --- | --- |
| `ProfileDTO` | ID, Profile A/B/C name, scenario, IANA timezone, preferred units, synthetic flag, first/last saved dates, synthetic provenance |
| `ScoreDTO` | Calculation ID, supersedes, kind, local date, timezone, epoch, algorithm/baseline versions, UTC observation interval, calculation time, input as_of, availability, nullable value, variant, exact reasons, support/completeness, persisted explanation/interpretation, components, synthetic flag |
| `ComponentDTO` | Name, nullable normalized/raw values, unit, reason, support, reference/deviation, stored effective weight/contribution/lost points, period, approved baseline metadata and projected provenance |
| `BaselineDTO` | Immutable ID, reference window, displayed reference/unit, distinct-date count and maturity |
| `ProvenanceDTO` | Source, synthetic flag, device/method/band where actually present, epoch; unknown fields remain null |
| `DateEntryDTO` | Requested local date, recorded/no-persisted-result state, records, explicit selected IDs, ambiguous kinds and selection basis |
| `MeasurementDTO` | Persisted observation ID/type/date/instant/value/unit/quality/provenance and measurement basis |
| `SleepDTO`, `SleepStagesDTO` | Recorded session ID/start/end/date, nullable total/in-bed/awake minutes, nullable REM/core/deep minutes and source provenance |
| `WorkoutDTO` | Recorded workout ID/start/end/date/type/duration/nullable energy and source provenance |
| `SummaryDTO` | Persisted steps/energy/workout-duration fixture summary, source and explicit `persisted_fixture_summary` basis |
| `DomainDayDTO`, `DomainDTO` | Date wrappers, frozen zone/epoch/as_of, bounded projected observations/sessions/components, selected calculation IDs and paging |
| `DashboardDTO`, `HistoryDTO` | Typed compositions for the selected date or immutable revision history |
| `ErrorDTO`, `HealthDTO`, `ProfilesDTO`, `ScoresDTO` | Explicit response envelopes |

The complete machine-readable schemas are retained in [openapi.json](task0061-api/final-http-2/openapi.json). These are read contracts, not changes to the original health-domain schemas. `HistoryDTO` additionally returns its requested start/end and a bounded `HistoryDateDTO` calendar for every requested date, including empty dates, independently of the paginated revision records.

## 4. Strict read-only implementation

`backend/app/services/analytics_read.py` owns each connection inside one synchronous operation/thread. It opens SQLite using URI `mode=ro`, then sets `query_only=ON`, `foreign_keys=ON`, `recursive_triggers=ON`, `busy_timeout=5000`. A read transaction provides consistent multi-query access; rollback/close runs on success and failure. Thread checks remain enabled.

Routes do not use the lifespan-owned connection. They do not instantiate `AnalyticsStore`, call replay/calculation engines, create baselines, approve/cancel activations, migrate schemas or write runs. Tests replace engine calculation and store save/replay methods with failure stubs during API calls.

Startup was also strengthened: the retained `app.state.analytics_store` lifecycle attribute now holds a small read-only readiness handle, rather than initializing the analytics writer. Its version/table/writable-working-file preflight and lifecycle compatibility remain; startup performs no CREATE TABLE/CREATE TRIGGER or migration. Existing 208 tests pass unchanged. Direct offline analytics writer/replay tools remain available separately.

Parameterized reads validate persisted header/score/explanation/component agreement, calculation/baseline identities, archived manifest self-consistency, normalized approvals and exact current/reference input-link sets. Normalized members are checked against immutable snapshot hashes/content. Supersedes edges must remain in the same profile/kind/date/zone/epoch and cannot cycle. Per-operation caches avoid repeating verification of immutable members within the same read transaction.

This verifies consistency of retained representations; it is **not a mathematical replay** and does not certify the saved contribution formulas anew. GET never computes new scores, references or trends.

Private snapshot/context dictionaries, manifests, source bundles, biological profile fields and local paths are not returned. API errors omit payloads and exception details. The local launcher binds to `127.0.0.1` and disables access logs; the verification server did the same. No external calls or telemetry are used by the API/docs.

## 5. Revisions, dates and domain semantics

0.2.0 and 0.2.1 remain distinct stored identities. With no explicit version/ID choice, selection uses supersedes-chain heads within a date/kind; it never picks by timestamp, array order or version number. `/scores` preserves all matching records and exposes `ambiguous` plus null selected IDs for independent heads. Dashboard/domain reads refuse unresolved ambiguity. Explicit old-version selection remains possible; history never hides superseded records.

The dashboard's omitted date means **latest persisted local date**, currently 2026-09-28, not the computer's November date. Every requested date appears in each date page. A missing persisted date has `state=no_persisted_result`, empty records and no invented calculation/reason. Stored unavailable results keep their actual status/reasons/null value.

Heart observations are explicitly SDNN or RHR, never RMSSD. Domain reads use the selected context's frozen IANA timezone, epoch and as_of. Measurement availability is separate from score availability: initialization can withhold a score while a recorded SDNN measurement remains visible. Sleep stage gaps remain null. No hidden stage filling, workout-rest inference, score recomputation or carry-forward is performed.

Fixture summary fields are labeled descriptive persisted fixture summaries; they do not replace selected score components or supply analytics support gates. Raw observation/session projections show recorded evidence, not new daily averages or assessments. Baseline maturity and component availability remain those already persisted.

## 6. Actual example responses

The following are projections of actual ScoreDTO responses (the full responses include timestamps, components and interpretation):

Available Recovery:

```json
{
  "calculation_id": "f71b3a82c07d8f81f89e054a5feceb40f077a3f1fda6a2476762c85caa57b8fd",
  "supersedes": "2ac87e285650c5a2a4de6cd1b93b9f7f9d717557e8b6b3e972a3e72820f3b54f",
  "kind": "recovery",
  "target_date": "2026-08-13",
  "timezone": "Europe/Kyiv",
  "epoch": "initial",
  "algorithm_version": "vitalis-relative-wellness-0.2.1",
  "baseline_version": "daa27448171d7721b4b98a65ce2a97fcbb1d3f124e52edd37b2c10c7909c7d89",
  "status": "available",
  "value": 80.56870059757074,
  "variant": "full",
  "reasons": [],
  "support": 0.8148214285714286,
  "completeness": 1.0
}
```

Unavailable Recovery:

```json
{
  "calculation_id": "1b81c8ad99a5be739950f3ac092418149e22ab8e5796395d298dedeaca42d56a",
  "supersedes": null,
  "kind": "recovery",
  "target_date": "2026-07-02",
  "timezone": "Europe/Kyiv",
  "epoch": "initial",
  "algorithm_version": "vitalis-relative-wellness-0.2.0",
  "baseline_version": "4f53cda18c2baa0c0354bb5f9a3ecbe5ed12ab4d8e11ba873c2f11161202b945",
  "status": "unavailable",
  "value": null,
  "variant": "core_only",
  "reasons": [
    "hrv:approved_baseline_unavailable",
    "rhr:approved_baseline_unavailable",
    "duration:approved_baseline_unavailable",
    "regularity:approved_baseline_unavailable",
    "insufficient_component_completeness",
    "insufficient_total_support"
  ],
  "support": 0.0,
  "completeness": 0.0
}
```

Full actual local HTTP responses are retained in [example-available.json](task0061-api/example-available.json) and [example-unavailable.json](task0061-api/example-unavailable.json). The examples are fictional data, not wearable collection or clinical evidence. Stored deterministic explanation text is preserved in its original language; no AI text is generated.

## 7. Tests and data protection evidence

Executed in order:

1. Existing suite, excluding the new API module: **208/208 passed in 34.13 seconds**; original test files unchanged.
2. New API module: **57/57 passed in 14.62 seconds**.
3. Real Uvicorn/HTTP verification, repeated for the final calendar contract: **27 checks passed**, including all six profile endpoints for all three profiles, root/versioned health, concurrent requests, DTO examples, offline docs/OpenAPI, invalid UUID and rejected POST.

One repeated HTTP harness attempt aborted before producing verification evidence; PowerShell retained only its traceback header. It is not counted as a pass and its cause was not established. A fresh run capturing stdout/stderr completed all 27 checks successfully; the linked final evidence is that complete run.

The API suite independently compares **all 542 stored records** across the three profiles, including values, exact unavailable reasons, support/completeness, versions, baseline identities and stored component contributions. It covers every endpoint, null/absent measurements/stages, version/revision preservation, independent-head ambiguity/explicit selection, profile isolation, dates/cursor validation and binding, calendar extremes, connection query-only enforcement/closure, concurrent reads, unavailable/incomplete databases and sanitized corruption errors. Tampering is performed only on new disposable copies with guards deliberately removed, never on the accepted data.

All four database hashes are identical before/after the HTTP verification:

| Database | SHA-256 before = after |
| --- | --- |
| working | `16e93f8394182e8682a624636e1fe52c473b37dab9fc2c2d006de0f33fb492fe` |
| original | `4b730f50872571abedb2748e7cfc4f6acfb30318a81b1c5b95977867b515d67a` |
| backup | `4b730f50872571abedb2748e7cfc4f6acfb30318a81b1c5b95977867b515d67a` |
| disposable | `7c65ea5d230597d0eb2b065cf1a0ce3010bc5604efcc677916da829c8060f8c3` |

Working counts before and after: **542 results, 545 runs, 15 normalized approvals, 1,585 component-approval links; schema 2**. The historical 541 results and 543 runs remain, alongside the previously approved TASK005.2 smoke append. None was added by this API.

The original legacy backup remains unmigrated/read-only. All database checks after verification return `integrity_check=ok` and `foreign_key_check=[]`. No GET execution-audit rows were added. Evidence: [verification.json](task0061-api/final-http-2/verification.json), [existing tests](task0061-api/original-tests.txt), [API tests](task0061-api/api-tests-final.txt), [HTTP execution](task0061-api/http-final.txt), [server log](task0061-api/final-http-2/server.txt).

## 8. Local commands and files

From `C:\Projects\VITALIS`, use direct commands when PowerShell script execution is restricted; no policy change is needed:

```powershell
$env:VITALIS_ANALYTICS_DB = 'C:\Projects\VITALIS\local-data\development\analytics.sqlite'
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --lifespan on --no-access-log
```

Open `http://127.0.0.1:8000/docs` or retrieve `http://127.0.0.1:8000/openapi.json`. Example read:

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/profiles'
Invoke-RestMethod 'http://127.0.0.1:8000/api/v1/profiles/15fa6e91-a130-5af0-bd59-eb68577ec0ba/dashboard?date=2026-08-13'
backend/.venv/Scripts/python.exe -m pytest backend/tests -q -p no:cacheprovider
backend/.venv/Scripts/python.exe scripts/verify_task0061.py --output documentation/task0061-api-new-review
```

Use a new verification output directory; the script refuses overwrites. It performs read-only verification, not provisioning.

New backend files: `app/api/contracts.py`, `app/api/read_routes.py`, `app/api/errors.py`, `app/api/local_docs.py`, `app/services/analytics_read.py`; new tests: `tests/test_analytics_read_api.py`; verification: `scripts/verify_task0061.py`. Updated main/lifecycle wiring and local launcher, README/architecture/roadmap and this report. Analytics modules, original source schemas, dependencies and all historical databases are unchanged.

## 9. Known limitations and next approval

- Supported profiles are the three approved synthetic IDs. No general ingestion, real-user discovery, authentication or public deployment is provided.
- Domain lists are bounded at 100 observations/sessions/workouts per date; the known fixtures fit. Oversized datasets fail closed rather than truncating silently; dense multi-device record-level pagination needs separate design.
- Read transactions and validations have bounded history ranges but no production latency/throughput guarantee. TASK005 M2 engine review-scan performance is unchanged.
- Consistency checks do not prove mathematical/scientific/clinical validity and do not replace offline replay or a live-device protocol review.
- Cursors encode scope and ordering keys; they are validation/paging tokens, not authentication secrets. Local synthetic-only access has no authorization layer.
- The offline `/docs` page is a reference rather than Swagger's remote interactive client. OpenAPI JSON is complete and locally accessible.
- The frontend remains the earlier tooling smoke scaffold. No Today Dashboard page was implemented in TASK006.1. Parent TASK006 is not claimed complete.

**Await owner approval. The next authorized phase should be one working Today Dashboard connected to this API.**
