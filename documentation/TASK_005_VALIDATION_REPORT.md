# TASK 005 — Independent analytics validation and quality audit

Date: 2026-11-08. Mode: **audit-only**. Assessment: **Needs revision before unconditional TASK 004 acceptance or reliable frontend integration.** Algorithm inspected: `vitalis-relative-wellness-0.2.0`.

Production analytics code, approved formulas, thresholds, source schemas, original synthetic fixtures, existing tests and historical results were not changed. Only this report and new audit evidence/scripts were created. Reproductions that write databases use fresh in-memory databases or disposable copies. No personal health data or clinical outcomes were used; no clinical validation is claimed. TASK 006 has not started.

## 1. Executive summary

The reported arithmetic and original three-profile availability are reproducible. The existing suite passed **165/165 tests** in the audit run (9.58 seconds). A separate raw-JSON oracle, using 60-digit Decimal arithmetic and independently written grouping/statistics/score logic, checked all **540 profile/date/score combinations**, including every unavailable result. It found **zero availability or numerical discrepancies** at the declared 1e-9 tolerance. Maximum score difference was 1.5631940186722204e-13; maximum support-index difference was 1.1102230246251565e-16.

An additional **105 baseline-statistic comparisons** and **34 hand/Fraction/Decimal mathematics and edge-case checks** passed. Nine original saved results replayed on a disposable database copy. All 541 original result headers agree with their stored score payloads; the original database's foreign-key and integrity checks passed.

However, passing the original tests does not cover the complete approved workflow. Four **HIGH** findings were reproduced: recurring review episodes can disappear after resolution; conflicting baseline activations can be silently ignored during persistence; ordinary SQL replacement bypasses historical write guards and replay fails to detect the changed stored number; and an invalid unselected source can suppress a valid selected source. A further **MEDIUM** future-activation scheduling gap can move reference selection back to an older window. These cases do not establish corruption of the original fixture results, but materially weaken reliability beyond that narrow scenario.

No confirmed CRITICAL numerical corruption of the delivered original results was found. The historical-protection/replay finding is a release blocker despite the original database currently being internally consistent. No corrections were made; proposed remedies require owner approval.

**Acceptance:** accept the demonstrated mathematics and original synthetic results as an engineering prototype. Do not accept TASK 004 as fully reliable under its broader lifecycle/persistence criteria until HIGH findings are corrected and independently rechecked. **Frontend integration readiness: no**, except an explicitly limited exploratory viewer that makes no reliability/release claim; that viewer is not authorized or implemented here.

## 2. Scope, sources and audit method

Reviewed sources: ANALYTICS_SPEC.md, ANALYTICS_DECISIONS.md, ANALYTICS_IMPLEMENTATION.md, TASK_004_REPORT.md, all 18 analytics Python modules, all existing test files/helpers, source schema/storage contracts, original fixture JSON/metadata and local SQLite persistence. A 39-file analytics/test AST inventory is retained in [code_inventory.json](task005-audit/code_inventory.json). Existing test execution and targeted independent probes supplemented code inspection; this is not an exhaustive formal proof of every possible state.

Governing precedence: the decisions addendum controls its six scoped questions. TASK 004 explicitly changes candidate proposal cadence to seven **valid** dates; this audit therefore does not treat the earlier calendar-date wording as an implementation defect. No threshold was relaxed and no approval configuration was adjusted to improve availability.

Methods were separated deliberately:

- Regression: execute existing tests unchanged.
- Independent numbers: parse original JSON directly; do not call production aggregation, baseline or score helpers to compute expected values. Use independent sorted-median/MAD functions, Decimal logarithms and explicit declared weights.
- Consistency: compare newly calculated original-fixture outputs with the existing validation JSON and persisted header/payload fields.
- Adversarial behavior: independent lifecycle/source/persistence reproductions on fictional fixtures and disposable storage.
- Performance: measure actual generation, preparation, complete date-by-date calculations and review passes for 90/365/1000 days. Do not extrapolate unmeasured database throughput.

The independent oracle is scoped to the original single-source fixtures and their declared fixed activation configuration. It does not independently model every future multi-device acquisition scenario. Two bounded read-only reviewers checked domain/lifecycle and persistence behavior; the lead reran material defect reproductions and reconciled findings.

### Coverage scorecards

