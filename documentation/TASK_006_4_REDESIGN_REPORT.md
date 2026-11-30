# TASK 006.4 — Signature Energy Sphere redesign

Date: 2026-11-08. Submitted for owner visual acceptance. Frontend-only implementation; no next phase started.

## Approved direction and composition

The owner's HYBRID direction and supplied glass-sphere image guide this implementation: a translucent layered sphere, neutral reflections, moving internal luminous streams/particles and an external floating particle halo. Neither glass nor particles stand alone for an available score. The later owner instruction adds a muted red palette at low values.

The dense dashboard grid is replaced by a centered composition: small wordmark/greeting, profile/date controls, the sphere, VITAL Score, compact Recovery, one 7/28-day VITAL trend and a short support explanation. Navigation has only Today, History and Profile. History remains a clearly labeled placeholder; Profile opens existing synthetic-profile information. Sleep/heart/activity cards and briefing are removed from the main presentation. Their source DTOs/backend and old card components remain intact. Deterministic explanations and immutable revision/version details remain available in expanded score/Recovery information.

The color system uses #080B09, dark graphite, warm white, neutral grey and restrained green. One local sans-serif family replaces the prior serif mixture. Next development indicators are disabled. No LAN/debug banner is rendered. The exact synthetic disclosure remains accessible as a discreet footer indicator; it is not removed.

## Components and motion

- `EnergySphere`: reusable decorative glass/particle composition receiving only the persisted nullable score. Static deterministic point positions prevent random hydration differences.
- `SignatureVital` / `SignatureRecovery`: accurate available/unavailable presentation and collapsed contribution details. A valid zero is distinct from unavailable null.
- `signature-dashboard.tsx`: composition, native selectors, refresh, explicit API revision selection, loading/error/retry, compact history and navigation.
- `signature.css`: local design system, layered glass reflections and safe-area-aware responsive layout.

Glass is a CSS/SVG approximation of the reference's reflective aesthetic, not a physically simulated optical material or exact photographic replica. SVG streams and 84 points (48 internal, 36 external, each with a small core and soft surrounding disc) move as groups. Seven slow transform animations handle breathing, stream sway, three interior groups and two opposing halo orbits. No individual-point JavaScript simulation, requestAnimationFrame loop, WebGL dependency, video, animated blur/filter or external asset is used.

IntersectionObserver pauses motion off-screen; document visibility pauses it in background tabs. Missing scores disable motion and colored light. `prefers-reduced-motion` stops all decorative animation without hiding the score or glass. Soft reflections remain neutral while the internal light and halo share the score-responsive palette.

## Color and health semantics

No Energy Score or physiological energy model is created. The central number remains the exact selected VITAL Score, rounded only for its main display. Exact values remain in metadata.

Color is interpolated continuously from muted red RGB(215,121,113) at zero, through RGB(185,202,134) at 50, to green RGB(115,218,151) at 100. Presentation bands below 40, 40–69 and 70+ vary illumination only. These are design choices, not backend thresholds, medical categories, danger warnings or measurements of cellular energy. The expanded explanation states this explicitly. Null/invalid visual inputs use neutral glass, never red or zero. A score of 100 still does not mean perfect health.

The low-red screenshot is a **standalone visual test fixture** with no health number, labeled `VISUAL TEST ONLY — NO HEALTH SCORE`. It changes only test DOM paint, not API responses, fixtures, saved scores or production pages. No low historical score was invented to demonstrate red.

## API and preservation

The dashboard retains all three profiles, local-date/zone selection, stored calculation IDs, revision chains, null gaps, full/core-only Recovery and explicit user retry. It never calculates health scores. The hook now requests only dashboard and score history; unused heart/sleep domain requests were removed from this screen. API contracts, backend files, Python dependencies, algorithm versions, SQLite schema, historical records and the npm lockfile were not changed.

Read-only preservation evidence in `task0064-redesign/preservation.json` verifies all four accepted database SHA-256 values, schema 2, integrity `ok`, no FK violations, 542 results, 545 runs, 15 approvals, 1,585 component links and all 21 approved analytics source hashes. `scripts/verify_task0064.py` reproduces the check without writes to any database.

## Executed checks

| Check | Result |
| --- | --- |
| TypeScript | Passed |
| Vitest | 24/24 passed: the existing 13 plus 11 sphere/palette/null/hybrid tests |
| Production build | Passed with the existing pinned dependencies |
| Backend | 273/273 passed in 49.78 seconds, including all 265 originally requested tests |
| Installed Edge | 14/14 browser checks passed: actual API/profile/date/revision values, null states, Recovery expansion, tooltips, error/retry, animation, reduced motion, off-screen pause and visual fixture |
| Responsive sizes | 390x844, 375x932, 430x932, 1440x1000; additional landscape/rotation checks retained |
| Disclosure/privacy | Synthetic label retained; no external-host request in exercised dashboard flows; database/secret-file paths remain 404 |

Existing tests were adapted only where the approved hierarchy intentionally changed: one score chart replaces four domain charts, briefing is no longer presented, and Recovery details require expansion. Their data/revision/missingness assertions remain. The initial browser run exposed transient Recharts overflow during resize; the chart is now contained locally, and viewport checks wait for layout stabilization while asserting the actual target width. No global overflow-hiding workaround was added.

Ports 8000 and 3000 were already in use. Their owners were not terminated. Tests explicitly reused the verified local API and started an isolated frontend on port 3104 with `.next-tests`, leaving the active frontend process in place. This optional test-cache/port configuration does not change API routing or production contracts. Cosmetic Node FORCE_COLOR/NO_COLOR warnings may remain in logs.

Evidence: `typecheck.txt`, `vitest.txt`, `build.txt`, `pytest.txt`, `playwright-final.txt`, `preservation.json` under [task0064-redesign](task0064-redesign/). Screenshots include [desktop](task0064-redesign/desktop-1440.png), [390px iPhone](task0064-redesign/iphone-390.png), [375px](task0064-redesign/iphone-375.png), [430px](task0064-redesign/iphone-430.png), [unavailable](task0064-redesign/iphone-unavailable.png) and [isolated red palette](task0064-redesign/iphone-red-palette-fixture.png). Desktop, mobile and red screenshots were opened for visual inspection.

## Performance observations and limitations

The browser verified changing transform matrices during animation, static output under reduced motion and a paused state when the sphere leaves view. Shapes and animation groups are bounded; gradients/shadows are static. Two unnecessary network calls per refresh were removed. These are implementation and functional observations, not measured iPhone frame-rate, thermal or battery guarantees.

Physical iPhone/Safari has not been tested. Safe-area hardware, Safari compositing and battery use still require the owner's protocol from TASK006.3. The previously reproduced Windows large-response/server-close issue remains unchanged and is not resolved by a visual redesign. Synthetic data does not establish scientific or clinical validation.

Owner visual acceptance is required before further development; no AI, HealthKit, subscriptions or additional dashboard pages were started.
