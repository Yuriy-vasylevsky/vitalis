## Pulse-led stress and unrestricted alert frequency — 2026-12-01

`vitalis-day-stress-preview-0.2.0` adds a preliminary pulse-led estimate alongside the original simultaneous-HRV/pulse estimate. New explicitly sedentary pulse measurements can reuse the most recent non-blocked, same-device HRV from the preceding six hours. Never reuse future HRV or carry HRV through a recorded sleep interval. Each input is compared against its own prior-date, same-source, same-six-hour-band daily medians (minimum seven observed dates each). The HRV reference excludes the HRV measurement's own calendar date, including when HRV precedes midnight. The existing full estimate takes precedence within five minutes; a preliminary estimate is not added again for those pulses.

Provisional formula: clamp(50 + 20 × (−w × clamp(zHRV, −3, 3) + (1 − w) × clamp(zPulse, −3, 3)), 0, 100), where w = 0.65 × exp(−HRV age / 2 hours). Six hours and the two-hour decay are unvalidated engineering choices. The prior log-HRV/MAD normalization and floors remain. Both modes exclude readable sleep, workout recovery and mindfulness contexts; unknown movement stays unknown. Exclusion intervals are merged and binary searched before processing pulse history to avoid a pulse-by-sleep-stage scan. Pulse and HRV timestamps, native input UUIDs, reference counts, mode and actual HRV weight are persisted with the estimate. Optional new fields preserve decoding of historical event records.

The bubble marks preliminary values with ≈; details show both measurement times and the decaying weight, and chart diamonds distinguish preliminary estimates from full circles. This is not a reconstruction of Bevel's undisclosed formula or a validated physiological stress measurement. Frozen Recovery and energy are unchanged.

At the user's request, full and preliminary high scores (≥75) both qualify for alerts without a one-hour cooldown or extra full-only quality gate. Drain each unacknowledged high point from the last 30 minutes, including points preceding a newer lower/excluded sample, with stable native IDs and durable acknowledgement. Unchanged measurements are never intentionally re-notified; old historical highs are not announced as current events. Delivery still depends on HealthKit arrival, iOS notification permissions/background scheduling and protected-file availability. Native notification request acceptance does not prove banner delivery.

Validation: 78 Swift tests passed. Added exact pulse-led score/weight and provenance checks, same-day reference exclusion, ageing, unknown movement/wrong-device/future/old HRV rejection, context and intervening-sleep rejection, snapshot replay, preliminary high alerts, multiple fresh high events and duplicate suppression across reopening. Removed the old cooldown assertion and confirmed separate high measurements within one hour remain eligible. Signed physical-device build, installation and launch passed. The physical runtime produced 34 preliminary points plus one full point today (previously one full point only); its newest estimate used pulse at 16:32 Kyiv with eligible HRV at 13:30. This confirms the new calculation path runs on real available data, not continuous acquisition or clinical accuracy. Real-world high-event/background delivery remains under observation; no synthetic high notifications were sent.

## Stress display continuity fix — 2026-12-01

Device evidence showed one eligible measurement at 13:30 Kyiv and later mindfulness measurements excluded by the existing algorithm. The dashboard previously displayed only `StressReport.current` (30 minutes; latest raw point must be eligible), so the valid result disappeared. Keep that strict API unchanged for alerts. Add a separate display-only `lastAvailable` selector: latest finite scored point from the current local calendar date, never future. The bubble now shows measurement time; a visible caption and details distinguish stale/blocked latest results from fresh current estimates. Previous-day cached results never become today's display. Restore the protected stress cache on launch; details refresh freshness each minute and include a manual sync action plus the actual latest exclusion reason. No eligibility, baseline, breathing exclusion, scoring or notification thresholds were relaxed. Regression tests cover excluded-newer samples, same-day/future boundaries, cache replay and no stale-high notification.

## Day energy preview — 2026-12-01

`vitalis-day-energy-preview-0.1.0` connects the violet bubble to a pure, versioned local calculation and a details sheet. A protected `day-energy.json` snapshot replays without accumulating credits across refreshes/restarts. The frozen Recovery and its primary sleep end define the morning anchor; missing Recovery/sleep, a different anchor, changed time zone, future inputs or a wake older than 24 hours make the index unavailable. The dashboard and details advance the awake-time contribution once per minute; activity/sleep change only after sync. Data older than two hours are explicitly marked stale in details.

Initial engineering formula: clamp(morning Recovery − 3 × awake hours − extra activity cost + nap credit, 0, 100). Extra activity cost is min(20, 10 × max(0, active kcal − personal median) / max(100 kcal, personal median)). Active energy is read through one HealthKit cumulative statistics collection with 29 equal clock-time windows anchored at the current wake: today plus the prior 28 dates. At least seven finite, observed prior totals are needed. Strict sample boundaries omit records crossing a window boundary; these comparisons approximate equal-clock-window load, not load since each historical day's actual wake. Steps/workouts are not added again. Missing activity or sparse history leaves the contribution unknown and the displayed estimate explicitly incomplete, rather than treating missing samples as measured zero.

