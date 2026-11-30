# VITALIS

## Signature dashboard (TASK006.4)

The Today screen now uses the owner-approved hybrid glass sphere, internal light and external particle halo. Color follows the saved VITAL Score, including muted red at low values; it is not a physiological energy measurement or medical warning. Missing scores use neutral glass. See [redesign report and screenshots](documentation/TASK_006_4_REDESIGN_REPORT.md). Physical Safari and owner visual acceptance remain pending.

## Physical iPhone preparation (TASK006.3)

See [validation, concurrency evidence and owner's Safari checklist](documentation/TASK_006_3_IPHONE_VALIDATION.md). LAN startup now checks the proxied API as well as the frontend/backend. Physical iPhone testing remains pending. Large server-closed responses still reproduce a Windows transport failure; the corrected local audit client closes only after a complete response and does not retry. This is not an unconditional API reliability release.

## Today Dashboard (TASK006.2)

The connected Today interface is ready for owner review. It reads only persisted local API data, supports all three synthetic profiles and historical dates, and preserves missing values and algorithm revisions. See [dashboard verification and iPhone instructions](documentation/TASK_006_2_DASHBOARD_REPORT.md).

From `C:\Projects\VITALIS`, start the backend with `scripts/start-development.ps1`, then run `npm.cmd run dev` in `frontend`. Open `http://127.0.0.1:3000`. Stop both terminal processes with Ctrl+C.

For trusted private Wi-Fi testing, use `scripts/start-iphone-test.ps1 -LanAddress <PC-private-IP>` and the matching stop script. The report explains one-process invocation where Windows blocks scripts; no global policy or firewall change is needed by the launcher. Physical iPhone/Safari testing still requires the owner's device.

Premium AI-assisted health and wellness tracking for a future iPhone and Apple Watch application.

## Current stage

Tasks 001-004 establish a Windows-first foundation, validated data contracts, three reproducible fictional health datasets, and a deterministic local analytics core. This repository is not a finished application or a medical device. Native Apple work is deferred until macOS is available. No paid services are required.

## Local development

Use Python 3.13, Node.js 24 LTS, npm, and Git. Docker is optional and unused initially. In PowerShell use `npm.cmd` when script execution is restricted.

```powershell
python -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements.txt
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Check `http://127.0.0.1:8000/health`. Virtual environment activation is unnecessary. Backend runtime dependencies, including transitive packages, are pinned in `backend/requirements.txt` from the verified Windows Python 3.13 environment. This snapshot does not include artifact hashes or guarantee identical resolution on other platforms. The frontend directories are reserved; Next.js initialization is a later step, so there is no frontend launch command yet.

The prepared working copy is `C:\Projects\VITALIS`. The original OneDrive repository was preserved. Open the prepared copy in VS Code for future work; do not develop in both copies independently. Restart the terminal after Python installation to refresh PATH. If `python` still resolves to a Store alias, use `%LOCALAPPDATA%\Programs\Python\Python313\python.exe` or the existing backend virtual environment executable.

## Repository guide

- `backend/`: API foundation, analytics boundary, and future persistence.
- `frontend/`: reserved Next.js source directories.
- `documentation/`: architecture, requirements, roadmap, data dictionary, testing, security, and environment audit.
- `test-data/`: synthetic fixtures only.
- `scripts/`: local verification tools.

See [architecture](documentation/ARCHITECTURE.md), [roadmap](documentation/DEVELOPMENT_ROADMAP.md), and [testing](documentation/TESTING.md). Never commit credentials, personal health records, or local databases.

## Data architecture and synthetic fixtures

Eight Pydantic entity schemas and typed SQLAlchemy mappings cover profiles, measurements, sleep, workouts, daily summaries, baselines, lifestyle logs, and insight contracts. The analytics core adds explicitly approved personal references, deterministic domain analyses, Recovery/VITAL, and separate SQLite result history. AI is not implemented. See the complete [data dictionary](documentation/DATA_DICTIONARY.md) and [analytics implementation guide](documentation/ANALYTICS_IMPLEMENTATION.md).

`test-data/synthetic/` contains six JSON files per profile and metadata.json. Default seed: 20261107; 90 local calendar dates per profile from 2026-07-01 through 2026-09-28. A: stable routine; B: sleep disruption; C: high activity. These are fictional scenarios, not diagnoses. Source and device labels explicitly identify synthetic data. No real personal information, Apple Health connection, or external dataset upload is used.

Install the test dependencies and run the full backend suite from the repository root:

```powershell
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements-dev.txt
backend/.venv/Scripts/python.exe -m pytest -c backend/pytest.ini backend/tests -q
```

To reproduce fixtures without overwriting existing files, generate into a new directory:

```powershell
Set-Location backend
.venv/Scripts/python.exe -m app.services.synthetic --output ../local-data/synthetic-review --seed 20261107 --start 2026-07-01 --days 90
```

The command refuses an existing output path. UTC storage, local-day boundaries, missingness, units, and summary definitions are documented in the data dictionary. The exported daily summaries remain the original fixture aggregates; the analytics core separately applies approved source, baseline and missing-data gates. AI and frontend are not implemented. TASK 005.1 remediation awaits owner acceptance; TASK 006 has not started.

## Run the synthetic analytics evaluation

From the repository root:

```powershell
Set-Location backend
.venv/Scripts/python.exe -m app.analytics.validation --output ../local-data/my-analytics-run --approve-synthetic-config
```

Use a new output directory. The explicit flag selects a declared fictional initial-baseline approval configuration; baselines never activate or replace themselves in normal calculations. Outputs include a local SQLite history and JSON validation report, including unavailable scores. A score of 100 describes the absence of selected personal-relative penalties, not medical health. See [TASK 004 results](documentation/TASK_004_REPORT.md) for actual counts, tests and limitations.

## Reliability remediation and historical databases

Algorithm `vitalis-relative-wellness-0.2.1` preserves the approved mathematics and adds episode re-arming, source-scoped quarantine, monotonic activation schedules, audited cancellation and stronger SQLite/replay integrity. See [TASK 005.1 remediation](documentation/TASK_005_1_REMEDIATION_REPORT.md).

New databases use analytics schema 2. Legacy files require explicit `AnalyticsStore(copied_path, migrate=True)`; ordinary opening refuses automatic migration. Review migration on a disposable copy first. The original TASK004 database remains unchanged. New approvals use `analytics_approval_ledger`; `analytics_approvals` is retained as legacy history. A cancellation becomes durable when its review book is saved in the result transaction.

To repeat the synthetic audit and migrate only a new copied database:

```powershell
backend/.venv/Scripts/python.exe scripts/validate_task0051.py --output documentation/task0051-remediation/my-review
```

Use a new output path. The script requires the original local TASK004 artifacts and the unchanged TASK005 audit scripts. Legacy replay compatibility is limited to the explicitly audited archive hash, matching parameters/runtime and complete persisted-result reconciliation; it does not install or execute arbitrary archived runtimes.

## Accepted migration and local API startup

TASK005.1 is owner-approved. TASK005.2 locations, hashes, migration acceptance and the proposed frontend contract are documented in [release readiness](documentation/TASK_005_2_RELEASE_READINESS.md).

The development database is `local-data/development/analytics.sqlite`; the original TASK004 history and a separate historical backup are read-only. Start the local API with its explicit schema-2 connection:

```powershell
./scripts/start-development.ps1
```

The launcher uses the existing venv, binds to `127.0.0.1:8000`, and temporarily sets `VITALIS_ANALYTICS_DB` for its child process. The lifespan refuses a missing, legacy or incomplete database and never performs migration. `/health` is the only API endpoint; analytics transport and frontend implementation still require a separate task. Direct application startup without `VITALIS_ANALYTICS_DB` retains the optional database-free foundation mode, so `/health` alone in that mode does not establish database readiness.

## TASK006.1: persisted read-only API

The approved API implementation now provides `/api/v1/health`, `/api/v1/profiles` and profile-scoped `dashboard`, `scores`, `sleep`, `activity`, `heart`, `history` GET routes. The earlier foundation descriptions above record their historical task scope. `/health` remains backward compatible. See [API report and examples](documentation/TASK_006_1_API_REPORT.md), the local `/docs` reference and `/openapi.json` for the current contract.

Every operation owns a read-only/query-only SQLite connection. Startup uses a read-only readiness handle, so it initializes no writer or schema. API reads never calculate/replay/save scores or mutate approvals. Versions and revisions remain explicit; missing values remain null. The launcher now disables access logs.

Direct startup when PowerShell script execution is restricted:

```powershell
$env:VITALIS_ANALYTICS_DB = 'C:\Projects\VITALIS\local-data\development\analytics.sqlite'
backend/.venv/Scripts/python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --lifespan on --no-access-log
```

Frontend packages/tooling were installed and verified only in `C:\Projects\VITALIS\frontend`; see [exact versions and checks](documentation/TASK_006_DEPENDENCIES.md). No product dashboard is implemented yet. TASK006.1 awaits owner acceptance before the single Today Dashboard phase; parent TASK006 is not complete.