Counts below are scoped inventory units, not percentages of correctness or a claim of exhaustive verification. Defect families may affect multiple categories; do not sum the numerators. Dashboard-only categories are inapplicable to this backend/document audit.

**Report quality and completeness**

| Category | Observed defects | Assessment |
| --- | --- | --- |
| Usefulness/completeness | 0 / 12 | All twelve requested report topics are addressed; uncertainty and unmeasured performance scopes are explicit |
| Analytical clarity | 0 / 4 | Arithmetic, availability, lifecycle/persistence failures and clinical limitations are distinguished |
| Visual/interaction consistency | N/A | No dashboard, frontend or interactive chart is part of this task |

**Analytical correctness and robustness**

| Category | Observed defects | Assessment |
| --- | --- | --- |
| Source authority/confidence | 0 / 3 | Governing design, original synthetic exports and original database are identified and retained |
| SQL/value accuracy | 0 / 1185 | 105 baseline fields plus 540 score and 540 support cells agree with the independent original-fixture oracle, including null states |
| Within-chart agreement | N/A | No charts are supplied or claimed as inspected |
| Complete source details | 0 / 3 | Raw-fixture provenance, oracle evidence and per-date ledger are inspectable; no native source inspector is required |
| Cross-artifact consistency | 2 / 5 | Original JSON/current results, original headers/payloads and preservation pass; conflicting approval/context and tampered header/replay comparisons fail |
| Data-quality/workflow controls | 2 / 6 | Structural/missing-data, initialization and expiry checks pass; selected-source isolation and recurring review retention fail |
| Conclusion support | 0 / 4 | Original arithmetic/availability conclusions are scoped; nonclinical interpretation and release-blocking assessment follow the evidence |

M1 remains an explicit scheduling-policy question rather than a silently counted mathematical failure. Adversarial SQL replacement/write protection is discussed under H3 even though no discrepancy exists in the original 1185 oracle cells.

## 3. Specification compliance matrix

| Requirement | Assessment | Evidence / qualification |
| --- | --- | --- |
| Median, MAD, robust scale and floors | PASS within tested scope | 105 independent baseline comparisons; direct numerical oracles |
| SDNN log1p, standardized deviations | PASS | Decimal logarithms and known-ratio examples; no RMSSD mixing |
| Component normalization and bounds | PASS | Independent 540-result calculations and hand examples |
| Recovery weights and reduced variant | PASS | Full/core arithmetic, .90 nominal completeness and unrenormalized support verified |
| VITAL weights and symmetric routine adherence | PASS | Independent composite/oracle checks; no Recovery reuse or unlimited-activity bonus |
| Missing mandatory observations and stages | PASS in original fixtures and targeted probes | Explicit unavailable states; stage absence preserves known duration |
| Mature references and exact 56-day expiry | PASS in tested cases | Existing boundary tests; long-history runs retain expiry gates |
| Explicit candidate approval/no automatic replacement | PARTIAL | Basic path passes, but recurring-event suppression and persistent-approval conflicts violate protections |
| Candidate review every seven valid dates | PASS for tested sequential usage | Latest TASK 004 policy; proposals do not activate themselves |
| Source isolation | FAIL — HIGH H4 | Unselected-device duplicates quarantine valid selected-source data |
| Repeated persistent-deviation episodes | FAIL — HIGH H1 | New episode is not retained after old event was resolved |
| Scheduled effective-time/window ordering | NEEDS POLICY RESOLUTION — MEDIUM M1 | Older scheduled reference can activate after a newer one |
| cardio_recovery excluded | PASS | Zero composite weight and inertness tests; protocol remains undefined |
| Support distinct from score/probability | PASS within reviewed outputs | Exact nominal evidence weights; nonmedical/uncalibrated labeling retained |
| Transactions and interruption recovery | PASS for tested crash | Abrupt process exit rolled back uncommitted result/components/links |
| Cross-process activation uniqueness | FAIL — HIGH H2 | UNIQUE conflict swallowed; components can lack normalized approval rows |
| Historical logical immutability/replay reconciliation | FAIL — HIGH H3 | INSERT OR REPLACE overwrites a scalar; replay does not flag disagreement |
| Original historical integrity/replay | PASS in checked artifact | 541 header/payload comparisons; 9 selected replays; FK/integrity checks |
| Different historical implementations/runtime execution | PARTIALLY VERIFIED | Identity/fail-closed behavior tested; archived old runtime execution not independently exercised |
| Clinical validity or calibrated confidence | NOT ESTABLISHED | No clinical inputs, outcomes, calibration or external validation study |