Only post-wake sleep from the main sleep's exact source/device stream is eligible. Stage intervals are partitioned, awake overrides sleep, conflicting/gap intervals receive no credit, and duplicate/overlapping intervals never double count. Confirmed sleep time is excluded from awake hours and receives 8 points/hour capped at 12. Readable records do not prove complete sleep/activity capture. Calm or sedentary time does not recharge the estimate. Stress is intentionally not an energy input in this first version because daytime sampling remains sparse; no stress extrapolation or HRV double counting is introduced. Morning Recovery is never mutated by energy calculation.

All weights and the mapping from Recovery to morning energy are provisional design choices, not validated physiology or a measured energy reserve. Subjective-energy calibration and broader real-day validation remain future work. Tests cover morning anchoring, excess activity, sparse/missing totals, clamping, duplicate/future/conflicting naps, same-source sleep selection, awake overrides, expiry and exact replay after snapshot decoding. Private runtime reports/screenshots stay outside Git.

# VITALIS native foundation

## Experimental day stress and high-index notifications — 2026-12-01

The yellow bubble now opens a day-stress sheet with individual measurement points, their inputs/quality blockers, high-event history and notification controls. Version `vitalis-day-stress-preview-0.1.0` uses a separate HealthKit snapshot (29 calendar days queried, 28-day evaluation window) with original UUIDs, source/device identity and heart-rate motion context. It does not alter raw repository records, Recovery inputs/baselines or fixed daily scores. Mindful sessions are added as a separately anchored metric/read permission; they identify mindfulness context, not necessarily a specific breathing exercise.

A candidate needs finite positive HRV and paired same-source/device pulse within ±5 minutes explicitly tagged sedentary. Available sleep, workout (−15/+60 minutes) and mindful-session (−5/+10 minutes) intervals exclude candidates. Unknown motion and missing paired inputs never become zero stress. The reference uses ≥7 previous distinct dates in the same six-hour band/source, daily medians, log1p(HRV) and median/MAD scales with floors 0.10 and 3 bpm. Index = clamp(50 + 20 × (−0.65 zHRV + 0.35 zHR), 0,100), with z values clipped to ±3. Weights, floors, exclusions, 75/100 high threshold and 30-minute freshness are experimental engineering rules, not validated psychological-stress classification. Single points and sparse Watch sampling cannot establish continuous stress duration. Sleep detection and mindfulness exclusions are limited by readable records; unavailable HealthKit read access cannot be distinguished from missing data.

High points are atomically recorded in a protected app-private event ledger with UUID, inputs, source, algorithm version, measurement/detection times and notification acknowledgement. Initial historical points may be recorded but stale values do not trigger current alerts. Notifications use stable identifiers, durable acknowledgement and a one-hour cooldown; delivered/pending notification IDs reconcile an interrupted acknowledgement. iOS permission is requested once on first connected activation and can be managed under Profile. No synthetic high-stress notification is sent for testing.

HealthKit background delivery entitlement is present in the signed app. Dedicated observer queries are registered at app initialization when alerts were enabled, survive scene inactivity, and acknowledge callbacks only after the serialized stress refresh finishes. `.immediate` delivery is requested for HRV, pulse, sleep, workouts and mindful sessions. This is best-effort on HealthKit arrival, not a promise to detect stress onset immediately. Watch sync, system scheduling, force quitting, notification settings/Focus, and locked protected HealthKit/local files can delay or prevent alerts. The UI shows delivery/configuration errors rather than claiming uninterrupted monitoring. Full-day query cost and locked-device delivery still need physical validation.

Validation: 67 Swift tests passed, including six stress cases for exact neutral/high outputs, ≥7-day gating, unknown motion/missing or wrong-source pulse, sleep/workout/mindful exclusions, future/stale data, durable deduplication and one-hour cooldown across reopening/acknowledgement retry. Signed build, background entitlement inspection, installation and launch passed. The physical iPhone generated the versioned report and showed the native notification permission request. After consent and a final relaunch, runtime configuration confirmed notification authorization and successful background-delivery registration for all requested stress types. A real high-event notification and background wake have not yet been observed. Private health reports/screenshots remain outside the repository.

## Animation lifecycle recovery — 2026-12-01

Replaced duplicated boolean-only pause/resume code with a shared persistent playback controller for both bubble and DNA layer roots. It retains animation definitions and their explicit nonzero local begin times, repairs missing keyed animations on active-state updates and window reattachment, and observes UIKit application lifecycle in addition to SwiftUI scene/visibility. A three-second check runs only while requested, attached and active; it restores missing animations rather than redrawing or rebuilding healthy layers. Geometry rebuilds clear old registrations. Layer local time pauses in background/offscreen/accessibility/power states and resumes without restarting the phase. No health calculations changed.

