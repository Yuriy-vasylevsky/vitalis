# TASK 006.3 — iPhone validation and API reliability

Date: 2026-11-08. TASK006.2 is owner-approved. Physical iPhone results are **not performed / awaiting owner**. No HealthKit, AI, new product pages, analytics formula, historical record or database schema change is authorized by this report.

## Investigation method

`scripts/probe_task0063.py` launches an isolated Uvicorn process or targets an explicit existing local server, synchronizes concurrent workers and records every request's status, Content-Length, received bytes, elapsed time and exception. Workloads repeat `/profiles` and each profile's `/dashboard`; bulk workloads include scores, sleep, activity, heart and history. No failed request is retried. Readiness polling is separate from measured requests. JSON parsing and exact declared length checks are required for success; a 200 access-log line alone is insufficient. Runs use the existing venv and synthetic history only.

The diagnostic ASGI fixture in `scripts/task0063_transport_fixture.py` returns constant JSON padding without FastAPI, SQLite or health records. A standard-library HTTP-server control also removes Uvicorn. This is transport test data, never a fabricated measurement or dashboard fallback.

## Findings and correction boundary

The original probe used urllib, which sends `Connection: close`. A reproduced history request received HTTP 200 and Content-Length 134694 but failed during body reading with WinError 10054 while its server remained alive. Large constant responses also fail outside VITALIS. Both Windows Proactor and Selector loops reproduce the failure; selector substitution is not a correction. Chunking and a diagnostic half-close experiment did not eliminate it. These experiments remain test-only and are not installed in application startup.

The verified trigger is the combination of a large response and server-initiated connection closure on this Windows HTTP stack. The exact kernel/driver mechanism is **unresolved**: no packet-level proof identifies a particular Windows component, security product or CPython defect. Read-only `pktmon status` and `pktmon filter list` both returned access denied; the current Windows token is medium integrity without an elevated administrator token. No capture/filter/network-policy change was attempted. This report does not mislabel a narrowed reproduction as a proven low-level root cause. No failure is attributed to SQLite or score logic without evidence.

The probe correction in `scripts/local_http_probe.py` uses one explicit HTTPConnection, asks for keep-alive, reads and validates the complete response and then closes it on the client. It does not retry or suppress errors. `verify_task0061.py` now uses this helper. This removes the problematic forced server-close behavior from that audit client; it is **not** a fix or guarantee for arbitrary Connection: close clients. The original failing mode remains available in the new probe and its failure evidence is retained. API routes, DTOs, SQL/read lifecycle and HTTP contracts are unchanged.

FastAPI lifespan opens and closes only a read-only readiness handle. Sync GET operations independently open URI `mode=ro`, set query_only, begin a consistent read transaction, and rollback/close in finally on the same thread. No handler shares the lifespan connection; no GET instantiates the writer or replay engine. Uvicorn is a single local process without reload/workers. Next forwards only `/api/v1/*` to loopback port 8000. The database is outside frontend/public.

## API concurrency results

Measured on Windows with Python 3.13.17, Uvicorn 0.54.0 and FastAPI 0.162.1. The selected default HTTP implementation is h11. One worker represents a sequential user issuing repeated requests; workers start together. Keep-alive here means a new connection per request which the client closes after a full read, not a pooled persistent session. Timings are diagnostic wall time, not isolated throughput/latency guarantees: some diagnostic/UI verification processes overlapped on the same PC.

| Clients | Profile/dashboard, original close: failures / requests | Profile/dashboard, client-owned close: failures / requests | Bulk, original close: failures / requests | Bulk, client-owned close: failures / requests | Bulk client-owned-close elapsed |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 0 / 4 | 0 / 6 | 1 / 10 | 0 / 15 | 4.924 s |
| 5 | 0 / 20 | 0 / 30 | 2 / 50 | 0 / 75 | 27.089 s |
| 10 | 0 / 40 | 0 / 60 | 5 / 100 | 0 / 150 | 63.639 s |
| 20 | 0 / 80 | 0 / 120 | 19 / 200 | 0 / 300 | 137.776 s |

The original mode used two repetitions per client; the corrected mode used three, with all three profiles rotating. All 27 failures among the original 504 requests were recorded; the client-owned-close matrix completed 756/756 requests. Bulk cost grows substantially under concurrency and has no product SLA. JSON/length verification is required for each counted success. Original failures remain reproducible and are not reclassified as passes.

Controls used a constant 262,158-byte JSON body. Failed / attempted: default Uvicorn 28/200; Selector 35/200; bounded server chunks 8/200; diagnostic half-close 42/200; bounded client reads 37/200; a separate http.client close-header run 18/100; standard-library HTTP server 45/100. The same default Uvicorn fixture with client-owned close completed 200/200. These are bounded reproductions, not estimates of a universal error rate. No experimental server variant is used by the application.

