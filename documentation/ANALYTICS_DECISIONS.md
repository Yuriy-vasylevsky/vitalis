# VITALIS analytics design decisions

Decision document: `analytics-decisions-0.1.0`, 2026-11-07. Status: **proposed finalization; awaiting project-owner approval**. The owner has approved the overall architecture and mathematical direction in [ANALYTICS_SPEC.md](ANALYTICS_SPEC.md). The six decisions below resolve remaining design questions; they do not authorize implementation.

This is a documentation-only addendum. Existing schemas, datasets, application code and ANALYTICS_SPEC.md remain unchanged. If approved, this addendum controls the six scoped questions wherever the earlier draft differs. In particular, Decision 4 supersedes automatic rolling promotion of scoring baselines in specification sections 3-5; rolling descriptive windows and candidate statistics remain available. All other formulas, source separation, initialization gates and synthetic-only evaluation restrictions remain in force.

Classification: **[S]** established mathematical/statistical method; **[V]** VITALIS-specific product/engineering policy or parameter; **[C]** current data-contract constraint. An [S] method does not establish medical validity, and [V] thresholds are not clinical reference ranges. Intended algorithm version after approval is `vitalis-relative-wellness-0.2.0`, because controlled reference selection changes numerical behavior from the earlier proposed 0.1.0. No algorithm version is implemented by this document.

## Decision 1 — Recovery when optional recent activity is unavailable

### Resolution

**Publish an explicitly labeled core-only Recovery score, with renormalized primary weights, only if all four primary components and their gates pass.** Do not withhold the score solely because recent activity is unavailable. Do withhold it if any primary component fails.

Retain the specification's definitions: H is relative HRV, R relative resting heart rate, D sleep duration, G seven-night timing regularity, and L recent three-day recorded-step context. Nominal weights are H=.25, R=.25, D=.28, G=.12, L=.10. All references used must satisfy Decision 4, including validity, chronology and expiry. Current component support indices are C_i, not probabilities.

```text
full variant:
    Recovery_full = .25*H + .25*R + .28*D + .12*G + .10*L
    nominal completeness W = 1.00

core-only variant:
    Recovery_core = (.25*H + .25*R + .28*D + .12*G) / .90
    nominal completeness W = .90
    effective weights = (25/90, 25/90, 28/90, 12/90)
```

Minimum completeness is **W>=.90 plus all four mandatory components**. These conditions are conjunctive, not interchangeable. Each mandatory C_i must be >=.60 and the total evidence index must be >=.60. A component is unavailable if its current data, mature reference, provenance, reference freshness or support gate fails. Passing the weight sum alone never rescues a missing primary input.

L is available only when all three preceding daily step totals, the selected source, the matching reference and C_L>=.60 pass. Two known lag days do not become three by renormalizing the lag weights. Null, missing, invalid, stale-reference, source-conflicted or insufficient-support L produces the core-only variant. A valid measured zero is not missing. Missing L is neither assigned zero nor filled with 100 or an old value.

Evidence retains nominal weights:

```text
C_full = .25*C_H + .25*C_R + .28*C_D + .12*C_G + .10*C_L
C_core = .25*C_H + .25*C_R + .28*C_D + .12*C_G
```

Do not divide C_core by .90. Persist/report W=.90, the four-component mask, effective weights, and the reason L was unavailable. Score and evidence remain separate quantities. A failed gate produces a null numerical score with an unavailable reason, not a numerical penalty.

As an arithmetic example, H=80, R=60, D=90, G=70 gives core numerator 68.6 and Recovery_core=76.222222... . If valid L=50 is also available, Recovery_full=73.6. Losing an adverse optional component can therefore raise the numerical score without improved physiology. The interface/report must identify the variant change; no cross-variant improvement claim is permitted. Do not retroactively fill old optional components when drawing an apparently continuous comparable history. A deliberately recomputed common-mask series is a separate labeled result series with its own replay identity.

### Reasoning and classification

Weighted arithmetic means and division by the included weight sum are mathematical operations [S]. The four-component core, the .90 rule, weights, .60 support gates, allowed renormalization and comparison policy are [V]. They preserve useful core evidence without claiming complete activity coverage. Current missingness and source rules are [C].

### Unresolved risks