Validation: the signed device build and editor diagnostics passed. A standalone QuartzCore check using the actual controller verified initial detached pause, app-active pause/resume, reattachment, missing-animation repair, retained begin time/phase, repeated active-state updates and clearing old registrations. These checks simulate animation removal; the owner's original intermittent failure was not independently reproduced or diagnosed as a specific OS event. Extended physical-device foreground/background and tab switching remain manual validation.

## Aligned monitor cards and personal range tracker — 2026-12-01

Monitor titles, values/units and tracker footers now occupy consistent rows. Measurement times were removed from card footers and remain in details. A green track segment shows the personal usual band, with a white marker inside it or an amber marker/status outside it. The track domain expands to include outliers rather than clipping their position. Unknown values and insufficient history show no invented marker/band. Details explicitly distinguish a personal usual range from clinical reference limits.

RHR and sleep bands expose existing current-component reference center ± one robust scale; night HRV uses expm1(log-center ± scale) from the same selected night references. This adds optional display metadata without changing component scores, weights or daily fixation. Respiration, oxygen and wrist temperature use daily medians from ≥7 previous dates in the preceding 28 calendar days, excluding the measurement date and matching source/device/unit. Their display bands use median ± max(1.482602218505602 × MAD, floor); technical floors are 0.5 breaths/min, 0.5 percentage points and 0.1 °C. Oxygen bounds are clipped to 0–100%. These are experimental display heuristics, not medical safety thresholds or confidence intervals. Current sleep display still follows its explicit-awake handling, while reference durations follow the existing scoring episode aggregation.

Validation: 61 Swift tests passed. Added cases verify seven-date gating, exclusion of the evaluated date and other sources, unclipped outlier markers, inclusive band endpoints and exact night HRV/RHR/sleep reference limits with unchanged Recovery. Device build and editor diagnostics passed.

## Animated DNA background — 2026-12-01

Replaced the static DNA canvas with eight persistent shape layers driven by a 40-second helix-turn animation. Strands, connecting rungs and paired beads share geometry sampled from the same phase, with matching start/end paths. Geometry is prepared only on size changes; no TimelineView or per-frame SwiftUI update was added. Scene inactivity, disappearance, Low Power Mode and Reduce Motion pause the layer's local time and resume its phase. Bubble rendering and health calculations remain unchanged. Sustained physical frame pacing and energy use remain manual checks.

## Health monitor and DNA atmosphere — 2026-12-01

Added a six-card Health Monitor beneath the existing current-day content: respiratory rate, resting heart rate, night HRV, SpO₂, sleeping wrist temperature and sleep. Glass cards have cyan/green/gold borders and static decorative silk, adapt to one column at accessibility text sizes, and open measurement details (Sleep opens its existing stage sheet). The background now draws a subtle static double helix with paired strands, rungs and beads; no per-frame background work or generated bitmap is introduced.

Respiration, oxygen and wrist temperature show the latest finite, correctly typed, accessible live reading within 36 hours with actual measurement time/source. Oxygen is ingested as a HealthKit fraction and displayed as percent; wrist temperature is absolute °C, not an invented baseline deviation. HRV/RHR reuse current components; no population ranges, reassuring medical statuses or fabricated above/below labels are shown. Missing values remain em dashes. Oxygen adds a separately anchored metric file and read type; users may need to press Refresh and allow the new Apple Health read request. Existing raw data, score formulas and fixed Recovery are unchanged. Recent monitor readings use a protected local cache and never enter the Recovery input fingerprint.

Validation: 58 Swift tests passed, including four monitor cases for percentage conversion, stale/future/invalid/unit/namespace rejection, latest-source preservation and absolute temperature. Signed device build, signature verification, install and launch passed; the DNA background was checked in a private iPhone screenshot. Full card interaction/layout inspection on device remains pending. No personal health data or screenshots are committed.

## Persistent layer animation — 2026-12-01

After the owner still observed stutter, the animated renderer was replaced with a UIViewRepresentable backed by persistent Core Animation layers. There are no TimelineView schedules, animation-clock state updates or animated Canvas draws in the bubble field. Closed elliptical position paths move the entire orb, including its labels; clipped shape layers interpolate ribbon paths with eased reversals, and a particle layer rotates through a complete turn. Values update existing UILabels without rebuilding animations; layers rebuild only when geometry/style changes. Scene, visibility, Reduce Motion and Low Power transitions pause/resume the layer's local time. The static background Canvas remains unchanged. Earlier timeline/clock implementations below are historical.

The physical-device build passed and editor diagnostics are clear. End-to-end frame rate and power have not been measured; improvement in perceived smoothness requires confirmation on the owner's device.

