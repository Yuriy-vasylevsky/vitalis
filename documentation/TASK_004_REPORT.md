# Task 004 implementation and validation report

Date: 2026-11-07. Algorithm: `vitalis-relative-wellness-0.2.0`. Approved design inputs: ANALYTICS_SPEC.md and ANALYTICS_DECISIONS.md. This is synthetic engineering verification, not clinical validation, diagnostic functionality or a live Apple integration.

## Delivered implementation

All required modules exist in `backend/app/analytics/`: `__init__.py`, `data_quality.py`, `aggregation.py`, `baseline_engine.py`, `hrv_engine.py`, `cardiovascular_engine.py`, `sleep_engine.py`, `activity_engine.py`, `recovery_engine.py`, `vital_score_engine.py`, `confidence_engine.py`, `explanations.py`, and `versioning.py`.

Additional shared/orchestration modules are `types.py`, `common.py`, `engine.py`, `persistence.py`, and `validation.py`. The extra files keep result types, common math/gates, explicit synthetic orchestration, SQLite transactions and evaluation commands separate. There are separate unit-test modules for each required mathematical/domain responsibility; package initialization is tested for absence of database side effects. Integration, storage and edge-case tests exercise the complete flow.

Existing source schemas, health ORM models, synthetic generator/exports, approved specifications and previous tests are preserved. Modified existing files are the analytics package marker, README.md, CHANGELOG.md and documentation/TESTING.md. Added documentation is this report and ANALYTICS_IMPLEMENTATION.md. No packages, network integrations, paid services, frontend, HealthKit, AI or subscription functionality were added.

## Exact implemented mathematics

For accepted distinct daily representatives x, median and MAD use the approved odd/even definition. Transform HRV SDNN only with g(x)=ln(1+x/(1 ms)); use identity in canonical units for other supported metrics. With y=g(x):

```text
mu = median(y)
MAD_y = median(abs(y-mu))
s = max(1.482602218505602 * MAD_y, approved_feature_floor)
z = (g(current_value)-mu)/s
penalty(a) = 100 * clip(a,0,3) / 3

H = 100-penalty(-z_HRV)
R = 100-penalty(z_RHR)
D = 100-penalty(-z_sleep_duration)
G = 100-penalty(z_regularity)
activity_adherence = 100-penalty(abs(z_steps))
```

Sleep regularity uses recorded-session midpoint clock minutes on a circle, a reference circular medoid with deterministic ties, and the median of current seven-night distances compared with reference distance median/robust scale. At least five current timing dates are required. Stage availability and complete-case stage shares remain descriptive; unknown stage durations are never zero-filled. Awake fraction is available only when awake minutes and time in bed are known; awakening count remains unknown.

Recovery's recent load uses .50/.30/.20 weights on clipped deviations for all three preceding step-total dates, against one approved reference preceding the entire lag block. L=100-penalty(z_load). It is not a complete training-load estimate.

```text
Recovery_full = .25*H + .25*R + .28*D + .12*G + .10*L
Recovery_core = (.25*H + .25*R + .28*D + .12*G) / .90
VITAL = .20*H + .20*R + .28*D + .12*G + .20*activity_adherence

C_i = source_support * min(baseline_coverage*baseline_quality,
                           current_coverage*current_quality)
C_score = sum(nominal_weight_i * C_i for available components)
```

All four primary Recovery components are mandatory, with nominal completeness at least .90. Optional activity must satisfy its own gates or is omitted with an explicit core-only mask. Evidence is not divided by .90. VITAL requires all five underlying components. Each required C_i and total C_score must be at least .60. Evidence is an operational index, not a probability or percentage of health, and never multiplies the numerical score. A score of 100 indicates absence of selected personal-relative penalties, not perfect health.

## Baselines, review and freshness

Implemented 7/28/90 elapsed-UTC windows with whole local-date containment, DST-aware expected-date counts, exact distinct-date minima and numeric floors. Core daily minima are 5/21/63. Sparse descriptive features retain their explicitly approved table exceptions; unsupported cardio-recovery protocol is never made eligible by a sample count.

Initial activation and every replacement require explicit approval metadata. A candidate is not an active reference. Mature primary references need 21 accepted dates, at least .75 coverage, full history, correct source/epoch and chronological gates. Active references are immutable; candidates and persistent-deviation events do not replace them. Age >=56 elapsed days from reference window end to the earliest evaluated date makes that reference unavailable.