Optional missingness can be informative and bias the score upward or downward. The core-only autonomic/sleep proportions are 50/90 and 40/90 rather than 50% and 40%. Labels make that limitation visible but cannot remove it. User comprehension of the variant distinction needs evaluation; neither variant is clinically validated.

### Testable acceptance criteria

- With all primary gates passing and unavailable L, W=.90 and the exact core formula is used. All four primary values at 100 yield a core score of 100, while completeness remains .90.
- With valid L, W=1 and the full formula is used. The example above yields 76.222222... core or 73.6 full before display rounding.
- Removing or invalidating any primary value returns no Recovery score, even if another optional value exists.
- Two of three lag totals, C_L<.60, a stale activity reference, or a source conflict all select the core-only variant; they never produce a fabricated L.
- Equality at C_i=.60 and C_total=.60 passes; values strictly below fail. The same gates are applied before rounding.
- If the four primary C_i are each .80, C_core=.72. Adding valid L with C_L=.80 gives C_full=.80. Removing L cannot increase the evidence index.
- Different masks are stored/displayed distinctly. Score contributions sum to the score, and missing-weight metadata is not silently changed to completeness=1.

## Decision 2 — Individual-routine adherence for VITAL Score

### Resolution

Define the activity component as **similarity of recorded activity to the individual's approved routine**, not attainment of a universal exercise target. In this version the sole proxy is a valid daily `steps` total from one frozen stream. Calories, workout count/duration and steps are not interchangeable or additional hidden score inputs. Broader adherence to user-defined goals is deferred because no such goals exist in the current schemas.

Use the selected approved active 28-day step reference from Decision 4. Let B be its raw daily-step median and s=max(1.482602218505602*MAD,500 steps), retaining the specification's numeric floor. For current known x daily steps:

```text
z_steps = (x-B) / s
activity_adherence = 100 - (100/3)*clip(abs(z_steps),0,3)

A = .50*H + .50*R
S = .70*D + .30*G
VITAL = .40*A + .40*S + .20*activity_adherence
```

Both higher and lower departures reduce this component symmetrically. No higher score is awarded simply for more steps, calories or workouts. A higher habitual activity level affects the individual's reference, not a cross-person ranking. The 20% activity weight is not a medical benefit weight. Recovery's separate L remains the lagged excess-recorded-load context in the specification; do not substitute one activity formula for the other.

Current steps, H, R, D and G are all mandatory for VITAL; W_VITAL=1.00, each C_i>=.60 and C_VITAL>=.60 are required. Missing current steps means no VITAL score. Available energy/workouts do not fill the gap. All input total-interval, source, unit and reference-expiry gates remain applicable. Source selection must not switch per day to obtain a favorable value.

No weekday-specific target, prescribed minimum steps, individual calorie requirement, workout-intensity target or inferred ideal routine is introduced. A stable zero-step synthetic routine can mathematically produce adherence=100 for known zero steps. That means similarity to the reference only and must never be described as healthy inactivity. A deliberately changed exercise routine may initially lower adherence while still being beneficial for reasons the model cannot assess. Rebaselining requires Decision 4, not automatic reward-seeking adaptation.

### Reasoning and classification

Median, MAD, symmetric distance and weighted arithmetic are [S]. Selecting steps, the 500-step floor, clipping at three scaled units, symmetric utility mapping, weight .20, fixed source and full-input requirement are [V]. Missing intensity/goals/complete workout coverage and the existing canonical units are [C]. The model uses available data without manufacturing a personalized activity prescription.

### Unresolved risks

The model treats similarity as a product feature, not objective wellness. It can penalize intentional training changes, rest days, travel or normal weekday variation; steps poorly represent cycling, swimming and strength training. The initial reference may reflect an undesirable routine. A single median/MAD cannot represent every person's multimodal schedule. These limitations require plain-language labeling and later evaluation; they are not solved by calling the component adherence.

### Testable acceptance criteria

- For B=8000 and s=2000, x=8000 gives 100; x=6000 and x=10000 both give 200/3; x=2000 and x=14000 both give 0.
- Observed x=0 is processed numerically. Null/absent x yields no activity component or VITAL score. If B=0 and MAD=0, the 500-step floor prevents division by zero and known x=0 gives 100.
- Changing calorie or workout values alone cannot change this activity component, its completeness or support. A broader input snapshot hash may change; that must not be confused with a numerical score change.
- The same standardized deviation yields the same component across fictional profiles; no profile label, sex, age or absolute activity rank introduces a bonus.
- VITAL uses equivalent weights H=.20, R=.20, D=.28, G=.12, adherence=.20. Recovery is not an additional VITAL input.
- Required current activity/reference/support missingness withholds VITAL rather than renormalizing the remaining domains. An unavailable historical Recovery lag component does not itself invalidate otherwise complete current-day VITAL inputs.