## Continuous bubble motion — 2026-12-01

Removed the repeating SwiftUI transform animation after the owner reported a visible restart. Floating transforms and isolated glass canvases now read the same monotonic elapsed-time source. Circular drift has continuous position and velocity at each 24-second turn; ribbons and particles never reset at that boundary. The clock accumulates active elapsed time and retains phase through tab changes, alerts and accessibility/power/scene pauses instead of reverting to time zero. Labels remain outside the glass redraw. Device build passed; a standalone check of the actual clock implementation verified retained pause/resume time and continuity of all four drift phases at the former cycle boundary. Sustained physical-frame pacing remains a manual check.

## Bubble animation smoothness — 2026-12-01

Replaced the field-wide 24 fps redraw with isolated glass canvases targeting 60 fps and asynchronous rendering. Labels and button layout stay outside the per-frame timeline. A native animatable geometry transform provides the slow, seamless 24-second floating cycle, independent of internal ribbon redraws. Layered translucent strokes replace per-frame blur filters. Reduce Motion, Low Power Mode and inactive/offscreen pausing remain enabled. The earlier 24 fps implementation description below is historical. Actual sustained frame rate and power usage have not been instrumented.

## Bubble dashboard design — 2026-12-01

First native implementation of the owner's supplied visual reference: dark green atmosphere, four glass spheres, a compact status/measurement section and capsule tab navigation. Recovery shows the existing fixed result; Sleep shows the current recorded duration and opens the existing sleep detail. Stress and Energy remain explicitly unavailable (em dash with an explanation on tap); the mockup's sample values are never substituted for personal measurements. Baseline/assessment-period cards and the removed explanation entry stay absent. Refresh remains accessible in the header.

The four spheres share one 24 fps timeline. Each has independent phase, a 3–4 point drift, slight breathing, clipped flowing ribbons and moving particles. The clock pauses with Reduce Motion, Low Power Mode, scene inactivity or disappearance. Text values do not animate numerically or affect scoring. Custom tabs preserve Today, History and Profile navigation and expose selected accessibility traits. Recovery status labels describe score bands (80+/50+/below 50), not a new medical classification.

Signed physical-device build, installation and launch passed. The actual iPhone dashboard was inspected from a private temporary screenshot; personal screenshots remain outside the repository. Simulator preview currently fails to import the local Core module with an incompatible-target diagnostic; physical-device validation was used. Sleep-sheet interaction, expanded Dynamic Type layouts and sustained animation energy use still need hands-on checking.

## Foreground refresh optimization — 2026-12-01

Synchronization now refreshes repository summaries once after the eleven metric streams, instead of rereading all eleven streams after each metric (11 summary reads instead of 121). Summaries scan record bounds without sorting or allocating complete result arrays. An empty anchored page with the same anchor no longer rewrites its metric file; changed anchors and every insertion/deletion remain atomically persisted.

Foreground activation restores once per process and displays protected cached current-day measurements, the dated fixed Recovery and recent sleep detail before syncing. Restore no longer queries 180-day step totals or runs analytics immediately before synchronization repeats both operations. Current Recovery and sleep display reuse one aggregation. Automatic/manual HealthKit refresh computes today's analytics only; 28 historical evaluations run on opening History or its explicit calculate action. Existing historical rows retain their actual calculation timestamps. No raw samples are discarded, no query horizon is narrowed, and baseline/formula/freeze rules are unchanged. The Today screen shows synchronization progress; settings status includes elapsed synchronization time.

Validation: 54 Swift tests passed, including exact serialized Recovery equivalence for reused aggregation, sleep equivalence, and repository summaries after insertion/deletion. Device build and installation were checked. These are structural reductions in repeated work, not a measured end-to-end speedup claim; Watch-to-HealthKit delivery and initial backlog size can still affect latency.

## Detailed current sleep — 2026-12-01

Today now has a Sleep card opening a detailed sheet with recorded sleep duration, first/last asleep timestamps, an interactive stage timeline, stage durations, recorded awakening count and source/update metadata. It uses the current Recovery duration episode/source when available, otherwise the latest primary episode independently of Recovery or baseline availability. Episodes older than 36 hours are unavailable. No new HealthKit permissions or score changes are introduced.

The display partitions time at sample boundaries: explicit awake overrides asleep, detailed stages override unspecified asleep, contradictory detailed stages remain visibly conflicted, and uncovered/in-bed-only gaps remain unknown. Overlaps and duplicate intervals never add duration twice. Totals and awakenings cover only the span between first and last asleep records; these bounds do not claim confirmed time in bed. The display's explicit-awake exclusion can differ from the existing Recovery duration union in contradictory source data; this change does not alter the scoring formula or frozen result. Current HealthKit data continues updating separately from fixed Recovery.