## 4. Mathematical verification

### 4.1 Independent raw-data oracle

The oracle in [audit_driver.py](task005-audit/audit_driver.py) independently groups eligible raw observations into the original declared daily source streams, assigns sleep by local end date, builds the fixed 28-elapsed-day reference, calculates circular midpoint distances, and applies the approved formulas using Decimal arithmetic. Production functions are used only for the **actual** side of comparison.

The same evaluation configuration is retained: reference cutoff 2026-08-05 local midnight, fictional explicit activation five minutes later, as-of after the complete observation period, no replacements. For each original date it independently checks reference effectivity, current observations, five-of-seven timing availability, component support, optional load, mandatory masks and score gates.

Results: 540/540 status/value/support comparisons agree; 105/105 center/scale/raw median/raw MAD/count/coverage/quality comparisons agree. Detailed expected and actual baseline values are in [independent_oracle.json](task005-audit/independent_oracle.json); the [540-row CSV](task005-audit/availability_540.csv) preserves per-date errors and reasons. The tolerance is 1e-9, substantially larger than the observed floating-point differences.

### 4.2 Selected exact numerical oracles

| Fixture / calculation | Independently expected | Observation |
| --- | --- | --- |
| Values 10,12,14,16,18 | Median 14; MAD 2; scale 2.965204437011204 | PASS |
| Current value 16 against that reference | z = 2 / 2.965204437011204 | PASS |
| SDNN 9,19,39,79,159 ms | Log center ln(40); log MAD ln(2); scale k*ln(2) | PASS |
| SDNN current 79 ms against that log reference | z = 1/k, k=1.482602218505602 | PASS |
| penalty at -1,0,1,3,4 | 0,0,100/3,100,100 | PASS |
| H=80,R=60,D=90,G=70,L=50 | Recovery full 368/5 = 73.6 | PASS |
| Same four primary components, no L | Recovery core 686/9 = 76.222222... | PASS |
| Four primary support indices .80, no L | Nominal support .72, not .80 | PASS |
| Same H/R/D/G and activity=50 | VITAL 358/5 = 71.6 | PASS |

[golden_checks.py](task005-audit/golden_checks.py) records 34/34 passing independent numerical/edge expectations in [golden_results.json](task005-audit/golden_results.json). These checks include missing HRV/RHR/sleep/regularity/activity, stage absence, outlier retention and clock-transition guards. They are audit artifacts, not additions to or modifications of the existing test suite.

Mathematical agreement establishes implementation of these formulas for these inputs. It does not establish that relative deviations, the chosen floors, directionality, weights or a 0-100 mapping measure medical wellness.

## 5. Recovery availability analysis

Exactly 90 dates per profile were evaluated. The following categories are mutually exclusive for counting: initialization takes precedence when the required timing/reference block has not become effective; remaining rows are classified by their independently observed missing primary feature. Underlying overlapping reasons are not discarded from the detailed ledger.

| Profile | Total days | Available Recovery | Unavailable by disjoint root cause | Total unavailable |
| --- | ---: | ---: | --- | ---: |
| A | 90 | 38 | Initialization 42; missing HRV 6; missing sleep duration/session 4 | 52 |
| B | 90 | 33 | Initialization 42; missing HRV 11; missing sleep duration/session 4 | 57 |
| C | 90 | 36 | Initialization 42; missing HRV 8; missing sleep duration/session 4 | 54 |

Available Recovery variants reproduce as A: 36 full +2 core-only; B: 32 full +1 core-only; C: 34 full +2 core-only. Missing recent activity does not itself withhold these core-only results. Original support/mandatory gates were not relaxed.

The 42 initialization dates are 2026-07-01 through 2026-08-11 inclusive. They follow the fixed simulated approval time and the requirement that the **entire** seven-night timing evaluation begin after activation. This is configuration-dependent warm-up, not a claim that every possible activation configuration must lose exactly 42 dates. The first otherwise eligible date, August 12, has an unknown synthetic total sleep duration. First actual available scores occur August 13 for all profiles.

