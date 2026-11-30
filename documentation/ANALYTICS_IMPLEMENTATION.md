# Deterministic analytics implementation

TASK 004 implements the approved mathematics and decisions as local Python code. Algorithm: `vitalis-relative-wellness-0.2.0`. No HTTP health-data API, frontend, AI, HealthKit, subscription or paid dependency is introduced. Source health schemas and existing fixture files are unchanged.

## Entry points

- `app.analytics.engine.AnalyticsEngine`: supported synthetic-only end-to-end boundary; validates source contracts, freezes a snapshot, builds one-source daily views, and calculates both scores for a completed date.
- `engine.configure_streams(reference_end)`: explicit one-time selection from historical date coverage only. Selection is frozen; changing it requires a new engine/epoch/configuration.
- `build_baseline(...)`: creates a descriptive candidate, not an active reference. Window values are 7/28/90 elapsed UTC days; core daily minima are 5/21/63, with approved sparse descriptive exceptions.
- `engine.book.approve(...)`: requires a mature candidate, explicit actor/reason, nonretroactive decision/effective timestamps and acknowledgment of unresolved signals. It never runs automatically.
- `engine.calculate(day)`: pure score calculation. It cannot create approvals or replace baselines. Missing required references/observations return explicit unavailable states.
- `engine.review_day(day)`: explicit review operation generating candidate proposals and persistent-deviation review events without activating references.
- `AnalyticsStore`: separate local SQLite persistence and verified historical replay. Use `close()` when finished.

Lower-level component/aggregation functions are mathematical building blocks, not a substitute for source validation and explicit baseline approval. Use AnalyticsEngine for end-to-end input/date/release gates. Dataclass objects are immutable at field-assignment level; callers should not mutate nested diagnostic dictionaries or bypass constructors. Persistence re-evaluates supplied scores and checks snapshot/reference identities.

## Modules

| Module | Responsibility |
| --- | --- |
| `__init__.py` | Side-effect-free package import |
| `data_quality.py` | Existing Pydantic contract validation, source identity, duplicates, aware times, freshness cutoff, quality/completeness |
| `aggregation.py` | Explicit one-stream local-date daily values, interval totals, sample-band HR means, primary sleep sessions, recorded workouts |
| `baseline_engine.py` | Median/MAD/log-HRV scales, approved references, initialization, 56-day expiry, candidates, review/disposition/invalidation history |
| `hrv_engine.py` | SDNN component and nonoverlapping weekly/monthly comparisons, long context |
| `cardiovascular_engine.py` | RHR comparison; sample-average HR and protocol-unknown cardio-recovery descriptors |
| `sleep_engine.py` | Known duration, circular midpoint regularity, weekly/monthly timing change, awake fraction and stage availability |
| `activity_engine.py` | Symmetric routine adherence and separately lagged recorded-step context |
| `recovery_engine.py` | Full/core-only Recovery and mandatory gates |
| `vital_score_engine.py` | All-component VITAL with grouped-equivalent weights |
| `confidence_engine.py` | Operational support indices, distinct from values and calibrated probabilities |
| `explanations.py` | Values, raw inputs/reference/deviations, weights, contributions, lost points, reasons and nonmedical interpretation |
| `versioning.py` | Algorithm/parameter identity, deterministic canonical serialization, content hashes and runtime metadata |
| `types.py`, `common.py` | Shared typed result values and consistent gates/normalization |
| `engine.py`, `persistence.py`, `validation.py` | Orchestration, transactional evidence storage/replay, explicitly approved synthetic evaluation CLI |

## Synthetic evaluation command

From `C:\Projects\VITALIS\backend`:

```powershell
.venv/Scripts/python.exe -m app.analytics.validation --output ../local-data/my-analytics-run --approve-synthetic-config
```