Validation: all 52 Swift tests and the signed physical-device build passed; the update was installed and launched on the owner's iPhone. Five added tests cover stage overlap/awake precedence, unknown gaps/in-bed exclusion, contradictory stages, stale/future data and display without Recovery/baseline. Physical-device visual inspection of the new sheet remains pending.

## Daily Recovery fixation — 2026-12-01

The first available Recovery for a wake date is now stored in a protected local ledger with its calculation time, timezone, components and revision. Foreground synchronization and app restarts reuse this result throughout the day. Live measurements and steps continue refreshing separately. The first available estimate may still contain provisional sleep data; later corrections do not silently change its score.

Changes to the selected night's sleep intervals or HRV inputs display an explicit recalculation action with confirmation. A confirmed recalculation appends a revision and retains the previous result. A separate daytime nap does not revise the morning score. A new main sleep on the next day creates a new daily result; after midnight without a new night, the previous result keeps its actual date. An unreadable or mismatched ledger reports an error rather than resetting the saved result. This persists result snapshots, not a full raw-data replay archive.

Validation: all 47 Swift tests passed, including seven daily persistence, correction, revision, missing-data, date-boundary, nap and corrupt-ledger cases. The signed device build passed and was installed and launched on the owner's iPhone. Reading the device ledger before and after terminating and relaunching the app confirmed the fixed result and ledger remained identical. No formula or component weight changed. Personal ledger data remains outside the repository.

## Morning sleep visibility and foreground refresh fix — 2026-12-01

Diagnosis on the owner's device confirmed that the latest sleep stages were already persisted. The missing duration and composite Recovery were caused by our mandatory 90-minute wait after the last asleep interval: the duration branch left its raw value nil and the HRV branch added a blocking reason. This was a calculation/display gate, not missing imported sleep in the inspected snapshot.

Current daily version `vitalis-ios-current-recovery-preview-0.2.1` exposes recorded sleep duration immediately and permits provisional Recovery when all other evidence requirements are met. Sleep ending within 90 minutes now sets `sleepMayStillUpdate` with a visible warning; it does not declare the episode definitively complete or block its recorded duration. Missing or sparse HRV and inadequate baseline still block Recovery independently of the duration display. Components, formulas and weights are unchanged.

For an already connected user, launch/foreground activation restores local data, reads HealthKit changes without issuing another authorization request, then recalculates. Foreground `HKObserverQuery` instances coalesce notifications and schedule incremental synchronization; updates arriving during synchronization queue a follow-up pass. Observation stops outside the active scene. First-time permission remains an explicit button action. This does not enable background delivery or guarantee instantaneous Watch-to-iPhone transfer. Locked-file access remains protected; interrupted pages resume through saved anchors.

Validation: all 40 Swift tests passed, including a regression for duration visibility within 90 minutes even when missing HRV prevents Recovery, and the updated recent-sleep provisional behavior. Device build and signature verification passed; the update was installed. The final launch attempt was blocked by the locked iPhone, so live foreground observer delivery and the updated morning screen still require unlocking and opening the app. No personal health values are committed here.

## Night-specific Recovery HRV — 2026-12-01

Current policy version `vitalis-ios-current-recovery-preview-0.2.0` replaces only the Recovery HRV input with a night-specific median SDNN and a separate night baseline. It uses the same selected primary sleep source as the duration component and includes HRV samples wholly inside its recorded asleep intervals. Explicit awake intervals override overlapping unspecified-sleep records. HRV source/device identity remains separate; fixed six-hour bands are not used for this night-specific component. The reference contains up to 28 prior wake dates, excludes the evaluated night and any overlapping episode, and requires at least seven usable nights of the same HRV/sleep source pair. No approved baseline is activated.

A usable night requires at least three valid, nonduplicated HRV readings covering at least two of three equal elapsed-time portions of the recorded sleep span. This is an experimental data-coverage heuristic, not a validated medical threshold. Low coverage leaves Recovery unavailable with its count/reason visible; daytime records never replace a missing night. HRV support includes the fraction of span portions covered in both current and reference nights. Explicitly reported post-wake HRV is a separate median from the same device and does not contribute to Recovery. It covers the period after the latest recorded sleep ends, not a fabricated complete calendar-day average.

RHR selection, sleep-duration scoring and normalized 25:25:28 weights remain unchanged. Today and the explanation sheet label the night HRV, sample count, span coverage, post-wake context and method. Historical previews retain their earlier version and protocol.

Validation: 39 Swift tests passed, including added night/day isolation, sparse-night rejection, clustered-sample coverage and awake-gap/overlap exclusion tests. Signed physical-device build, signature verification and installation passed. The iPhone was locked at the final launch attempt, so the updated on-device screen and recalculation still require unlocking and opening VITALIS. Earlier validation results below are historical.

## Current-day focus and daily Recovery — 2026-12-01