Later missing HRV and sleep account for all remaining withholding in this specific run. No original-fixture availability discrepancy was found. This does not excuse H4's additional avoidable withholding when a conflicting unselected source is introduced.

## 6. VITAL availability analysis

| Profile | Total days | Available VITAL | Unavailable by disjoint root cause | Total unavailable |
| --- | ---: | ---: | --- | ---: |
| A | 90 | 37 | Initialization 42; missing HRV 6; missing sleep 4; missing current steps 1 | 53 |
| B | 90 | 32 | Initialization 42; missing HRV 11; missing sleep 4; missing current steps 1 | 58 |
| C | 90 | 36 | Initialization 42; missing HRV only 7; missing sleep 4; missing HRV plus current steps 1 | 54 |

VITAL correctly requires current activity rather than Recovery's lagged activity. For C, the missing-current-step date already lacks HRV; it is counted once. Summing raw overlapping engine reason counts would overcount unavailable dates, so the report uses disjoint categories above and retains all reasons separately.

**Every unavailable date is documented** in the [328-row unavailable-date appendix](task005-audit/UNAVAILABLE_DATES.md), with exact engine reason arrays and independent root causes. The [full CSV](task005-audit/availability_540.csv) includes all available and unavailable attempts, missing component reasons, expected values and error magnitudes. No unavailable date is represented by a zero score.

Low availability in the original run is expected under its approved gates and declared approval configuration. It is not evidence of clinical sensitivity/specificity or a reason to lower thresholds. Conditional score means across profiles are subject to selection bias and different masks; B having a higher mean on available dates is not proof of better health/recovery.

## 7. Edge-case results

| Case | Result | Scope / evidence |
| --- | --- | --- |
| Missing HRV / RHR | PASS | Removing current observations withholds both scores; no carry-forward |
| Unknown sleep duration | PASS | Null total remains unknown and withholds required components |
| Insufficient current timing dates | PASS | Fewer than five known dates in seven withholds regularity and both composites |
| Missing current steps | PASS | VITAL unavailable; Recovery can retain valid prior activity context |
| Missing one lag activity date | PASS | Recovery becomes core-only; VITAL current-day input remains independent |
| Missing sleep stages | PASS | Known total/timing remain usable; no fabricated stages or awakening count |
| Insufficient/absent approved baseline | PASS in tested cases | Descriptive candidates do not automatically activate |
| Exact reference expiry | PASS in tested cases | Age >=56 elapsed days blocks the dependent feature |
| Outlier RHR | PASS | Measurement retained, contribution bounded, unusual flag preserved |
| Duplicate selected measurements | PASS in tested cases | Strict quarantine; duplicate count cannot boost baseline dates |
| Duplicate unselected source | FAIL H4 | Quarantine spills into a valid selected device |
| Resolved then recurring deviation | FAIL H1 | New episode lacks a new retained unresolved event/acknowledgment gate |
| Conflicting concurrent activations | FAIL H2 | Second save succeeds despite UNIQUE activation collision |
| Scheduled future old activation | POLICY GAP M1 | Reference can move from newer to older window when the old schedule becomes effective |
| Timezone/epoch transition | PASS in tested cases | Existing reference is not reused under changed timezone |
| DST spring/fall | PASS in tested cases | Independent expectations of 23/25-hour New York days; whole-date containment tests |
| Version identity and mismatch guard | PASS with coverage caveat | Current implementation/tag isolation and fail-closed manifest checks work; not a restored older mathematical implementation |
| Abrupt SQLite transaction interruption | PASS | Real child-process exit after writes, before commit; no partial new result |
| Ordinary SQL replacement / full replay consistency | FAIL H3 | Header scalar can be replaced while replay reports no mismatch |

None of these probes used real personal records. No fix was applied to make a failing case pass.

## 8. Performance results

Measured using `perf_counter` on this Windows development machine. Generation occurs in memory; original fixture files are not rewritten. Preparation includes validation, snapshot/aggregation and the fixed explicit initial references. Calculation visits **every date** and attempts both score kinds. Review visits every date and creates candidates/events without promoting them. All values are observed elapsed seconds, not estimates or CPU-profiler results.