## Decision 3 — Meaning of VITAL 100/100

### Resolution

For an eligible unrounded VITAL score, 100 means **the chosen model applied no personal-relative penalty to any required component**. It is the ceiling of this reference-alignment mapping. With strictly positive weights, it requires H=R=D=G=activity_adherence=100, which under these formulas means:

```text
z_HRV >= 0
z_RHR <= 0
z_sleep_duration >= 0
z_regularity <= 0
z_steps = 0
```

These are comparisons to the approved individual reference, not exact equality of every physiological value. HRV/RHR/sleep/timing use one-sided plateaus; an opposite-direction unusual change can coexist with a maximum component and a descriptive unusual-value flag. Activity adherence uses two-sided distance. The statement concerns full-precision arithmetic; a display rounded to 100.0 may correspond to a value below exactly 100 and must not be described as proof that every penalty was zero.

Required interpretation accompanying the score: **100/100 does not indicate perfect health, normal medical findings, absence of illness, optimal fitness or any medical status.** It supplies no diagnosis, prognosis, cardiovascular risk estimate, psychological stress measurement or permission to increase training. An unhealthy stable routine can be the reference. A lower score means selected personal-relative deviations were penalized, not that health deteriorated by a measured percentage.

Show score availability, active reference identity/age, component contributions, completeness and operational support separately. A numerical maximum does not imply maximum support. C=.80 is an uncalibrated support index, not an 80% probability of health or accuracy. Keep current nullable PersonalBaseline.confidence/AIInsight.confidence fields null; do not store this index in them.

### Reasoning and classification

The implication from a weighted mean of bounded components with strictly positive weights is mathematics [S]. The ceiling, one-sided plateau choices, labels, display precision and nonmedical product meaning are [V]. Confidence-field compatibility is [C]. Precise interpretation is necessary because a familiar 0-100 scale can otherwise suggest a validated health assessment.

### Unresolved risks

Ceiling saturation can obscure meaningful opposite-direction changes, and users may still read 100 as medically reassuring despite explanatory text. Personal-relative comparisons cannot detect every important condition or distinguish beneficial from harmful changes. Comprehension and labeling must be evaluated before any live-data release; the present design remains synthetic-only.

### Testable acceptance criteria

- If every required component is exactly 100, unrounded VITAL is exactly 100 within the pinned numerical tolerance. If any component is below 100, the full-precision weighted result is below 100.
- H/R/D/G can reach their plateaus without exact raw equality to baseline; test the inequalities above, including equality. Adherence reaches its mathematical maximum at zero standardized step deviation.
- Large unpenalized-direction deviations retain their descriptive unusual-value flags even when a component is 100; the score never suppresses those flags.
- A rounded display of 100.0 does not cause internal values or contribution explanations to be rewritten as exact maxima. Eligibility uses unrounded values.
- Every published result retains separate support and completeness fields. No medical-status label, percentage-health claim or diagnostic claim follows from any score.

## Decision 4 — Controlled baseline adaptation

### Resolution: immutable active references, reviewed candidates

**Scoring baselines must not roll forward automatically.** Maintain an immutable approved active reference and separate rolling candidates/descriptive windows. This is deliberately more conservative than the earlier rolling-baseline proposal. Automatic analysis may propose a candidate and highlight changes, but promotion requires an explicit, auditable project/user review decision. Elapsed time, favorable scores or sufficient samples do not constitute approval.

Keep the statistical definitions, transformations, floors and window/count rules from ANALYTICS_SPEC.md. Candidate primary references still use exactly 28*86400 elapsed UTC seconds, with whole local dates and DST-aware E. Short/long candidate descriptors use 7/90 days. Do not remove valid unusual observations to make a candidate look normal, and do not omit penalized dates from its training set. That would create a biased reference.

#### Initialization and reference selection