The latest TASK 004 instruction explicitly changes proposal cadence from the earlier calendar-date choice to **seven new valid dates**. The implementation counts accepted distinct dates after initial activation; gaps do not count. This clarification is recorded without editing either approved document. Monitoring still uses fixed calendar horizons: five of seven deviations at least one scaled unit, or 21 known dates in 28 with median deviation at least .50. Events persist until explicit disposition, and proposals report active/origin reference changes.

Corrections to reference inputs are detected using per-record and training-observation content hashes, even if resulting median/MAD would not change. Affected references return `reference_inputs_changed`, requiring explicit new review. There is no old-reference fallback to conceal the change. Old results retain original snapshots and can replay unchanged.

## Executed tests

Full command from the repository root:

```powershell
backend/.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests -q
backend/.venv/Scripts/python.exe -m pip check
```

**165 tests passed: 76 pre-existing and 89 new.** The full source-workspace run completed in 8.62 seconds with no warnings. The final full regression in `C:\Projects\VITALIS` also passed all 165 tests in 8.85 seconds, with no warnings. Package consistency reported no broken requirements in both copies.

Incremental checks also ran after the core stages (10 new tests, then 20, then 25). An expanded 159-test run initially emitted one synthetic fixture-construction serializer warning; the fixture was corrected and the final full run is warning-free. An initial PowerShell glob invocation collected no tests; it was corrected to explicit directory/-k selection and is not counted as a passing run.

Coverage includes independent arithmetic oracles, distinct-date thresholds on both sides of each boundary, log1p/zero-MAD handling, source separation, null versus zero, no stale carry-forward, required sample bands, midnight/DST/circular timing, incomplete stages, overnight duplicate quarantine, primary-reference initialization, explicit approvals/replacements/dispositions, fixed active anchors, valid-date proposals, persistent signals, 56-day expiry, original-reference drift diagnostics, required score components, optional-activity masks, support thresholds, bounded values, explanation sums, snapshot corrections, transactional rollback, immutable history, algorithm manifest/version changes and replay. No frontend, Apple sensor, AI, clinical, production-security or load-certification tests are claimed.

## Complete three-profile evaluation

Executed locally from `backend`:

```powershell
.venv/Scripts/python.exe -m app.analytics.validation --output ../local-data/task004-verified --approve-synthetic-config
```

Configuration is declared and identical across profiles: all original 90 dates, `as_of=2026-10-01T00:00:00Z`, one initial reference cutoff at local midnight on 2026-08-05, simulated explicit activation five minutes later, and no reference replacements. These are fictional evaluation events, not historical human approvals or clinical clearance. Five initial references per profile remain fixed throughout. Daily review passes generated 34 candidates per profile without activating any.

| Profile | Recovery available / 90 | Full / core-only available | VITAL available / 90 | First available date, both scores |
| --- | ---: | --- | ---: | --- |
| A: stable routine | 38 | 36 / 2 | 37 | 2026-08-13 |
| B: sleep disruption | 33 | 32 / 1 | 32 | 2026-08-13 |
| C: high activity | 36 | 34 / 2 | 36 | 2026-08-13 |

Recovery has 52/57/54 unavailable dates for A/B/C; VITAL has 53/58/54. No unavailable score was replaced with zero. Early dates fail approved-reference/timing-history gates; later gaps reflect absent/null HRV, unknown/absent sleep, missing activity totals and support/completeness gates. The exact reason arrays for every date are in validation.json. The first possible fully approved timing block is followed by a shared synthetic unknown-duration date; actual first available output is August 13, not a forced initialization date.

Descriptive numerical summaries, **conditional on available dates**:

| Profile | Recovery mean (min..max) | VITAL mean (min..max) |
| --- | --- | --- |
| A | 90.76 (75.34..100.00) | 87.49 (70.70..98.11) |
| B | 93.49 (52.65..100.00) | 88.07 (49.08..98.56) |
| C | 88.98 (67.60..100.00) | 86.70 (70.18..98.17) |

These are not a health ranking or equal-exposure comparison. Recovery summaries mix explicitly marked full/core masks and availability differs. B's first disrupted period is partly inside its fixed initial reference; later comparatively ordinary days can consequently receive high personal-relative scores, while the later disrupted period can receive lower scores. Its higher conditional mean does not establish better recovery or invalidate the intended source scenario. C's high habitual activity is normalized to C's own routine and earns no automatic bonus. The fixture's correlated, partly scheduled missingness and one-sided score ceilings limit interpretation.