The destination must not exist. The flag explicitly authorizes the declared **fictional evaluation configuration**: one initial reference cutoff on 2026-08-05 in each profile's zone, simulated activation five minutes later, no automatic replacements. Those event dates are synthetic scenario timestamps, not claims of historical human approval or clinical clearance. Initial history includes part of B's designed disruption; it is not selected to force a preferred ranking. Current real execution timestamps are stored separately.

The command reads the original JSON fixtures without modifying them, processes all 90 dates per profile, performs explicit daily review passes, persists both scores including unavailable results, records final review-context revisions, and replays saved examples. It writes `analytics.sqlite` and `validation.json`. No uploaded data, network services or extra packages are required. Output databases are ignored by Git.

The delivered verification run is in `local-data/task004-verified/`. Reported numerical summaries are conditional on the dates with available scores; compare availability and masks before comparing averages. Missing dates are never zero scores.

## Deliberate policy clarification

TASK 004 explicitly changes candidate review to every **seven new valid dates** after activation, rather than seven calendar dates in the prior design addendum. The engine counts distinct accepted source/feature dates; gaps do not count. A candidate proposal never activates a baseline. Detection still uses its fixed seven/28 calendar-date horizons; those are not compressed around gaps. Approved mathematical formulas and other gates remain unchanged, and both approved Markdown documents are preserved.

Scoring references are immutable and expire at an age of 56 elapsed UTC days from their original window end to the earliest feature evaluation start. A valid newer approval can apply only prospectively to whole evaluated blocks. Seven-night regularity and three-day lag evaluation therefore cannot use a newly approved reference retroactively. Review signals remain in append-only history until explicit disposition; origin-to-candidate changes remain visible across promotions.

Per-input hashes also detect changes to records inside an approved reference, including changes that leave its median/MAD numerically unchanged. Such references become unavailable with `reference_inputs_changed`; the system never silently substitutes new training values or an older reference. Build/review a fresh candidate explicitly when correction review is needed rather than waiting for seven new valid dates. Old snapshots and results still replay their original evidence.

## Storage and replay

SQLite tables use an `analytics_` prefix, separate from existing health ORM tables. They store immutable source snapshots/members, algorithm manifests and source-code/dependency archives, anchors, explicit approval/review events, results, normalized components/input links and execution attempts. Foreign keys and append-only update/delete guards are enabled. Score, support, nominal completeness, mask, baseline content version, observation periods, as_of and actual calculation timestamp remain distinct.

All result/reference/member writes are one transaction. A failure rolls them back; a separate failed-run audit entry stores only an exception class, with no health values or exception message. Identical replay keys reuse the same logical result while recording a new execution attempt. Corrections create explicit linked revisions. Raw duplicate variants remain in the immutable snapshot but ambiguous same-ID members cannot be used as normalized evidence links.

`store.replay(calculation_id)` reconstructs inputs, the frozen review book, source selection and as_of, then verifies the explanation/result. Replay requires the archived code/runtime/parameter identity. If a different implementation/runtime is installed, it fails explicitly rather than substituting current math. The original source/dependency bundle remains stored for restoring the correct environment; this project does not execute archived code dynamically or automatically install old dependencies. Preserving results under new algorithm versions does not authorize modifying old rows.

## Known limits

Only synthetic evaluation is released. The three profiles do not validate clinical accuracy, confidence calibration, future sensor comparability or generalization. Steps inadequately represent nonwalking exercise; source-only sleep lacks a device protocol. Cardio recovery remains descriptive with zero composite weight. Historical as-known-then reconstruction is impossible without true ingestion/correction/timezone history; saved synthetic snapshots support retrospective replay only.

The create-only analytics storage schema is not an Alembic migration system. Future live APIs, approvals UI, schema migrations, retention/deletion, access controls, encryption/backup and packaged multi-version runtime restoration need separate work. Python objects are not a security boundary against a caller deliberately modifying internal state, and SQLite triggers are not cryptographic tamper resistance. No real health data should be stored in these evaluation artifacts.