The first score-eligible reference must satisfy all original maturity, sample, source/epoch, quality and coverage rules, including n>=21 accepted dates and c_B>=.75 for the primary score features. It becomes active only after an explicit activation approval. In synthetic engineering evaluation, approval can be supplied as a predeclared evaluation configuration, with the same rules and no profile-label tailoring. This is not a declaration that the initial routine is healthy. Before activation, descriptive results may exist but dependent scores are unavailable.

Use a separate immutable active reference identity for each scored feature/stream/epoch, including sleep duration and timing. The proposed persistence recommendation below can represent those derived references without pretending that the current PersonalBaseline enum already supports them.

For feature i let b_i be the start of its evaluation block: T(d) for current HRV/RHR/duration/current steps, T(d-6) for seven-night regularity, T(d-3) for Recovery's prior three-day step block. Select the approved active reference whose window_end<=b_i and whose effective activation time<=b_i. Evaluation-date membership must not overlap the reference's eligible-date set, and no observation ID can be reused on both sides. Membership follows the specification: sleep belongs to its local end date even though its interval may start the previous evening; do not wrongly reject an overnight session merely because start_time precedes that date's midnight. The reference retains its original window; it is not relabeled as the latest trailing 28 days. When a newer approved reference is too recent for a lagged feature, use the prior approved reference only if it remains valid and unexpired; otherwise that feature is unavailable.

Selection is deterministic: latest effective activation time among eligible approved references, then immutable reference ID for an exact tie. A concurrent pair of different promotions for the same feature/stream/effective instant must be rejected at the write boundary rather than silently chosen by this tie rule. A reference may be superseded for future dates, never modified for old results.

Activation approval occurs at decision_at in UTC. Its effective activation time must be at or after decision_at. Evaluation blocks beginning before that instant do not acquire the new reference, even if the calculation is executed later. Therefore a newly approved timing reference does not immediately rebase the six earlier nights in a seven-night feature; its full new-block effect takes up to seven completed dates. Old results are not recalculated silently.

#### Review cadence and expiry [V]

Define the cadence origin as the first local date j whose T(j) is at or after the feature's first effective activation time. Scheduled candidate cutoffs are T(j+7*k), for positive integers k, provided the relevant 28-day window is mature and the explicit as_of permits those completed dates. Thus a midday activation does not count that partial date as a full evaluation-start date. The schedule does not reset after each promotion. The review schedule is a calendar policy; the candidate window remains an elapsed-UTC interval. A missed scheduled proposal can be recorded later with its actual proposal timestamp, but cannot fabricate historical approval or availability. Freeze each proposed candidate's inputs/statistics so later data changes produce a new proposal revision.

Define reference age_i=(b_i-reference.window_end)/86400. Age is evaluated against the earliest evaluation date, never calculation wall time. If age_i>=56 elapsed days, the reference is expired for new feature evaluations, even if a proposal is waiting for approval. There is no automatic replacement, rolling fallback or reset of its date. A mandatory expired reference withholds the score with reason `reference_review_required`; an optional L reference expiry selects the Recovery core-only variant. At age just below 56 the existing gates still apply; at exactly 56 expiry applies.

During valid retention the support formula remains the specification's C_i. Do not invent a statistical aging probability or silently decay/reinflate its sample count. Report age alongside it, and apply the explicit expiry gate. These 7-date and 56-day settings are [V] operational choices, not biological adaptation rates. The stricter expiry can create long score gaps if reviews are not performed; that is an intentional visible consequence rather than silent normalization.

#### Persistent-deviation review signals [V]

Monitor new daily observations against the **unchanged** active reference, using its original scale. Use the same eligible source/epoch, finite-value and quality rules. Define daily model-direction deviations:

```text
a_H(d) = -z_HRV(d)
a_R(d) =  z_RHR(d)
a_D(d) = -z_sleep_duration(d)
a_G(d) = (dist(session_midpoint(d),theta_anchor)-m_anchor_distance) / s_anchor_distance
```

Timing monitoring uses the known daily midpoint distance; published G still uses the separate seven-night feature. These are relative model-direction signals, not medical deterioration detectors. An observation is eligible for a monitoring date only if its field-specific q>=.75 and the original source/epoch validation passes; a missing date is not a negative observation. Monitoring can continue as an explicitly stale-reference descriptor after expiry, but cannot make an expired reference score-eligible.

Request reference review for a feature if either condition is met:

- **Persistent larger departure:** at least five distinct eligible dates in the last seven completed local dates have a_i>=1.
- **Slower sustained departure:** at least 21 eligible dates exist in the last 28 completed local dates and their median a_i>=.50.