## Persistence and historical reproducibility

Delivered local artifacts:

- `local-data/task004-verified/analytics.sqlite`: 57,298,944 bytes in this run, ignored by Git.
- `local-data/task004-verified/validation.json`: machine-readable per-date scores/reasons, domain descriptors, review events, candidate counts and timings.

The database contains 3 immutable profile input snapshots, **541 logical calculations**, and **543 execution attempts**. This comprises 540 date/kind results plus one distinct final review-context revision; two final contexts were unchanged and correctly reused prior logical identities instead of creating duplicates. Nine explicit saved-result replays succeeded in the evaluation CLI, in addition to automated replay tests. Foreign-key inspection returned no violations and SQLite integrity_check returned `ok`.

The prepared working copy additionally replayed nine saved examples successfully using its copied source/runtime and database. Its foreign-key check and SQLite integrity check also passed. Forty repository files and the two local artifacts were synchronized with SHA-256 equality checks. The only pre-existing project files modified are README, CHANGELOG, TESTING and the analytics package marker; the other 63 pre-existing files, including approved specifications, source schemas/models, existing tests and all original datasets, remain unchanged.

Separate `analytics_` tables store source snapshots/members, algorithm/runtime/parameter/source-code archives, baseline content versions, approval/review events, results, components, evidence links and execution attempts. One transaction commits a result and its evidence or rolls it all back. A failed attempt has a separate audit entry with only an exception-class code, not health values or an exception message. No application logger emits health records.

Historical corrections create a new snapshot/revision; old rows cannot be updated/deleted through ordinary SQL because append-only triggers guard them. Replay reconstructs the saved input dataset, reference/review state, source configuration, timezone/epoch and as_of, recalculates, and compares the deterministic explanation. It refuses mismatched installed code/runtime/parameters rather than silently applying current math to an old algorithm version. The original Python source and dependency manifests are retained for restoring the correct environment; automatic arbitrary archived-code execution or runtime installation is intentionally absent.

## Performance observations

One local Windows run took **44.14 seconds** for validation, SQLite writes, daily review passes, descriptors and selected replays. Time measured around the 90 daily score calls per profile was approximately .285/.285/.282 seconds for A/B/C (wall-clock elapsed, not a CPU profiler). Per-profile total time including persistence was about 14.42/14.61/15.11 seconds. Most measured overhead is snapshot/context serialization, transactions/evidence links and verification rather than the simple component arithmetic.

These are single-run observations in this development environment, not latency guarantees, load tests or a production benchmark. The evaluation deliberately saves every unavailable date and complete evidence context, increasing storage. Future performance work can batch transactions or deduplicate repeated context while preserving immutable replay semantics.

## Known limitations and remaining technical debt

- Synthetic-only release: no validated real-device protocol, clinical outcome, confidence calibration or real personal health input is used.
- Baseline approvals and reviews are explicit Python APIs/configuration; there is no product UI, identity/authorization service or live health-data endpoint.
- Real ingestion/correction/timezone history is absent; replay is retrospective from retained snapshots, not proof of historical as-known-then availability.
- The original three profiles/one seed are not independent validation. Their bounded noise, shared latent correlations, sparse HR, scheduled missingness and initial reference selection constrain conclusions.
- Steps are a limited exercise proxy, and ordinary routine changes can be penalized. Score plateaus can hide opposite-direction changes, so descriptive flags remain separate. No cardio-recovery contribution is permitted.
- Existing Pydantic source schemas remain strict. Invalid payloads are rejected at the strict engine boundary or quarantined by the lower-level data-quality boundary; no unsupported ingestion-repair behavior is claimed.
- Per-input reference corrections block scores until explicit corrected-candidate review. Invalidated/expired references are never silently replaced.
- New SQLite tables are create-only storage, not a versioned Alembic migration system. Production access controls, retention/deletion, encryption, secure backup, correction workflows and packaged historical-runtime restoration remain future work.
- Logical immutability guards/content hashes are not cryptographic tamper resistance against an administrator changing the database or code. Frozen dataclasses do not deeply freeze every diagnostic container.

TASK 005 is not started. Further product/API work or changes to approved formulas require project-owner approval.