| Days per profile | Profile | Prepare | Calculate all dates | Review all dates | Score attempts |
| --- | --- | ---: | ---: | ---: | ---: |
| 90 | A | .134 | .247 | .118 | 180 |
| 90 | B | .133 | .254 | .118 | 180 |
| 90 | C | .150 | .248 | .120 | 180 |
| 365 | A | .561 | .672 | 2.237 | 730 |
| 365 | B | .595 | .681 | 2.246 | 730 |
| 365 | C | .597 | .746 | 2.269 | 730 |
| 1000 | A | 2.358 | 3.629 | 21.633 | 2000 |
| 1000 | B | 1.887 | 4.614 | 20.087 | 2000 |
| 1000 | C | 2.058 | 3.605 | 20.722 | 2000 |

Generating all three profiles took .068/.322/1.190 seconds for 90/365/1000 days respectively; those totals are counted once per horizon, not once per profile. Full raw timings/configuration are in [performance.json](task005-audit/performance.json).

These benchmarks **exclude SQLite result writes**. They use one initial approval and no replacements; after expiry the correct output is largely unavailable, so long-history calculations are not a benchmark of continuously mature, repeatedly reapproved scores. The review path still processes all dates and reaches roughly 640 candidates/profile at 1000 days. Full 365/1000-day SQLite throughput, memory peaks, repeated-run distributions and concurrent workload were not measured and are not claimed. The earlier TASK 004 approximately 44-second 90-day persistence run is historical evidence, not a new performance measurement in this audit.

Review time grows substantially faster than history length. Code repeatedly scans full series and review histories for each date; the measurements are consistent with that superlinear work. **MEDIUM M2:** indexing/caching/bounded-window access deserves later optimization with numerical equivalence tests. No optimization was performed and no latency guarantee is made.

## 9. Database integrity, immutability and version isolation

The original database was inspected read-only; replay used a disposable copied database. Its 541 logical calculations, current algorithm version, empty foreign_key_check and integrity_check=`ok` were confirmed. All original result scalar values, support, completeness, status and variant agree with their stored score payloads. Nine sampled saved-result replays passed. See [original_integrity.json](task005-audit/original_integrity.json) and [agent_original_replays.json](task005-audit/agent_original_replays.json).

A genuine interrupted-transaction test created a fresh database, committed an August 22 result, and terminated a child process with `os._exit(73)` immediately before the final execution-audit insert during an August 23 save, after result/component/link writes. Reopening retained exactly one committed result and run, discarded the interrupted August 23 calculation, passed integrity checks and had no foreign-key violations. This verifies that crash path, not every possible OS/filesystem failure.

Algorithm manifests prevent reuse of a version with a different stored code/parameter manifest and replay refuses mismatched installed code/runtime. Existing version-change tests use different labels with the same implementation; actual restoration/execution of a different historical mathematical implementation remains untested. Stored source bundles are useful provenance but are not an automated multi-runtime deployment system.

The following HIGH findings invalidate broader logical-integrity claims despite those structural checks passing. SQL integrity and foreign-key checks alone cannot prove approvals or result values are semantically correct.

## 10. Material findings and proposed corrections

### H1 — HIGH: a new recurring review episode is lost after resolution

Location: `backend/app/analytics/baseline_engine.py`, `monitor()` pending-event deduplication (around line 229), with `approve()` acknowledgment filtering.

Observed: a first persistent-departure event is explicitly resolved; after recovery a distinct new episode again satisfies five-of-seven. `monitor()` returns the trigger, but adds **zero new unresolved events**, because its deduplication still sees the old append-only row with state `pending`. The later resolution is not considered. `engine.review_day()` ignores the returned trigger tuple, so the retained workflow loses the new episode. A replacement candidate is accepted without acknowledgment of the new episode.

Expected: a genuinely new episode after resolution creates a fresh pending event and blocks unacknowledged replacement; repeated calls within the same unresolved episode remain idempotent.

**Proposed fix, not applied:** deduplicate against unresolved episodes, define re-arming/recovery boundaries, retain old events and resolutions, and make the acknowledgment gate reference current unresolved event IDs. Add a two-episode regression and same-episode idempotence tests.

### H2 — HIGH: SQLite silently ignores conflicting baseline activations

Location: `backend/app/analytics/persistence.py`, approval insertion using `INSERT OR IGNORE` (around line 185).

Observed: two independent review books approve different input snapshots for the same user/feature/stream/effective_at. The second save succeeds. The fresh test database contains **10 anchors but only 5 normalized approval rows**; all five reference-bearing components in the second result refer to anchors without normalized approval rows. Its serialized context claims approvals that the normalized approval ledger did not retain.