The first condition has a fixed seven-date horizon; the second has a fixed 28-date horizon. Do not shrink horizons around missing dates. Equality at the thresholds triggers review. If coverage is insufficient, report monitoring unavailable or limited, not recovered. Once triggered, retain a review-required event until explicit disposition; falling values do not silently delete it. A new seven-date proposal is not automatic resolution of the event.

For steps use abs(z_steps) in these same persistence checks, labeled **routine change**, not an adverse health signal. Workout or calorie increases are not automatic reasons to lower a baseline or penalize health. Other unscored metrics retain descriptive context; no unsupported directionality is invented for oxygen, temperature, VO2 or cardio_recovery.

The active anchor itself never drifts between approvals, so smaller-than-threshold drift still cannot be silently absorbed. A pending review signal alone does not suppress an otherwise eligible score against an unexpired active reference: keep displaying the deviation and review status rather than normalizing it away. Expiry, invalidation and ordinary data gates still withhold results as defined. The detector is a review aid, not the safety mechanism that authorizes updates. Do not blend a candidate into the active reference with an EMA, increment the active scale to hide deviations, or restart detection against each daily rolling median.

#### Promotion and change history

Approval must record old/new reference identities, exact input snapshot and windows, old/new center and dispersion, observed support, all pending review signals, approver identity or approved synthetic evaluation configuration, reason, decision_at and effective activation time. A candidate containing sustained model-direction deviations may be selected only with explicit acknowledgment of that fact; approving it does not establish that the new routine is medically appropriate. The reviewer can decline or defer. A declined candidate does not become active because the old anchor expires.

Retain the first approved reference of an epoch as an immutable historical origin, plus every subsequent approved reference and review disposition. Future reviews show both active-to-candidate change and cumulative change from that origin to make repeated small approved shifts visible. The origin is historical context, not an eternally valid medical norm or a substitute for an expired scoring reference. Acknowledged routine changes are recorded as such; no system-generated claim of health recovery follows from rebaselining.

Changing source/device/method/time band or an explicitly changed timezone begins a new epoch and fresh initialization/activation. Do not compare protocol-incompatible epochs as physiological drift. DST in the same frozen IANA zone follows the existing UTC/local-date rules rather than automatically starting an epoch. Corrections invalidate affected references for future runs and require review/new revisions; never mutate their recorded inputs or historical results in place.

### Reasoning and classification

Median/MAD, fixed-reference standardized comparisons and medians of observed deviations are [S]. Immutable active anchors, manual/configuration activation, shadow candidates, weekly review, 56-day expiry, 5-of-7 at one scaled unit, 21-of-28 median at .50, retained review states, original-anchor comparisons and promotion governance are [V]. They prevent a persistent change from becoming normal merely because an automatic window advanced. No medical threshold or validated change-point test is claimed. Missing epoch/protocol/timezone-history fields and sleep-baseline enum support are [C] reasons persistence needs separate design.

### Unresolved risks

Reviewed adaptation adds operational burden and score gaps. Anchors can become seasonally unrepresentative, while a reviewer can still approve an undesirable reference. The detector can flag intentional schedule/training changes, miss small/oscillating changes or be biased by selective missingness. No threshold can establish disease or the appropriateness of a new routine. Cumulative-origin context may become less relevant over long periods. These tradeoffs require evaluation; a future automatic bounded-update policy would need a new explicit decision and algorithm version, not an implementation shortcut.

### Testable acceptance criteria

- Across any number of later observations, an active reference's center, scale, input IDs and window remain byte-identical until an explicit approved replacement. Rolling candidates may differ, but cannot alter scored references by themselves.
- A qualifying 28-day candidate without activation approval produces no first score. Scheduled review, complete samples and expiry do not implicitly activate it.
- Five of seven eligible daily deviations at exactly 1 trigger a persistent-departure event; four do not satisfy that rule. Missing dates never count as nonadverse evidence or reduce the seven-date horizon.
- With 21 known dates in 28 and median deviation exactly .50, slow-departure review triggers; fewer than 21 dates make that rule unavailable. A sequence below both detectors still cannot drift an active reference because promotion is never automatic.
- A slowly increasing RHR or decreasing HRV series remains compared with the original active reference despite progressively shifted 28-day candidates. Repeated approved promotions retain cumulative-origin diagnostics.
- At reference age exactly 56 days the corresponding score feature is unavailable. An older valid-looking rolling candidate is not silently substituted. L expiry alone selects core-only Recovery; a mandatory expiry withholds the relevant score.
- A promotion cannot affect an evaluation block starting before approval/effectivity, overwrite old results, cross an incompatible source epoch or clear unresolved review events without a recorded disposition.
- For seven-night regularity and three-day lag features, reference window_end and effective activation must precede the entire evaluated block. A source/timezone reset requires reinitialization rather than reusing an old reference.
- Future persistence must retain the actual selected reference ID and its original window. A frozen anchor must never be stored with a falsely advanced rolling window_end.