Through the actual Next LAN proxy, 1/5/10/20 clients completed respectively 6/30/60/120 profile/dashboard requests: **216/216**, zero failures. The corrected broad historical verifier also completed **27/27** checks. Evidence: `task0063-validation/api-matrix-close/results.json`, `api-matrix-keepalive/results.json`, diagnostic `fixture-*/results.json`, `lan-verified/proxy-load/results.json` and `corrected-probe/verification.json`. The probe records all individual exceptions, byte lengths and server logs without retries.

Reproduce from the repository root with the existing project venv; choose new output directories:

```powershell
backend/.venv/Scripts/python.exe scripts/probe_task0063.py --output documentation/task0063-validation/my-close --rounds 2
backend/.venv/Scripts/python.exe scripts/probe_task0063.py --output documentation/task0063-validation/my-keepalive --transport keep-alive --rounds 3
backend/.venv/Scripts/python.exe scripts/probe_task0063.py --output documentation/task0063-validation/my-fixture --fixture --clients 20 --rounds 10 --workloads bulk
```

Only literal loopback/private-LAN HTTP origins are permitted by the runner; no public load target is authorized.

## Regression and development verification

- All **273 backend tests passed** in 64.43 seconds: the original 265 plus eight probe regressions. New tests require the explicit header, reading before client close, failure propagation/no retry, truncated-body rejection, retained non-200 status and rejection of non-loopback targets.
- TypeScript, **13/13 Vitest tests**, and Next production build passed with existing dependencies.
- **10/10 installed Edge tests passed** in 40.5 seconds, including 390x844 portrait, 844x390 landscape, 430x932 and 375x812 sizes, actual API date/profile flows, touch settings activation, scrolling, modal scroll lock, loading without old scores and raw-file-path rejection. This remains Chromium emulation, not Safari.
- Database paths `analytics.sqlite`, `local-data/development/analytics.sqlite`, `.env` and `backend/.env` returned 404 through Next and no SQLite file header. The established dashboard browser check recorded no external-host request. No external health-data transmission feature was added.
- Final preservation checks confirm four unchanged SHA-256 hashes, schema 2, 542 results, 545 runs, 15 approvals, 1,585 component links, integrity `ok`, no foreign-key violations and 21 unchanged analytics modules. See `task0063-validation/summary.json`; original API implementation/DTO files were not edited.

The final LAN verifier observed only `192.168.1.101:3000` for Next and `127.0.0.1:8000` for FastAPI. After stopping, neither port had a listener. The launcher now includes proxied `/api/v1/health` in readiness and fails rather than suppressing errors when querying occupied ports.

The automated LAN wrapper initially hung while capturing a detached launcher's inherited output pipe. A later wrapper revision also encountered a null process exit code. Both failed attempts are retained under `lan/` and `lan-final/`; neither is a pass. The wrapper now redirects child output to dedicated files, retains its process handle before waiting and checks actual bindings/proxy responses. The final `lan-verified/verification.json` records exit 0 and empty listeners after stop. This correction is in the test wrapper, not an invented API reliability fix.

Logs and screenshots are under `task0063-validation/`: `pytest.txt`, `typecheck.txt`, `vitest.txt`, `build.txt`, `playwright.txt`, `desktop.png`, `iphone.png`. The iPhone-size image was opened for visual inspection. Earlier TASK006.2 screenshots were preserved separately. The only change to its screenshot test is a configurable output directory to preserve prior evidence.

## Safari preparation

Next viewport metadata now declares device width, initial scale 1 and viewport-fit cover. Top and horizontal insets complement the existing safe-area-aware bottom navigation; input/select font size is at least 16px on mobile and main touch targets are at least 44px. No zoom-disabling maximum-scale or user-scalable restriction is introduced. Native date/profile controls remain native. Missing values remain gaps, separate algorithm series and null cards; loading removes old data and errors offer a deliberate user retry.

Edge viewport emulation can inspect sizing, rotation, overflow, dialogs, charts and network behavior. It cannot prove Safari rendering, notch/home-indicator insets, native picker behavior, dynamic toolbar scrolling, VoiceOver or physical touch behavior. No WebKit browser or additional package was installed.

## Owner's physical iPhone protocol

Record before testing: iPhone model **___**, iOS version **___**, Safari version **___**, PC private IPv4 **___**, Wi-Fi network **___**, test date/time **___**, tester **___**. Do not enter or upload personal health data; all profiles remain synthetic.