Expected: an identical approval-ID retry is idempotent; a different activation under the UNIQUE logical activation key fails atomically. A foreign key to an anchor alone is not proof of approval.

**Proposed fix, not applied:** compare exact existing approval identity/content before treating it as a retry; reject other uniqueness conflicts; strengthen component-to-approved-reference integrity and verify context/normalized-ledger agreement. Test two independent/concurrent writers and transaction rollback.

### H3 — HIGH: ordinary replacement bypasses append-only guards; replay misses the disagreement

Locations: `persistence.py` UPDATE/DELETE triggers (around lines 104-107), connection PRAGMA configuration, and `replay()` reconciliation (around lines 227-251).

Observed only on a new scratch database: with default `recursive_triggers=0`, `INSERT OR REPLACE` replaces an existing result despite UPDATE/DELETE guards. The stored numerical value changed from **87.84367898497177 to 12.345**. Replay still succeeded and returned **87.84367898497177**, because it compares the rebuilt explanation but does not reconcile all stored numerical header/score/component representations. The original historical database was not changed and has no observed such mismatch.

Expected: conflicting replacement cannot mutate immutable history, and replay/audit rejects disagreement between stored header, full score, components and recalculated evidence. A successful replay must not be presented as verification of a scalar it never checked.

**Proposed fix, not applied:** block conflicting inserts/replacements, configure appropriate recursive-trigger behavior, preserve verified idempotent retries, and verify the complete persisted result/header/components and identities during replay. Retest ordinary REPLACE, direct update/delete, header-only changes and payload/component mismatches. This is logical integrity, not a claim that SQLite can resist an administrator deliberately removing all guards.

### H4 — HIGH: an unselected device can quarantine a valid selected source

Locations: `data_quality.py` blocked feature/date tuples (around lines 82/88/106); `aggregation.py` blocked lookup (around lines 19-20 and 37).

Observed: the selected original synthetic device has a valid HRV value **61.62 ms**. Adding two semantically duplicate records on a different, unselected synthetic device makes the original device's observation **null / duplicate_or_invalid** as well. Quarantine keys omit full stream identity. This can unnecessarily withhold a score or invalidate its reference even though the configured source is unchanged and nonconflicting.

Expected: quarantine the conflicting identifiable stream/date without changing independent selected-source values, reference hashes or support. Unassignable malformed data may require a documented conservative broader policy, but that does not justify cross-device contamination when identity is known.

**Proposed fix, not applied:** include full source/device/method/band/epoch identity in affected-slice quarantine; retain a separately explicit policy for records whose identity cannot be determined. Add selected-A/unselected-B invariance tests for duplicates and malformed records. This finding does not change the original single-source availability counts.

### M1 — MEDIUM: future activation ordering can roll reference selection backward

Location: `baseline_engine.py` approval window-order checks and selection ordered by effective activation.

Observed: a Jan 29 reference centered at 60 is scheduled for March 1. A newer Feb 26 reference centered at 65 is subsequently approved for immediate use. Selection is 65 on Feb 28 but returns to the Jan 29 reference centered at 60 on March 1. The code follows the literal latest-effective-activation rule, while registration-time checks do not prevent a future move to an older window.

This is an unresolved scheduling/promotion policy conflict, not a wrong weighted-score formula. **Needs owner decision:** reject conflicting future schedules, explicitly cancel/supersede old schedules, or require monotone observation windows across the complete effective timeline. Then add schedule/interleaving tests. Do not silently choose a new rule during audit.

### Severity boundary

No CRITICAL discrepancy in the original 540 score attempts was demonstrated. H1-H4 are HIGH because they materially affect required reliability outside the original narrow fixture. M1 needs an explicit policy decision; M2 is a measured performance improvement need. Documented inability to establish clinical validity or automatically execute a different archived runtime is a coverage limitation, not evidence of fabricated clinical accuracy.

## 11. Scientific and statistical limitations

