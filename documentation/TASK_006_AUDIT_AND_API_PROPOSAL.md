# TASK 006 — Initial audit and proposed API contract

Date: 2026-11-08. Status: initial review completed; implementation and dependency installation not started. TASK001–005.2 approval is acknowledged. This document is the pre-change review required by TASK006 sections 2 and 13.

## 1. Environment and repository findings

| Item | Observed state |
| --- | --- |
| Main development location | `C:/Projects/VITALIS`; IDE/Git workspace also exists under the user's OneDrive Documents/GitHub directory |
| Node | v24.21.0, x64 Windows; executable reports LTS codename Krypton |
| npm | 11.19.0 through `npm.cmd`; PowerShell blocks `npm.ps1` under the current execution policy |
| Frontend files | Both project locations contain the reserved directories and `.gitkeep` files only; no `package.json`, lockfile, Next configuration or installed local frontend dependencies |
| Browser tooling | Existing Edge and Chrome executable paths are present; no browser installation is proposed |
| Free space | C: 168,282,099,712 bytes; D: 119,850,717,184 bytes at audit time |
| Backend | FastAPI with `/health` and explicit `VITALIS_ANALYTICS_DB` lifecycle selection; no analytics HTTP routes |
| Database | Schema 2; 542 results, 545 runs, 15 normalized approvals, 1,585 component-approval links |
| Algorithm identities | 541 saved results tagged 0.2.0 and one development smoke result tagged 0.2.1; do not relabel old records |
| Data coverage | Three synthetic profiles, 90 local dates each, 2026-07-01 through 2026-09-28 |
| Database checks | `integrity_check=ok`, `foreign_key_check=[]` |
| Working database SHA-256 | `16e93f8394182e8682a624636e1fe52c473b37dab9fc2c2d006de0f33fb492fe`, matching TASK005.2 |

`npm list -g` reports a missing roaming npm prefix directory; global frontend tooling is not relied on. Project-local installs and `npm.cmd` avoid changing PowerShell policy or requiring global packages. No package was installed, registry download initiated or machine configuration changed during this audit.

Reviewed the product/privacy/testing/architecture/roadmap/data documentation, analytics specification and decisions, implementation guide, approved audit/remediation/release-readiness history, current FastAPI startup, persistence schema and replay checks, source contract shapes, repository inventory and existing frontend directories. Historical specifications retain their original proposed-status wording; the owner's later approvals and remediation decisions govern current behavior.

The repository currently reports its main source directories as untracked in the IDE checkout. Existing files and placeholders will be preserved; no automatic commit/staging or history operation is proposed. All new work must keep the canonical development copy and the IDE checkout consistent without copying live databases into the Git workspace.

## 2. Read boundary and data protection

Create an API-specific repository/service outside `app.analytics` and use operation-scoped connections opened with SQLite URI `mode=ro`, `query_only=ON`, `foreign_keys=ON`, `recursive_triggers=ON`, `busy_timeout=5000`. Close each connection in its operation/thread and use a read transaction for multi-query consistency. Never pass the lifespan-owned connection to sync request handlers.

Do not instantiate `AnalyticsStore` or invoke its schema creation/migration/save/replay path during GET requests. Replay reconstructs and calculates scores; it is a separate audit operation, not an HTTP read implementation. Read persisted score/explanation/component/header representations and validate their agreement without calling score engines. API integrity checks should reject discrepancies with a sanitized error; they do not claim to rerun the full mathematical replay.

Use parameterized queries, schema-2 preflight and explicit synthetic-profile isolation. Permit no public write, baseline approval/cancellation or migration routes. Preserve all database hashes/counts across GET/error/concurrent-request tests. Do not expose snapshots, manifests/source bundles, raw context dictionaries, biological profile fields or filesystem paths. Internal immutable snapshot reads may project only approved measurement/session fields into explicit DTOs.

## 3. Proposed endpoints

All listed routes use the `/api/v1` prefix. Keep the existing `/health` route for compatibility as well.

| GET endpoint | Proposed response |
| --- | --- |
| `/health` | Sanitized API/database readiness; no local paths |
| `/profiles` | Three opaque persisted IDs, scenario labels, timezone, units, synthetic flag and stored date bounds |
| `/profiles/{profile_id}/dashboard` | Explicit selected local date, VITAL/Recovery selections, domain summaries and stored deterministic explanation text |
| `/profiles/{profile_id}/scores` | Date-paginated score entries with all relevant immutable result identities and explicit revision relationships |
| `/profiles/{profile_id}/sleep` | Persisted sleep duration/regularity components plus recorded sessions/stages and units; missing stages remain null |
| `/profiles/{profile_id}/activity` | Recorded steps, energy and workouts; persisted routine-adherence component where available |
| `/profiles/{profile_id}/heart` | SDNN/RHR observations, persisted score components, approved reference metadata and provenance; never RMSSD |
| `/profiles/{profile_id}/history` | Cursor-paginated immutable revisions, including superseded results and original version labels |

Use validated UUID profile IDs; invalid ID/range/cursor returns 422, unknown profile 404, unavailable configured database 503, ambiguous revision selection 409, and persisted representation inconsistency a sanitized integrity error. Engine-unavailable scores remain successful data responses with null values and exact saved reasons, not HTTP errors.

