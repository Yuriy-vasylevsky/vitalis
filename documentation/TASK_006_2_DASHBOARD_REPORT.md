# TASK 006.2 — Connected Today Dashboard

Date: 2026-11-08. Implemented and submitted for owner acceptance. TASK006.3 has not started.

## Components and API integration

One responsive Today screen includes the permanent `SYNTHETIC DATA — DEVELOPMENT MODE` label, profile/date selectors, refresh, settings, VITAL ring, Recovery contributions, sleep/stages, SDNN/RHR, descriptive recorded activity, four Recharts histories, deterministic briefing and operational support information. Other destinations open coming-soon dialogs. No additional product pages or AI inference are implemented.

Near-black surfaces, restrained green, local system/Georgia typography, Lucide icons and safe-area-aware bottom navigation form the visual system. No external fonts, images or trackers are loaded. Expanded metadata retains exact API scores and immutable identities; the main display is rounded. A maximum score is explicitly not perfect health or medical clearance.

`src/services/api.ts` centralizes GET requests through the existing same-origin proxy. `src/types/api.generated.ts` is generated from actual FastAPI OpenAPI by `scripts/generate_frontend_contracts.py`, without opening a database. `src/hooks/use-today.ts` owns abortable loading and retry. Only the opaque profile ID is saved in optional localStorage.

Default selection is the profile's latest persisted local date, currently 2026-09-28. Calendar arithmetic avoids timezone shifts and the profile's IANA zone is shown. Revision selection uses explicit API calculation IDs. Algorithm versions have separate series; `connectNulls=false` preserves gaps. Missing scores never become zero or carried-forward values. Ambiguous revisions remain errors. Measurements and score availability are separate; multiple candidate measurements/sessions are conservatively unavailable rather than averaged. Fixture activity summaries are explicitly descriptive. Recovery weights/contributions and briefing text come from saved API fields, without frontend health calculations. Saved explanations can currently be English.

## Executed verification

Actual API responses were captured as test-only JSON by `scripts/capture_dashboard_fixtures.py`. They are not production fallback data. Profile A scenarios: available 2026-08-13, initialization-unavailable 2026-07-01, core-only Recovery 2026-09-05, missing stages 2026-07-04 and missing HRV 2026-08-07.

| Check | Result |
| --- | --- |
| TypeScript | `tsc --noEmit` passed |
| Vitest | 13/13 passed: rendering, actual values, missingness, reduced Recovery, loading, empty history, profile/date calls, persistence and revision/null rules |
| Next production build | Compilation, type checking and static generation passed |
| Installed Edge | 6/6 Playwright tests passed: actual API/all profiles, dates, reload persistence, exact rounded values, missing/core-only states, settings, component expansion, chart tooltip/table, error/retry and labeling |
| Responsive layout | 1440x1000 and 390x844 projects; additional 375x932, 430x932 and 768x932 overflow checks passed |
| Backend | 265/265 passed in 54.04 seconds |
| Read-only HTTP | 27 checks passed; four database hashes and 21 analytics modules unchanged |
| SQLite | Schema 2; 542 results, 545 runs, 15 approvals, 1,585 component links; integrity `ok`, no FK violations |
| LAN launcher | Both scripts parsed; actual start/readiness, LAN API proxy and owned-process stop passed on 192.168.1.101 |

No external-host requests were recorded during the exercised browser flows; this is not a universal network-security proof. No dependency or browser installation occurred.

An initial browser run found a genuine repeated-selection loading bug, corrected by retaining state when the same profile/date is chosen again. Windows executable paths, Node JSON loading and an error selector distinct from Next's announcer also required test setup corrections. The broad concurrent HTTP probe passed once (27 checks), but two other executions ended with Windows connection resets while reading bulk profile endpoints, including the final repeat. The cause is unresolved; neither universal API concurrency reliability nor production load readiness is claimed. Actual dashboard browser flows passed. No backend code was changed to hide the bulk-read issue. Cosmetic FORCE_COLOR/NO_COLOR warnings remain visible in browser logs.

Evidence: [Playwright log](task0062-dashboard/playwright-final.txt), [desktop screenshot](task0062-dashboard/desktop.png), [iPhone viewport screenshot](task0062-dashboard/iphone.png), successful HTTP results under `task0062-dashboard/read-integrity-retry/`, and the independent final read-only hash/count check `task0062-dashboard/final-preservation.json`. The latter is produced by `scripts/verify_task0062_preservation.py` without network calls. Both screenshots were opened for visual inspection. Full-page captures show fixed navigation at its initial viewport position.

## Database protection

No API/analytics code, Python dependency, SQLite schema or historical row was changed. No frontend module opens SQLite. All paths below are relative to `C:\Projects\VITALIS`.

| File | Unchanged SHA-256 |
| --- | --- |
| `local-data/development/analytics.sqlite` | `16e93f8394182e8682a624636e1fe52c473b37dab9fc2c2d006de0f33fb492fe` |
| `local-data/task004-verified/analytics.sqlite` | `4b730f50872571abedb2748e7cfc4f6acfb30318a81b1c5b95977867b515d67a` |
| `local-data/historical-backups/task0052/analytics-legacy.sqlite` | `4b730f50872571abedb2748e7cfc4f6acfb30318a81b1c5b95977867b515d67a` |
| `documentation/task0051-remediation/evidence-run1/migrated-original.sqlite` | `7c65ea5d230597d0eb2b065cf1a0ce3010bc5604efcc677916da829c8060f8c3` |

## iPhone testing instructions

From `C:\Projects\VITALIS`, run `./scripts/start-iphone-test.ps1 -LanAddress 192.168.1.101`, substituting the PC's current private IPv4 address. With exactly one candidate, the argument is optional. If scripts are blocked, use a one-process invocation without changing stored machine/user policy:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./scripts/start-iphone-test.ps1 -LanAddress 192.168.1.101
```

Connect iPhone to the same trusted private Wi-Fi. Wait for READY and open the printed `http://<address>:3000` in Safari. Stop with:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./scripts/stop-iphone-test.ps1
```

The launcher validates an assigned RFC1918 IPv4 address, refuses occupied ports, and uses the existing venv and `npm.cmd`. Actual bindings were verified: frontend `192.168.1.101:3000`, backend `127.0.0.1:8000`. The frontend proxy successfully returned API profiles through the LAN address. Hidden process trees are recorded under ignored `local-data/iphone-test`; stop checks process creation time before termination. No unknown process is stopped. No firewall/global execution-policy/router change is made. SQLite is outside frontend/public and the API remains read-only.

If unreachable, check current IP, Wi-Fi/subnet, VPN routing, Windows private-network rules and guest/client isolation. Inspect local launcher logs. The script does not change firewall rules. Do not use public Wi-Fi, tunnels or router port forwarding; this unauthenticated development interface is only for a trusted local network.

## Known limitations and acceptance

Physical iPhone/Safari, real hardware safe areas and access from a second device were not available. Edge mobile emulation and PC-to-LAN checks passed; Safari certification is not claimed. Existing scientific/clinical and synthetic-data limitations remain. No baseline writes, other pages, AI, authentication, subscriptions or HealthKit were added. Review-scan optimization remains deferred.

Submitted for owner acceptance. TASK006.3 requires separate approval.
