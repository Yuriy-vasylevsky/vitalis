# Architecture

## Current interface: TASK006.2

The Today Dashboard uses an OpenAPI-generated TypeScript contract, centralized same-origin GET client and abortable profile/date hook. Cards and Recharts project stored values only; explicit server revision IDs choose records and nulls remain gaps. Test fixtures are actual API captures and are never production fallback data. Other pages are coming-soon dialogs. Optional localStorage holds only the selected opaque profile ID.

Default local servers bind loopback. The explicit iPhone launcher binds Next only to one assigned private IPv4 interface; FastAPI remains loopback behind the existing Next proxy. No SQLite file is served. Details and validation limits are in TASK_006_2_DASHBOARD_REPORT.md. Earlier sections retain their historical task scope.

## Boundaries

The initial system is a local modular monolith: FastAPI backend, future Next.js web prototype, SQLite persistence through SQLAlchemy. PostgreSQL is deferred. Task 002 adds typed schema/storage models and synthetic JSON datasets. Only the Task 001 health endpoint is exposed; no health-data API or persistent database is created.

`api` owns HTTP routing; `core` owns configuration; `models` owns persistence mappings; `schemas` owns validation; `services` coordinates use cases; `database` owns sessions and migrations; `analytics` owns deterministic calculations; `ai` owns optional model adapters.

Analytics must operate without an AI model, network, or provider credentials. Future AI explanations consume explicit analytics outputs through a narrow interface. Personal health data must never be transmitted to external services.

The frontend uses Next.js, React, TypeScript, Tailwind CSS, and Recharts when implemented. Its `features` directory groups product capabilities; shared UI belongs in `components`; API access belongs in `services`.

## Apple boundary

The browser does not implement HealthKit. Initial inputs are labeled synthetic fixtures. Future SwiftUI and HealthKit code requires macOS and will use an explicit, permission-aware integration boundary. Browser data is never represented as real Apple Watch measurements.

## Structure decisions

The requested directory structure is preserved. README and CHANGELOG live at the root; the other six requested documents live in `documentation`. Added `requirements-dev.txt` separates test tooling, `__init__.py` identifies backend packages, and `.gitkeep` preserves empty directories. Frontend configuration is deferred until frontend initialization. A health endpoint is the only API behavior in this foundation.

## Reproducibility

Use isolated backend environments and a future npm lockfile. Runtime Python dependencies, including transitives, are recorded in requirements.txt. Task 002 adds pinned tzdata for IANA timezone validation on Windows. Test dependencies and their installed transitives are pinned separately in requirements-dev.txt. The snapshot is verified on Windows with Python 3.13, without package artifact hashes; portability and production hardening remain future work.

## Task 002 data boundary

`schemas/health.py` is the canonical domain contract for UserProfile, HealthMetric, SleepSession, WorkoutSession, DailySummary, PersonalBaseline, LifestyleLog, and AIInsight. Field and cross-field validators implement unit, timestamp, missingness, provenance, and duration rules. [Pydantic validators](https://docs.pydantic.dev/latest/concepts/validators/) provide the validation mechanism.

`models/health.py` provides typed SQLAlchemy tables. Each entity has a primary key and explicit columns; all children reference user_profiles. Insight-to-metric membership uses insight_metric_links rather than an unvalidated evidence blob. Optional profile biology stays nullable. UTCDateTime normalizes aware inputs, stores naive UTC for SQLite, and restores aware UTC on reads, following the [SQLAlchemy UTC storage pattern](https://docs.sqlalchemy.org/en/20/core/custom_types.html#store-timezone-aware-timestamps-as-timezone-naive-utc).

`database/local.py` creates SQLite engines only when explicitly called and enables foreign keys. `database/mapping.py` validates schemas again and maps them to rows with unique semantic deduplication hashes. `services/data_integrity.py` performs batch duplicate, profile, and insight evidence checks. Run this batch check before mapping a complete ingestion batch. Cross-user insight ownership and all scalar domain rules are application validation rules; raw SQL/ORM writers are not a supported validated ingestion boundary.

No migrations, CRUD API, background jobs, sensor adapter, or production import pipeline are implemented. Storage is exercised only with disposable in-memory SQLite in tests. A future persistent write service must preserve these invariants against existing database state, define update/versioning behavior and handle overlapping provider records.

## Fixture generation

`services/synthetic.py` generates independent fictional profiles from a fixed per-profile random seed, fixed dates, deterministic UUID5 IDs, and pinned timezone data. It uses only local computation. The default range is 90 local dates beginning 2026-07-01. All values and metadata identify the source as synthetic, including device labels.

Fixture-only daily summaries reconcile exported observations. They are not the full analytics engine: no baseline computation, Recovery Score, diagnosis, or AI is implemented. PersonalBaseline and AIInsight are contract/storage definitions only. Missingness is encoded as absent events, explicit null-valued metrics, and partial sleep details without imputation. Different observation frequencies are preserved.

Calendar-day totals use explicit half-open local-midnight intervals converted to UTC; daylight-saving days may have 23 or 25 hours. Sleep belongs to its local wake date. Samples use measurement date, workouts use start date. See DATA_DICTIONARY for summary formulas and the difference between observed zero and unknown values.

The generator refuses an existing output directory. Regeneration must use a new destination and comparison; no overwrite/delete option exists. Data-file hashes are in metadata.json, and test-data/.gitattributes preserves LF JSON bytes across Git checkouts. Reproducibility is scoped to the generator version, Python 3.13 environment and timezone rules; no current time or real personal health input is read.

## Review decisions closed and deferred

Task 001 did not define the twelve canonical metric units, nullable duration rules, evidence relationships, time boundaries, duplicate keys, or completeness denominator. Task 002 defines these in DATA_DICTIONARY and tests them. Clinical thresholds, calibration of confidence, baseline estimators, multi-source reconciliation, timezone-change history, retention, and persistent migrations remain deferred. Preferred units affect future display, not canonical stored values.

## Current boundary: TASK006.1 read-only transport

The earlier sections retain the foundation history. TASK004–005.2 subsequently delivered and verified the deterministic engine, immutable schema-2 analytics history and a separate development database. TASK006.1 exposes that existing data through `app/api/read_routes.py`, explicit DTOs in `app/api/contracts.py`, and the operation-scoped repository in `app/services/analytics_read.py`.

Connections use URI `mode=ro`, query-only, foreign keys, recursive triggers and a five-second busy timeout. A connection is opened, used and closed in the same operation/thread; no handler receives the lifespan-owned connection. Startup also uses only a read-only readiness handle, retaining the existing lifecycle attribute for compatibility. HTTP reads never invoke score engines, replay, approvals, migrations or writer initialization.

The repository validates retained identities/representations and projects allowlisted fields. It does not compute new scores or clinical interpretations. Supersedes chains control selection; independent heads remain explicitly ambiguous. Frozen local-date/zone/epoch/as_of context is distinct from execution time. Domain measurements can remain visible when scoring baselines are unavailable, and fixture summaries have an explicit descriptive basis.

API DTOs intentionally live outside `app/schemas` and `app/analytics`: those directories participate in archived algorithm source-bundle identity. Adding HTTP-only contracts there would unnecessarily invalidate stored version identities. Their original files remain unchanged.

`/docs` is self-contained and `/openapi.json` exposes the machine-readable contract; no remote documentation assets or telemetry are loaded. The frontend remains only the approved Next/TypeScript/Tailwind tooling scaffold. A single connected Today Dashboard is the next owner-approved phase, not part of the API implementation. Details and executed verification are in TASK_006_1_API_REPORT.md.