Range queries use inclusive `start_date`/`end_date`, a maximum 366-day span, and page sizes 1–100. Date pagination retains every requested local date. History ordering uses an explicit stable tuple such as date/kind/calculation ID and a validated opaque cursor, never implicit SQLite row order. Bound domain session/measurement lists too.

## 4. Proposed Pydantic DTO families

| DTO | Allowed content |
| --- | --- |
| `ProfileDTO` | ID, Profile A/B/C scenario label, timezone, preferred units, synthetic flag, saved date bounds |
| `ScoreDTO` | Calculation ID, supersedes, kind, algorithm/baseline versions, local date, timezone, epoch, UTC observation interval, calculation time, input as_of, stored availability, nullable value, variant, exact reasons, support and completeness |
| `ComponentDTO` | Name, nullable normalized/raw values, units, reference and reference ID, deviation, exact reason, support, observation interval, persisted effective weight/contribution/lost points and allowlisted provenance |
| `DateEntryDTO` | Requested date, records/selections, and explicit no-persisted-record state when its record list is empty |
| `MeasurementDTO` / `SessionDTO` | Explicitly projected persisted observations/sessions, timestamps, units, synthetic provenance, quality/missingness and data basis |
| Domain DTOs | Date entries, relevant score components, projected observations/sessions and bounded paging metadata |
| `HistoryDTO` | Immutable score records and explicit revision relationships plus next cursor |
| `ErrorDTO` | Stable sanitized code/message/request context without paths, raw health payloads or exception details |

Reuse actual stored explanation contributions; do not recompute them in the frontend. Missing persisted dates use empty date wrappers, not invented score IDs or invented engine reason codes. Score status itself remains the stored available/unavailable status. Support is an operational index, not calibrated confidence.

Source observations can exist even while a baseline/score is unavailable. Domain views must distinguish measurement availability from score availability. Before initialization, component `raw_value` is often null even though an observation exists: expose a separately labeled persisted measurement rather than inventing a component value. Project session fields without fabricating stages or awakenings. Existing fixture daily summaries may be displayed only as explicitly identified descriptive fixture summaries; they must not replace source-selected score components or supply score support/quality gates. No new scores, baselines, trends or health assessments are calculated by GET requests.

## 5. Revision and calendar selection

Preserve 0.2.0 and 0.2.1 exactly. Resolve current selections only through explicit `supersedes` chains within the same profile/kind/local date/epoch; retain all revisions in history. Do not choose by array order, semantic-version sorting or calculation timestamp alone. If multiple independent heads remain, require an explicit calculation/version selection instead of silently merging them. Expose the selection basis to the client.

Dashboard defaults to the latest **persisted local date** and labels it clearly; the newest stored date is September 28, not the machine's November date. An explicit date without records displays an empty state. Charts preserve unavailable/missing dates as gaps and split/identify algorithm series. The frontend handles display only and does not calculate scores or imply cross-variant improvement.

## 6. Frontend proposal

Use Next.js App Router, React, strict TypeScript, Tailwind CSS, Recharts and Lucide. API transport lives in `src/services`, contracts in `src/types`, feature views in `src/features`, shared components in `src/components` and state hooks in `src/hooks`. Proposed routes cover Today, Recovery, Sleep, Activity, Heart, History, AI Coach and Profile. Shared navigation/profile/date controls retain selection across pages. The permanent label is `SYNTHETIC DATA — DEVELOPMENT MODE`.

Graphite/near-black surfaces, restrained green, a consistent editorial type scale, quiet borders and generous spacing form the design system. Use local/system typography and icons; do not load remote fonts, imagery, trackers or telemetry. AI Coach is a clearly marked coming-soon view without generated advice.

Use a local Next proxy/rewrite to the loopback FastAPI backend so browser requests remain same-origin. Bind both servers to loopback and disable Next telemetry in launch commands. No raw input fixtures or database files are bundled into the client.

## 7. Proposed dependency installation — approval required

Runtime packages: Next.js, React/React DOM, Recharts, Lucide React. Development/build packages: TypeScript, React/Node typings, Tailwind CSS and its required build adapter. Test packages: Vitest, Testing Library, jsdom and Playwright for real desktop/mobile viewport checks using an existing local browser.

After owner approval, verify mutually compatible official package versions, pin direct versions, retain `package-lock.json` and install locally with `npm.cmd`. No global Node installation, PowerShell policy change, paid service, Python dependency or browser download is proposed. Downloading npm package artifacts is dependency setup, not uploading application/health data. Do not send synthetic fixtures to package registries or external services.

## 8. Execution and verification gates

1. Report this audit/contract and obtain the explicitly required package-install approval before major implementation.
2. Implement API DTOs, read-only connection/service/router boundary and focused API tests, then run all 208 prior backend tests.
3. Initialize frontend without overwriting placeholders/user files; lock approved dependencies.
4. Implement shared design system, profile/date controls, dashboard, individual pages, charts and responsive navigation.
5. Verify loading/error/empty/unavailable states, all profile boundaries and immutable revision selection; check database hashes/counts around API requests.
6. Run strict TypeScript, frontend unit/integration tests, production build and actual desktop/iPhone-size browser checks. Record actual results only.
7. Create `TASK_006_REPORT.md` and update README, ARCHITECTURE and DEVELOPMENT_ROADMAP. Await owner approval before TASK007.

No API/frontend implementation, installation, schema migration, analytics formula change or historical write has occurred in this initial phase.