## Decision 5 — cardio_recovery remains excluded

### Resolution

`cardio_recovery` has **zero contribution and zero eligibility/evidence weight** in both Recovery and VITAL. Presence, absence, value, quantity of records or apparent consistency cannot change either composite's completeness, support, mask or numerical result. It cannot replace L, RHR, HRV or any other component.

Recorded bpm values may be displayed descriptively as unstandardized recorded drops under the specification's source/quality caveats. Do not infer a timed recovery test from workout average/maximum heart rate or manufacture a missing post-exercise trace. The current field name alone does not define a physiological protocol.

Before considering inclusion, a separate approved contract must define at least: the exact pre/post observation instants or elapsed recovery interval; the drop calculation and units; exercise context/workload; active versus passive recovery and relevant acquisition conditions; source/device and measurement/producer versions; sampling/quality requirements; linkage to the originating workout; comparability rules across protocols and devices; and handling of missing/conflicting values. These are future requirements, not assertions that current records contain them. Availability of metadata alone would not establish clinical validity or authorize a new weight. Inclusion requires a new specification decision, data-contract review, tests, owner approval and algorithm version.

### Reasoning and classification

Subtraction of timed heart-rate values is arithmetic [S], but the current schema does not provide the timed inputs/protocol [C]. Keeping the component excluded and setting a formal inclusion gate are [V]. It is preferable to describe a limited recorded quantity than to assign an apparently precise but incomparable contribution.

### Unresolved risks

Users may confuse the raw cardio_recovery metric with the composite Recovery name. Sparse synthetic values have no independent acquisition validity. Even a future formally described protocol may differ across devices or exercise conditions; empirical comparability remains separate from documentation completeness.

### Testable acceptance criteria

- Adding, removing or changing otherwise valid cardio_recovery observations leaves composite values, component masks, completeness and support unchanged. Snapshot/result identities may legitimately change when an entire source snapshot is retained; numerical invariance is the criterion.
- No fallback uses cardio_recovery to replace a missing required signal or optional step context.
- There is no cardio_recovery component row with a positive weight, confidence bonus or denominator credit in either score.
- Missing protocol metadata blocks any proposed future inclusion, regardless of record count; the earlier specification's hypothetical minimum counts do not override this decision.

## Decision 6 — Versioned result persistence recommendation

### Resolution

Recommend **local SQLite, immutable input snapshots, append-only calculated-result revisions, normalized component/input references, and explicit baseline-approval history**. Do not store a score as a HealthMetric, overwrite source DailySummary rows, overload AIInsight as a deterministic result container, or force sleep/timing anchors into the present PersonalBaseline metric enum. PostgreSQL and any external hosting remain deferred.

The records below are a future storage recommendation, not schema changes or implemented tables. Exact migration/API work needs separate approval. They keep scientific inputs distinct from derived outputs and allow an unavailable calculation to be stored honestly.