The owner explicitly prioritized the current day over historical output. Today now leads with **Recovery now**, current HRV/RHR, latest recorded sleep, today's partial step total, input freshness and a foreground refresh button. History remains secondary; its earlier completed-day preview policy is unchanged. The sphere remains decorative.

Separate experimental policy `vitalis-ios-current-recovery-preview-0.1.0`: all three core inputs are required, with fixed normalized weights HRV `25/78`, resting HR `25/78`, sleep duration `28/78`. HRV/RHR use accessible records ending within the preceding rolling 24 elapsed hours from a historically selected source/device/6-hour band. Sleep uses the latest primary recorded episode ending within 36 hours; fragments ending less than 90 minutes ago are withheld because the night may still be updating. Source history remains separate, with no current-value source fallback. Current and reference sample UUIDs must not overlap.

The daily policy compares against up to 28 previous calendar dates ending before the entire current 24-hour interval. Seven distinct usable dates per core feature permit a provisional estimate; ≥21 is preferred. It intentionally removes the mature-history and mandatory-regularity gates **only for this new daily preview**, not Python or historical VITAL/Recovery. Support is reported separately as `0.8 × min(referenceDates/21, 1) × min(referenceMeanQuality, currentQuality)`. A short-baseline estimate may be displayed below 60% support and is explicitly provisional; it is not represented as the original score's evidence gate. No universal population baseline, missing-input imputation, or automatic approved-baseline activation is introduced.

HealthKit step statistics now include today's partial calendar day; only totals fetched today are displayed as today's steps. This partial day never enters the completed-day historical reference. Current recovery and its version/components/periods/fingerprint are cached locally with complete file protection, alongside the earlier preview cache. The user can inspect weights, timestamps, missing-data reasons and baseline counts directly from Today without visiting History. The last recorded sleep may end on the previous calendar date; it is labeled with its actual timestamp.

Validation: 34 Swift tests passed, including eight daily-policy cases for current-day availability, seven/six-date baseline thresholds, normalized weights, stale/missing inputs, future exclusion, ongoing sleep and current-day steps. Signed device build, signature verification, installation and launch passed; the physical iPhone produced a numeric daily result and the Today screen was visually checked. No personal score, measurement value or screenshot is committed here. Current-day integration remains an experimental wellness estimate; clinical validity and cross-product agreement are not established.

## Native retrospective analytics preview — 2026-12-01

Current scope: daily HRV, resting heart rate, primary recorded sleep episode and HealthKit daily steps; 28 completed-day previews under History; latest completed day on Today. Preview version is `vitalis-ios-retrospective-preview-0.1.0`. The Python orchestrator intentionally rejects personal scoring (`synthetic_only_release`); this native experiment does not remove that gate, activate approved baselines, or claim certified parity with Python `0.2.1`.

[LiveAnalytics](Core/Sources/VitalisCore/LiveAnalytics.swift) uses the existing nominal weights, HRV `log1p`, median/MAD scaling factor, component floors, adverse clipping, completeness and support gates. Each retrospective reference uses a preceding 28-calendar-day window, ≥21 eligible dates and mature source history. Regularity evaluates seven days against a reference ending before those days; recent load uses three lag dates against an earlier reference. A historical source is selected by reference-window coverage with deterministic ties; no current-day source fallback occurs. Support uses an explicitly experimental 0.8 provenance factor. Missing mandatory components keep scores null. There is no prospective approval ledger, automatic baseline activation or claim of historical as-known-at replay.

HealthKit adaptation: HRV/RHR daily medians are source/device/6-hour-band scoped; malformed/exact duplicate scalar slices are excluded. Sleep categories are clustered at gaps over 90 minutes, asleep intervals are unioned, and the longest episode is assigned to its wake date. Timing is that episode's midpoint, **not** confirmed time-in-bed timing from the Python sleep contract. Missing awake evidence reduces duration quality to 0.75. This episode policy and source selection require owner comparison against Apple Health before production use. Raw phone/watch step samples are not summed: `HKStatisticsCollectionQuery(.cumulativeSum)` supplies 180 days of merged daily totals. Missing totals remain unknown, not zero. All calculations use the recorded preview timezone and completed local dates, including calendar-day DST boundaries.

Local protected files cache daily step statistics and the latest 28 previews. Each preview records version, timezone, calculation time, components, support, baseline periods/counts, source, raw/reference/deviation and available sample UUIDs. An SHA-256 fingerprint covers the raw input samples and daily totals used by the preview; this is a Swift-local input fingerprint, not Python canonical serialization. Recalculation replaces the preview cache and does not retain all prior input snapshots. This is not immutable result history or historical replay certification. No personal input or output files are saved in this source repository.