1. Connect PC and iPhone to the same trusted private Wi-Fi. Avoid guest/client-isolated networks, public Wi-Fi and VPN routes that prevent local access. Do not create tunnels or router port forwarding.
2. On the PC, open PowerShell in `C:\Projects\VITALIS`. Run `Get-NetIPAddress -AddressFamily IPv4` and select the active Wi-Fi private IPv4 address. Do not use a 169.254 address, public address or 0.0.0.0.
3. Start with the actual assigned address, for example:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./scripts/start-iphone-test.ps1 -LanAddress 192.168.1.101
   ```

   This is a child-process option, not a stored machine/user policy change. Direct `./scripts/start-iphone-test.ps1` also works where script execution is already permitted. The launcher rejects occupied ports, validates the address and waits for frontend, backend and proxied API readiness. Wait for READY. It changes no firewall rule.
4. First open the printed address on the PC. Then type the same `http://<PC-IP>:3000` URL explicitly in Safari on iPhone. Do not use localhost on iPhone. Check `/api/v1/health` at the same frontend address if diagnosing proxy access.
5. Complete the physical checklist below, noting screenshot references and expected versus actual behavior for failures. Share only synthetic interface evidence.
6. Stop using:

   ```powershell
   powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./scripts/stop-iphone-test.ps1
   ```

   Reopening the URL should fail after a reload. The stop script targets only recorded process IDs with matching creation times. It never deletes databases. If PID identity changed, it refuses to stop an unrelated process.

| Physical Safari check | Expected | Owner result / evidence |
| --- | --- | --- |
| Initial load | Permanent synthetic label; latest stored date 2026-09-28, not today's date | NOT RUN |
| Profile A/B/C | All load actual API data; reload retains selected ID | NOT RUN |
| Local date/timezone | Profile zone shown; chosen calendar date does not shift | NOT RUN |
| Date picker | Native picker usable; previous/next respect available bounds | NOT RUN |
| Available day | A 2026-08-13 shows stored score; metadata exposes exact value/version | NOT RUN |
| Initialization day | A 2026-07-01 shows unavailable with reasons, not 0/previous score | NOT RUN |
| Reduced Recovery | A 2026-09-05 clearly labels four-component variant | NOT RUN |
| Missing stages / HRV | A 2026-07-04 / 2026-08-07 preserve unknowns | NOT RUN |
| Portrait / landscape | No horizontal overflow, clipped controls or covered content | NOT RUN |
| Notch / home indicator | Header and bottom navigation remain inside safe areas | NOT RUN |
| Safari toolbars / scroll | Expand/collapse browser chrome and scroll full page without jumps or blocked content | NOT RUN |
| Touch controls | Comfortable targets, no accidental activation or focus zoom | NOT RUN |
| Charts | Four render; units/versions clear; touch tooltip or expandable table usable | NOT RUN |
| Components / settings | Expand/collapse and dialog close work; background does not scroll while dialog is open | NOT RUN |
| Loading | Refresh/date switch never displays an old score as the new day's value | NOT RUN |
| Offline/error | Briefly disable iPhone Wi-Fi, refresh, observe error; restore Wi-Fi and explicitly retry | NOT RUN |
| Background/resume | Return from another app/tab; controls and refresh still work | NOT RUN |
| Pinch zoom / accessibility | Zoom remains enabled; labels and order remain usable | NOT RUN |
| Shutdown | PC stop completes; fresh reload cannot reach either owned server | NOT RUN |

If inaccessible, inspect ignored `local-data/iphone-test` logs; confirm the current IP, Wi-Fi isolation, VPN and Windows private-network firewall configuration. No blanket public firewall exception is recommended. Firewall/router configuration and a real device remain the owner's responsibility.

## Network safety scope and limitations

The intended deployment is one private LAN interface for Next and loopback for FastAPI. This is an unauthenticated local development interface, not a public deployment. Application/launcher checks cannot prove router port-forwarding rules, absence of LAN peers, independent host malware or every Windows firewall policy. Tests must verify actual listening addresses and file non-exposure; they must not claim an administrator-proof or internet-wide security audit. No external health upload, telemetry integration, AI call or authentication deployment is introduced.

## Final assessment

**PASS for physical-test preparation and the exercised client-owned-close flows. Qualified API reliability only:** a low-level Windows server-close failure remains reproducible, so unconditional reliability acceptance is not recommended. Elevated, narrowly scoped loopback packet/OS diagnostics are required to investigate the remaining mechanism; this session could not access PktMon. Keep-alive probe success must not be called universal transport reliability or a corrected Windows stack.

Physical Safari acceptance remains pending the owner's checklist. No clinical validation is claimed. Any next implementation phase or additional dashboard pages require separate owner approval.