| Proposed record | Minimum recommended content |
| --- | --- |
| Algorithm definition | Algorithm ID/version, decision/spec version, full parameter manifest and hash, code revision/content hash, canonicalization policy version, runtime/library/tzdata versions, scoring interpretation/version |
| Input snapshot | Snapshot ID, immutable manifest/content hash, schema/generator versions where known, creation timestamp, explicit as_of/cutoff policy, declared source/timezone epochs, provenance and synthetic flag |
| Snapshot member | Snapshot ID + entity type + original entity ID as composite identity; immutable canonical record content plus its hash; no reliance on a mutable live row to reproduce old values |
| Baseline reference | Immutable reference ID and feature/stream/epoch, selected 7/28/90 window type, exact UTC start/end and eligible-date list, n/E and quality factors, raw/transformed statistics and floor settings, input snapshot links, candidate/approved role via explicit events |
| Baseline review event | Append-only proposal/approve/decline/invalidate/disposition event; prior/new reference IDs, reviewed snapshot, pending deviation signals, reason, actor or evaluation configuration, decision_at and effective activation; preserve epoch-origin relationship |
| Calculation run | Execution ID, explicit as_of, actual calculation-start/completion timestamps, algorithm definition, input snapshot, selected reference IDs, success/failure diagnostics; separate from deterministic result identity |
| Analytics result | Result ID/replay-key hash, user and result kind, target local date and frozen zone/epoch, evaluation observation periods, selected reference identities/windows, unrounded numeric value or null, availability state and reasons, nominal completeness, support index, component mask/variant, calculation run linkage, supersedes-result linkage when applicable |
| Result component | Result/component key, value or unavailable reason, unit, normalized deviation and floor flags, nominal/effective weights, contribution/lost points, support factors, exact evaluation/reference periods and anchor references |
| Result input link | Result/component/reference link to a snapshot member with its role: current observation, baseline observation, exclusion/conflict evidence, or review evidence; use explicit composite foreign keys into immutable snapshot members |

An algorithm result's observation period is not its baseline period. For example, Recovery regularity evaluates seven local dates, its recent activity evaluates three earlier dates, and its other primary components evaluate the target date. Preserve those separate half-open UTC periods and their local-date interpretations; a single broad union interval is insufficient for replay. Baseline input windows may be much older under Decision 4 and must retain their true dates.

#### Identity, chronology and idempotence

The deterministic replay key must cover user/result kind, target date, exact feature/evaluation periods, frozen zone/epoch, algorithm and parameter hashes, decision/spec version, input snapshot hash, explicit as_of, active component mask/variant and the selected approved reference/review identities. Include all policy choices affecting selection. A global snapshot hash can change because an unused record changed; this is acceptable provenance churn, not evidence that a numerical score must change.

`as_of` specifies admissible input knowledge/cutoff. `calculated_at` or run-completion time records actual execution. Do not use those interchangeably. Sessions currently lack ingestion/correction timestamps; they cannot support historical as-known-then reconstruction without retained snapshots. Retrospective replay means reconstructing a result from its saved snapshot, not proving that all those records were available on the target day. A review/approval timestamp must likewise never be synthesized from a measurement timestamp.

Retrying the exact replay key reuses the same logical result and creates an additional run audit entry if needed; execution time alone does not create a different score identity. Different inputs, references, algorithm/parameters, as_of, timezone policy or masks produce a new replay identity. A supersedes link is used only for an explicit revision of the same user/kind/target/epoch series; a new date or unrelated result is not a revision. Mark revisions and mask changes in history rather than overwriting or implying a uniform comparable series.

Keep full-precision values and support separately; retain presentation rounding as metadata. Store unavailable results as value=null with status/reasons, not sentinel 0/100. Store all nominal/effective weights so a core-only Recovery result is auditable. The existing uncalibrated confidence columns remain null; the proposed result support field is explicitly an operational index.

#### Integrity and local handling

Snapshot serialization must have an explicit versioned deterministic policy: UTF-8, fixed ordering of records and object keys, UTC ISO 8601 timestamp normalization, finite-number serialization, and pinned serializer/runtime behavior. Store the resulting immutable bytes and their SHA-256 hashes so reconstruction never depends on current live rows. Exact numeric serialization and cross-language canonicalization are implementation-design work; do not promise universal bitwise identity without a pinned policy/runtime. The specification's numerical tolerance remains applicable outside the pinned environment.

Future writes should atomically commit result, components and input/reference links or commit none. Enable SQLite foreign keys; require valid snapshot/reference membership, same-user/epoch ownership, nonfuture reference selection, and uniqueness of replay identity. An execution error is recorded as a failed run, not a fabricated wellness score. An unavailable but correctly evaluated score is a valid unavailable result. Recovery core/full variants and algorithm versions must not overwrite one another.

Store synthetic data only in the present phase; no external uploads or new paid services. Future snapshots of health records are themselves sensitive and require a separately approved retention, access, backup and deletion policy before real-data use. Append-only calculation history does not override a legitimate data-deletion requirement: deletion must remove or irreversibly render unrecoverable the relevant retained sensitive payloads, document loss of replay capability, and leave only permitted nonsensitive audit information. No encryption, clinical compliance or secure-erasure capability is claimed as implemented.