- **Correlated inputs:** HRV/RHR and sleep duration/regularity are not independent corroborating signals. Domain weight caps limit budgets but do not prove independence. Steps, energy and workout duration overlap; the composites correctly do not add all three or re-add Recovery inside VITAL.
- **Reference bias/drift:** immutable anchors prevent automatic drift, but the initial routine can already be undesirable. Repeated explicitly approved changes can move the origin; origin diagnostics help visibility but do not determine clinical appropriateness. H1 and M1 weaken the intended controls.
- **Missingness/selection:** means on available dates are selected subsets, not full-history wellness. Shared calendar/modulus-based fixture gaps and absent HRV can favor apparently better days. Core/full Recovery variants are not interchangeable exposure groups.
- **Outliers and floors:** median/MAD are robust, not immune to small samples or changing distributions. Floors deliberately dominate very low dispersion. Valid unusual observations must remain visible; clipping suppresses contribution magnitude without validating the cause.
- **Saturation/directionality:** one-sided components can equal 100 during extreme changes in an unpenalized direction; similarity of activity to an inactive routine is not a benefit claim. A maximum score is not medical reassurance.
- **Support index:** coefficients and gates are VITALIS design choices, not calibrated probabilities or statistical confidence intervals. Count/coverage does not establish independent observations; serial dependence is not modeled.
- **Synthetic validity:** three fictional profiles, one default seed, bounded noise, imposed latent associations, sparse HR and unstandardized protocols do not validate health measurement, causal interpretations, generalization, or clinical outcomes. Longer generated histories benchmark code behavior, not a larger human validation study.
- **Sleep/protocol limits:** recorded interval midpoints are not measured physiological onset; stage totals are not polysomnography and awake totals cannot yield awakening counts. SDNN is not RMSSD or a direct psychological stress measurement. cardio_recovery lacks a comparable protocol and correctly remains excluded.

These are separate from arithmetic correctness. Fixing code defects would not by itself establish scientific or clinical validation.

## 12. Reproduction, recommendations and final assessment

Audit evidence is in [task005-audit/](task005-audit/). Run with the existing project venv from the repository root:

```powershell
backend/.venv/Scripts/python.exe documentation/task005-audit/golden_checks.py
backend/.venv/Scripts/python.exe documentation/task005-audit/agent_math.py
backend/.venv/Scripts/python.exe documentation/task005-audit/agent_storage.py
backend/.venv/Scripts/python.exe documentation/task005-audit/audit_driver.py
```

The scripts read the known local project location, use explicitly synthetic fixtures, and write only audit evidence/new scratch databases. `audit_driver.py` recomputes the full ledger and measured horizons; it is not production analytics code. Storage reproductions deliberately alter only fresh scratch data. [agent_storage_results.json](task005-audit/agent_storage_results.json) records observed failure values and the abrupt-interruption test. The two independent review scripts reproduce the same recurring-event defect with different separated episodes; it is counted once.

Priority recommendations, all awaiting approval:

1. Correct H3 write guards and full replay reconciliation, then test header/payload/ledger disagreement independently.
2. Correct H2 conflict handling atomically; verify every persisted component's approved reference rather than only anchor existence.
3. Correct H1 episode re-arming/acknowledgment and H4 stream-scoped quarantine; retain all historical records and original formulas.
4. Resolve M1 schedule-cancellation/ordering policy explicitly. Preserve original results as versioned history rather than rewriting them.
5. After approved corrections, rerun the unchanged original suite plus new regression cases, independent 540-result oracle, full per-date availability ledger, transaction crash and replay probes. Do not increase availability by weakening gates.
6. Later, optimize measured review scans with numerical equivalence tests and define an integration contract for scores, masks, unavailable reasons, approval state and nonmedical interpretation. Genuine old-runtime restoration and live-device/source validation remain separate work.

**What passed:** original regression suite, independent arithmetic and original availability, selected missing/stage/outlier/time cases, original saved-result consistency and sampled replay, and tested interruption rollback.

**What failed:** recurring review retention/acknowledgment, persistent activation-conflict rejection, historical replacement/replay consistency, and isolation from a conflicting unselected source.

**What remains uncertain:** intended future scheduling resolution, real-device comparability, actual execution under a different restored historical mathematical implementation, long-history SQLite throughput, scientific validity and clinical validation.

**TASK 004 acceptance:** conditional acceptance of the arithmetic prototype and demonstrated original synthetic results; **not unconditional acceptance of the full reliability claims**. **Ready for frontend integration: no, pending approved HIGH corrections and revalidation.** No production corrections were made. Wait for owner approval; do not start TASK 006.