Validation: 26 Swift tests cover durable storage plus analytical fixtures for nominal weights, log-HRV floors and exact component contribution expectations (1e-9 tolerance), missing components, core-only Recovery, sparse/immature references, incomplete days, support gates, circular timing, source fallback prevention, future-data isolation, stage overlap, duplicate quarantine, unknown steps and DST. This is not a complete differential parity suite against Python. Signed device build, signature verification, installation and launch passed. The physical app produced and persisted 28 previews; latest actual data correctly left composite scores unavailable while displaying daily measurements and component-specific baseline blockers. Personal values and screenshots remain outside Git. Full accessibility/performance and Apple Health total/sleep comparison remain pending.

Apple references: [statistics source merging](https://developer.apple.com/documentation/healthkit/hkstatistics), [daily statistics collection](https://developer.apple.com/documentation/healthkit/hkstatisticscollectionquery). Earlier sections below document previous implementation stages.

## Foreground durable synchronization — 2026-12-01

Current implementation supersedes the seven-day connection probe below. The owner reported 856 accessible records from that earlier probe. The new foreground sync requests read-only access to eleven supported types (HRV, resting heart rate, heart rate, sleep, steps, active energy, walking/running distance, respiration, VO₂ max, sleeping wrist temperature and workouts), pages all accessible history with `HKAnchoredObjectQuery` at 500 changes per page, and resumes each metric from its saved anchor. No time-window filter is used. Deletions remove cached records and leave UUID tombstones. A manual full-history recheck starts from a nil anchor, merges without UUID duplication, and is available after changing permissions. HealthKit does not disclose read denial; cached records can remain after access is revoked.

`FileHealthRepository` owns a persistent live dataset UUID and atomically replaces one JSON state file per metric containing records, tombstones and anchor. It is a single-writer app repository, not SQLite or a general concurrent database. Records preserve UUID, canonical extracted value/unit, dates, source bundle/version, structured device fields and supplied timezone. Workout payload currently preserves activity type and duration only; routes, workout events and full arbitrary metadata are not imported. Large-history performance remains to be measured; whole metric files are rewritten per page.

Files live in app-private Application Support, excluded from backup, with iOS complete file protection on each atomic write. No personal data is placed in the repository or transmitted. Relaunch restores local counts and covered date ranges without requesting permission. Sync runs only while requested in the foreground; keep the phone unlocked and the app open. A killed/interrupted run can resume from its last committed page. No automatic background delivery, UI history charts, daily aggregation, baseline or VITAL/Recovery calculation is implemented yet.

Validation: all 13 Swift core tests passed, including five durable-storage tests covering reopen/retry/deletion/isolation, conflict rollback, malformed storage, invalid batches and a failed disk write. Signed physical-device build and signature verification passed. End-to-end history completeness, physical storage protection attributes and multi-session HealthKit paging still require device validation; unit tests use fictional temporary files.

References: [Apple anchored query](https://developer.apple.com/documentation/healthkit/hkanchoredobjectquery), [Apple complete file protection](https://developer.apple.com/documentation/foundation/fileprotectiontype/complete).

## Apple Health foreground connection check — 2026-11-30

The current development profile and signed probe app both include the HealthKit entitlement. The app now requests read-only access on an explicit tap under Profile → Apple Health and queries HRV SDNN, resting heart rate, sleep and steps for the preceding seven days, up to 1,000 newest records per type. Counts and latest quantity samples are shown locally in memory. Authorization completion is not represented as proof of read permission; zero accessible records may mean missing data or denied access. Sleep records are not summed into sleep duration, and step samples are not presented as daily totals.

The signed device build and signature verification passed with the health usage description present. Runtime authorization and sample access still require the owner's action on the physical phone. No HealthKit write permission, clinical records, background delivery, networking, persistent storage, incremental sync or score calculation is enabled. The source generator and Windows foundation-only structural tests below describe the earlier disabled shell; their exact metadata/no-entitlement expectations no longer apply after Xcode signing and this change. Do not regenerate over the owner-configured Xcode project.

The remaining sections record the earlier foundation and first-build verification; references to disabled HealthKit there are historical.

## macOS verification — 2026-11-30

Verified with Xcode 27.2 (27B52): project/scheme discovery passed, the unsigned Debug iOS Simulator build succeeded, and all eight VitalisCore XCTest cases passed. The app was installed and launched on the iPhone 18 Pro simulator with iOS 27.2; a simulator screenshot confirmed the Ukrainian Today screen, decorative sphere, unavailable score explanation and native tabs render. The initial white launch screen resolved before the second screenshot.

This is a first-launch visual check only. Tab/sheet interaction, scrolling, landscape, Dynamic Type, VoiceOver, performance, physical iPhone signing and HealthKit remain unverified. HealthKit is still disabled. This Xcode installation exposes simulator command-line tools but no `Simulator.app` was found inside its app bundle, so opening the interactive Simulator window was not confirmed.

Physical-device follow-up: automatic development signing succeeded and the signed app passed `codesign --verify --deep --strict`. Installation on the owner's iPhone 15 Pro (iOS 27.2.1) succeeded. The initial launch was denied by device security; after the owner completed the developer-trust step, `devicectl device process launch` succeeded. This confirms installation and launch, not a full device UI/accessibility/performance review. No HealthKit capability or data access was enabled.

Provisional, replaceable SwiftUI presentation. No health data, network transport, HealthKit entitlement or live score calculation. Budget: zero. Requires macOS/Xcode for SwiftUI compilation; no successful Apple build is claimed from Windows.

## Source boundaries

- `App`: composition root and native tabs; injects an explicitly disabled HealthKit provider and volatile synthetic-only repository. Neither supplies fake dashboard measurements.
- `Features`: Dashboard consumes a presentation state; History is empty; Profile explains isolation and links to a read-only permission education screen. No data-service imports.
- `DesignSystem`: centralized theme tokens, reusable surfaces/placeholders and isolated decorative EnergySphere. Replace these files and view composition without changing storage or HealthKit contracts.
- `Core`: dependency-free Swift package with framework-independent dataset identities, read-only HealthKit interfaces and transactional repository contract. Its in-memory implementation is fictional test storage, not durable personal storage.
- `VITALIS.xcodeproj`: app target and shared scheme, local Core package, iOS 17 deployment target, no team or HealthKit entitlements. Bundle identifier is a prototype placeholder; choose an owner-controlled unique ID before provisioning.

The visual layer is not a final production design. Glass, internal emerald filaments and external halo match the current direction; Canvas approximates optical effects without a shader or downloaded image. Illumination is decorative in this shell, not a score. No red health state is invented. EnergySphere accepts tint/light/motion appearance only; any future score-to-color mapper must remain a separate presentation adapter.

Layout uses a width-capped scroll view and native TabView/NavigationStack safe areas. Background alone ignores safe areas. System text styles support Dynamic Type. No fixed dashboard height or fabricated trend is used. Canvas is hidden from accessibility; semantic score and explanatory text remain accessible. Animation uses a bounded 24 fps schedule, fixed 40 interior/36 halo particles and five filaments. Reduce Motion, inactive scenes, disappearing views and Low Power Mode pause decorative motion. There is no claim of measured battery performance or exact offscreen occlusion detection while scrolling.

## Windows checks

From repository root, with the existing Python venv:

```powershell
backend/.venv/Scripts/python.exe scripts/generate_native_project.py --check
backend/.venv/Scripts/python.exe scripts/test_native_foundation.py
```

The generator is stdlib-only and deterministic. It refuses to overwrite differing Xcode metadata. Review manual Xcode changes before regenerating; do not destroy them. Windows checks inspect structure/boundaries, not Swift syntax, Apple linking or UI rendering.

## Swift core tests (not executed on this Windows machine)

With a compatible Swift toolchain, no third-party packages:

```sh
cd native/VITALIS/Core
swift test
```

Eight XCTest cases cover namespace identity, synthetic-only writes, idempotent retry, rollback/cursor consistency, conflicting UUIDs, deletion replay, cross-dataset isolation and disabled HealthKit. They execute Swift logic; Python checks do not substitute for them. The actor test store has no disk durability and must not be used as a real HealthKit persistence implementation.

## Required macOS verification

No cloud workflow is installed or dispatched by this task. On an approved available macOS/Xcode machine or within an approved zero-spend runner allowance:

```sh
xcodebuild -list -project native/VITALIS/VITALIS.xcodeproj
xcodebuild -project native/VITALIS/VITALIS.xcodeproj -scheme VITALIS \
  -configuration Debug -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath /tmp/vitalis-derived CODE_SIGNING_ALLOWED=NO build
swift test --package-path native/VITALIS/Core
```

Select an installed simulator using `xcrun simctl list devices available`; build/run on its explicit destination and inspect 320/375/390/430-point portrait widths, landscape, largest accessibility text, VoiceOver, tab changes, scroll, explanation sheet, profile/permission navigation, Reduce Motion, Low Power Mode and background/foreground. Check render/thermal cost on an actual phone before calling the animation smooth or battery efficient.

An unsigned simulator build is not a device-installable build. For eligible Personal Team shell testing, use authorized compatible Xcode access, sign in directly, choose a unique bundle ID/team and pair/trust the physical iPhone as supported; enable Developer Mode when required. Do not place account credentials in CI. Profiles expire under Apple's free-account limits; no TestFlight/Xcode Cloud entitlement is assumed. No available free interactive cloud Mac/device-pairing path has yet been demonstrated.

HealthKit remains disabled even if the shell installs. Before enabling it in a separate task, verify capability/provisioning/signature entitlements and physical read authorization/query behavior with the owner's account. If unsupported, retain the disabled adapter and seek an owner decision; do not purchase membership automatically. Personal and imported data must never enter Git or cloud build inputs. No existing web/backend/API/database is replaced.