### Reasoning and classification

Versioned provenance, deterministic identity, immutable snapshots, normalized references, atomic transactions and append-only revisions are [V] engineering choices for reproducibility and reviewability, not new statistical estimators. Existing source IDs/timestamps, UTC constraints and current schema gaps are [C]. Statistical assumptions and definitions remain those of the specification; keeping their versions and inputs makes them inspectable but does not validate them.

### Unresolved risks

Snapshots increase storage and privacy exposure; input references without immutable content are insufficient, while duplicated content complicates retention/deletion. Runtime/canonicalization changes can affect bitwise replay. Corrections can invalidate many dependent results, source histories may be incomplete, and user-facing histories can become confusing across masks/versions. Exact SQL migrations, table names, retention duration, UI/API contracts and canonicalization implementation remain future work requiring approval. They do not block documenting this persistence recommendation, and none is implemented here.

### Testable acceptance criteria

- Replaying a saved snapshot with the same approved references, algorithm, parameters, zone and as_of reproduces numeric values, masks, reasons, support factors and contributions under the pinned environment/tolerance.
- Editing a live source row after snapshot creation cannot alter the saved snapshot or old result. Recalculation with corrected inputs creates a new linked revision and preserves the old record until authorized retention/deletion applies.
- Exact retries reuse one logical replay identity; actual execution timestamps remain distinct run audit values. Input/parameter/reference/mask changes create new replay keys.
- Every result/component reference resolves to an existing immutable snapshot member or reference version with matching user/epoch; raw IDs alone are not accepted as sufficient historical evidence.
- No result references an anchor whose approval/effective time or reference end is later than its feature evaluation start. All feature periods and actual selected baseline windows are reconstructible.
- A failed transaction leaves no orphaned components or result links. A missing-data result has null value and explicit reasons, never 0 or 100 by default.
- Sample cases distinguish target-day observations, the seven-night timing block, the prior three-day activity block, reference intervals, as_of and actual calculation time.
- No score is stored by modifying existing HealthMetric, DailySummary or AIInsight semantics; sleep/timing baselines are not falsely encoded as an allowed metric type.
- A deletion-policy test must demonstrate that removed sensitive snapshots are no longer replayable and that remaining audit information does not falsely advertise successful replay or retain unauthorized personal payloads.

## Consolidated design parameters and approval boundary

| Item | Decision |
| --- | --- |
| Recovery optional-activity gap | Renormalize four primary weights by .90; label core-only; W=.90; evidence is not renormalized |
| Recovery gates | All primary inputs/references, each C_i>=.60 and total C>=.60; valid optional L must also have C_L>=.60 |
| VITAL activity | Symmetric standardized distance from approved own-routine daily steps; 500-step floor; 20% nominal weight |
| VITAL completeness | All five underlying components and their support/reference gates; W=1.00 |
| 100/100 | No selected relative penalties at full precision; no perfect-health or medical-status meaning |
| Scoring reference adaptation | Immutable active anchors; explicit first activation and every replacement; no automatic rolling/blending |
| Candidate review cadence | Every seven completed local evaluation-start dates from activation-date origin |
| Reference expiry | Age from earliest evaluation start to anchor window_end; >=56 elapsed UTC days is expired |
| Persistent model-direction signal | >=5 of last 7 dates at a>=1, or >=21 known dates in 28 with median a>=.50; review only |
| cardio_recovery | Excluded from values, masks, completeness and support until a new formally approved protocol/comparability decision |
| Persistence | Local SQLite recommendation, immutable snapshots/anchors, append-only results/reviews, separate run times and replay identity |
| Current schemas and code | Unchanged; future persistence contracts/migrations and all implementation remain separate work |

Every new threshold/governance rule above is [V]. The .90/.60 gates, activity scaling, other component weights and numerical formulas retain the specification's values unless explicitly refined here. This addendum finalizes the recommended choices for owner review; it does not assert approval of these new details merely because the broader architecture was approved.

The acceptance criteria in this document are **future test requirements**, not executed tests or proof of clinical validity. Only document structure and preservation of existing project files are checked in TASK 003.1. No analytics engine, schemas, datasets, test code, package changes, SQL migration or application behavior is introduced. Await owner approval of this addendum before planning authorized implementation.
