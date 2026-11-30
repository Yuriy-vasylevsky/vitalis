# VITALIS deterministic analytics: mathematical specification

Status: **proposed, specification only; owner approval required before implementation**. Specification version: `analytics-spec-0.1.0`, 2026-11-07. Intended algorithm identifier after approval: `vitalis-relative-wellness-0.1.0`. No engine, score, baseline calculation, new schema, or new dataset is implemented by this document. TASK 004 is not authorized by TASK 003.

## 1. Scope, evidence and interpretation

Design a deterministic, local analytics pipeline using the actual Task 002 contracts. It must work without AI, network access, population reference ranges, diagnoses, or paid services. A future explanation layer can describe its evidence but must not alter calculations.

This document distinguishes:

- **[S] Established statistical definition or method.** Its application does not establish clinical validity.
- **[V] VITALIS design choice.** All windows, sample gates, floors, score mappings, weights, quality multipliers and release gates require owner approval and later engineering evaluation. They are not medical thresholds.
- **[C] Existing contract constraint.** Must be respected without changing schemas in this task.

Recovery and Vital Score are proposed **experimental personal-relative wellness indicators**. They describe selected patterns relative to an individual's recorded routine. They are not measurements of recovery capacity, psychological stress, disease, fitness, or overall medical health. A stable unhealthy routine can become the personal reference. A high score is not evidence that someone is medically healthy. Users must see score availability, evidence support, and limitations separately.

The inspected sources are DATA_DICTIONARY.md, ARCHITECTURE.md, TASK_002_REPORT.md, schemas/health.py, models/health.py, database/mapping.py, services/data_integrity.py, services/synthetic.py, all existing tests, and the synthetic metadata/exports. File paths below are repository-relative unless noted.

### 1.1 Contract compatibility and explicit blockers

| Existing contract | Consequence for this design |
| --- | --- |
| HealthMetric has 12 metric types and canonical units | Use those types only; do not invent RMSSD, RR intervals, sleep metric types, training load, or sensor confidence fields |
| PersonalBaseline.metric_type uses that same enum | Sleep-duration and timing baselines are derived analysis results; they cannot be stored as PersonalBaseline rows under the current schema |
| PersonalBaseline.window_days must equal elapsed UTC seconds / 86400 | Baseline storage windows below are fixed elapsed-UTC intervals, not silently redefined as local calendar intervals |
| PersonalBaseline.variability is in canonical units | Store raw-unit MAD there; do not store dimensionless log-HRV dispersion in a field labeled ms |
| Current confidence fields are nullable and uncalibrated | Keep PersonalBaseline.confidence and AIInsight.confidence null; do not silently repurpose them as the heuristic evidence index defined here |
| SleepSession has source but no device, measurement method, or event timeline | Source-only sleep provenance; no invented device identity, sleep-onset instant, or awakening count |
| WorkoutSession has no exertion, individual HR maximum, resting protocol, or collection coverage | No TRIMP, training impulse, exercise intensity zones, or inference that absent workouts mean rest |
| cardio_recovery has bpm but no recovery interval/protocol or workout foreign key | Descriptive value summaries only for now; no interpretable physiological change classification or composite contribution |
| UserProfile has current timezone and updated_at, not timezone history | Use an explicitly frozen timezone per analysis epoch; historical timezone changes cannot be reconstructed automatically |
| Sessions have no ingestion/last-correction timestamp | Frozen snapshots support retrospective replay, not proof of what was known on a historical date |
| DailySummary.data_completeness is a fixture-specific 9-slot fraction | Do not use it as a generic score completeness or baseline confidence field |

Any future persistence DTO or migration for scores, sleep baselines, stream epochs, evidence diagnostics and replay manifests is a separate approved implementation decision. Mathematical symbols below are derived quantities, not assertions that extra measured fields already exist. No demographic field is required or used to manufacture population norms.

## 2. Proposed architecture and deterministic execution

The future `analytics` package should have pure stages: eligibility and provenance selection -> daily observation views -> personal references -> HRV/cardio/sleep descriptors -> component normalization -> Recovery/Vital aggregation -> deterministic evidence explanation. These are responsibilities, not files created in TASK 003.

Inputs are a frozen set of validated records, explicit `as_of` instant, analysis timezone, stream-selection configuration, and algorithm/parameter version. Outputs conceptually include a value or explicit unavailable reason, units, date/window, supporting IDs, observation counts, coverage, quality/provenance flags, component terms and evidence index. No production output schema is introduced here.

Processing order is fixed: structural validation -> duplicate/conflict handling -> UTC cutoff -> epoch/source partition -> daily views -> eligibility counts -> reference statistics -> normalized comparisons -> score gates -> score arithmetic -> display rounding. Scores must not change because input arrays arrive in a different order.

An entire failed query is different from an empty valid dataset. Never convert an ingestion failure to zero activity or a low wellness score. Return an unavailable result with the failure reason; valid independent domains can still produce descriptors.

## 3. Time, source identity, quality and daily observation views

### 3.1 Explicit time axes [C/V]

Let Z be the frozen IANA timezone for an analysis epoch, d a local calendar date, and T(d) its local midnight converted to UTC. A local day is [T(d), T(d+1)); it can be 23, 24 or 25 elapsed hours. Store and compare actual timestamps in UTC. Do not divide local-day counts by 24-hour durations to infer missing days.

Only completed target dates are eligible: T(d+1) <= as_of. For HealthMetric also require created_at <= as_of; point measurements require measured_at <= as_of, totals require interval_end <= as_of, and sessions require end_time <= as_of. Never count the current partial local day as complete.

For a target feature using L local dates, define the evaluation set J(d,L) = {d-L+1, ..., d}, with evaluation start b = T(d-L+1). The W-day reference interval is:

```text
I(b,W) = [b - W*86400 seconds, b),   W in {7,28,90}.
D(b,W) = {j : T(j) >= b-W*86400 and T(j+1) <= b}.
E(b,W) = |D(b,W)|.
```

The reference uses only whole local dates fully inside the elapsed-UTC interval. Boundary partial dates are excluded in their entirety, even if some samples exist. E is computed, not hardcoded to W; DST can leave W-1 whole local dates. Each reference statistic carries both the exact UTC interval and E. It must never include its evaluation dates. This avoids both future leakage and overlapping current/reference windows.

For daily comparisons L=1; weekly comparisons L=7; monthly comparisons L=28. Sleep regularity uses L=7. Recovery's lagged activity uses dates d-3,d-2,d-1 and a reference ending T(d-3), as specified in section 10. A trailing 90-date context summary is separate from a 90-elapsed-day reference.

### 3.2 Stream partition and source changes [V]

A metric stream key is (user_id, metric_type, source, device, measurement_method, unit, timezone_epoch). For hrv_sdnn, resting_heart_rate, respiratory_rate, wrist_temperature and vo2_max add the derived local measurement band floor(local-hour/6), with bands [00,06), [06,12), [12,18), [18,24). These broad bands reduce obvious time-of-day mixing but do not prove standardized posture, recording duration or protocol.

Never pool different metric types, sources, devices, methods, bands, or epochs into a reference. An unknown device is an explicit unknown, not equal to any named device. Manual and imported measurements are not automatically better or worse than each other. SDNN must never be converted to, substituted by, or pooled with RMSSD.

For sleep/workouts the available identity is (user_id, source, timezone_epoch); device/method cannot be added from inference. Session provenance is therefore less informative.

Select one source stream per feature through explicit frozen configuration. If initialization has no owner selection, propose the historically eligible stream with greatest distinct eligible daily count in the preceding 28 elapsed days; ties use ascending canonical stream tuple with null encoded as an empty string. This selection is frozen for the epoch and is a [V] convenience rule, not sensor-quality validation. Do not switch sources to fill an inconvenient missing day. A deliberate source/band/timezone change starts a new reference epoch and initialization process. No cross-stream offset correction is justified by current data.

Composite scoring under this draft is restricted to labeled synthetic evaluation. Live-data release requires provenance/protocol review and a separately approved policy; current fields cannot establish acquisition comparability on their own.

### 3.3 Record eligibility and quality [C/V]

Reject invalid Pydantic records and nonfinite or wrong-unit values; preserve them in the source snapshot but exclude them from a valid analysis view with reasons. `value=null` or `data_quality=missing` supplies no observation. `suspect` supplies no score/baseline observation until resolved. A statistically unusual but otherwise valid value is not automatically suspect.

Field-specific quality weight q is 1 for complete, usable data and 0.75 for usable partial measurements [V]. Excluded values have q=0 and do not enter n. For SleepSession, missing stages alone do not lower q for a known, reconciled total duration or valid session midpoint: q=1 for those features. If duration is known but awake reconciliation is unavailable, q_duration=0.75. Timing q=1 when interval endpoints are valid; quality=suspect is still excluded. No sleep-stage imputation is allowed. Quality weights affect evidence support, not the arithmetic value or median; no weighted-median estimator is proposed.

### 3.4 Deterministic daily views [V]

| Input | Daily representative and eligibility |
| --- | --- |
| hrv_sdnn, resting_heart_rate, respiratory_rate, oxygen_saturation, wrist_temperature, vo2_max, walking_heart_rate_average | Median of eligible values in the selected stream/band for that local measurement date; at least one value; one daily representative regardless of raw sample count |
| heart_rate point samples | Arithmetic mean of eligible point samples; at least 3 samples in at least 3 distinct derived six-hour bands; otherwise no daily average for this engine. Retain sample count and occupied bands |
| steps, active_energy, basal_energy | One selected-stream daily_total whose interval exactly equals [T(d),T(d+1)); timestamp may be next midnight. Multiple conflicting/overlapping totals are unavailable, never summed or prorated |
| SleepSession | Assign by local end date. Among nonoverlapping sessions of the selected source on that date, choose longest time_in_bed_minutes as the primary-session proxy; ties: earliest UTC start, then UUID. This is not an assertion that it is the physiological main sleep. Overlapping nonidentical sessions make that source/date unavailable |
| WorkoutSession | Describe each valid session; for a date, sum known nonoverlapping session minutes by local start date. This is recorded-session time only, not complete daily physical activity. Absent sessions mean unknown real-world workout coverage |
| cardio_recovery | Median of recorded values within selected stream/date, labeled an unstandardized recorded drop; current schema cannot establish protocol comparability, so baseline comparison/classification remains blocked |

The heart-rate mean is a sparse **sample average**, not a time-weighted or 24-hour physiological average. The generator's 08/12/16/20 pattern occupies only three six-hour bands. A future engine must not copy fixture DailySummary.average_heart_rate on days failing its own sample gate. The mean has no composite weight, because sampling can reflect activity rather than resting physiology.

For daily representative quality, use the arithmetic mean of accepted contributing q values. A null does not add a zero to either value numerator or sample denominator. Raw sample count and daily representative count are separate diagnostics. No interpolation, extrapolation, gap filling or silent carry-forward is permitted.

DailySummary exports can be used as a fixture consistency cross-check, not a substitute for raw-record quality/source selection. Their rounded values, fixed sampling schedule and nine-slot completeness are not universal analytics contracts.

## 4. Baseline engine: exact mathematics

### 4.1 Estimators [S], transformation choices [V]

For n eligible daily representatives x_j in D(b,W), define the median M(x) as the middle order statistic for odd n and the arithmetic mean of the two middle order statistics for even n. No statistic exists for n=0.

```text
raw_median = M(x_j)
raw_MAD    = M(|x_j - raw_median|)
g_HRV(x)   = ln(1 + x/(1 ms))
g_HRV_inverse(y) = (1 ms) * (exp(y)-1)
g_other(x) = x, expressed in its canonical unit
y_j        = g(x_j)
mu         = M(y_j)
MAD_y      = M(|y_j - mu|)
k          = 1 / Phi_inverse(0.75) ~= 1.482602218505602
s          = max(k*MAD_y, epsilon_metric)
z(x)       = (g(x) - mu) / s
```

Median, MAD and the Gaussian-consistency scaling constant are statistical definitions. The transform, numeric floors and applying this scale to sparse wellness data are design choices. Scaling MAD does not establish a Gaussian distribution, independent samples, statistical significance or a calibrated probability. See [NIST measures of scale](https://itl.nist.gov/div898/handbook/eda/section3/eda356.htm) and [NIST outlier labeling](https://itl.nist.gov/div898/handbook/eda/section3/eda35h.htm).

Log1p is chosen for HRV only to support right-skewed, nonnegative values while keeping an explicit zero mathematically distinct from missing. The 1 ms reference makes the logarithm dimensionless and is a [V] transform parameter, not a sensor resolution claim. No HRV is recomputed from heart-rate samples: NN/RR intervals do not exist in these contracts.

For future PersonalBaseline rows: baseline_value = g_inverse(mu), median_value = raw_median, variability = raw_MAD, observation_count = n distinct accepted daily representatives, window_days=W, exact interval I(b,W), calculated_at=explicit as_of, canonical unit, algorithm_version fixed. For HRV the inverse-log median can differ slightly from the raw arithmetic even-sample median; keep both meanings explicit. Derived log mu, log MAD and floor activation belong to the replay diagnostics, not the ms variability column. Confidence remains null pending a calibrated interpretation. Sleep/timing references cannot be written as PersonalBaseline under the present enum.

### 4.2 Sample minima and numeric floors [V]

Counts refer to distinct eligible local-date representatives, not raw samples. All baseline windows exclude evaluation dates. A dash means no robust reference is offered for that metric/window in v0.1; available observations may be listed without a baseline. Counts alone do not imply precision.

| Feature | Unit for raw values | n_min, 7 days | n_min, 28 days | n_min, 90 days | epsilon for standardized comparison |
| --- | --- | ---: | ---: | ---: | --- |
| heart_rate sample average | bpm | 5 | 21 | 63 | 1 bpm |
| resting_heart_rate | bpm | 5 | 21 | 63 | 1 bpm |
| hrv_sdnn | ms | 5 | 21 | 63 | 0.05 in log1p space |
| respiratory_rate | breaths/min | 5 | 21 | 63 | 0.5 breaths/min |
| oxygen_saturation | % | — | 7 | 21 | 0.5 percentage points |
| wrist_temperature | degC | — | 10 | 30 | 0.1 degC |
| steps | count | 5 | 21 | 63 | 500 count |
| active_energy | kcal | 5 | 21 | 63 | 50 kcal |
| basal_energy | kcal | 5 | 21 | 63 | 50 kcal |
| vo2_max | mL/kg/min | — | — | 9 | 1 mL/kg/min |
| walking_heart_rate_average | bpm | 5 | 14 | 45 | 1 bpm |
| cardio_recovery | bpm | 5* | 8* | 20* | 1 bpm* |
| primary-session sleep duration | minutes | 5 | 21 | 63 | 15 minutes |
| primary-session timing reference | local clock minutes | 5 | 21 | 63 | 15 minutes for distance dispersion |

*Cardio-recovery counts and floor are proposed only for a future demonstrably standardized protocol. With current fields the comparison gate is false regardless of count; report descriptive recorded values only. No missing protocol metadata is invented.

Daily metric minima approximate 5/7, 21/28 and 63/90 accepted-date coverage [V]. Sparse-feature minima accommodate the fixture's lower cadence but are not a claim that it is an expected real sensor schedule. There are only about four weekly VO2 estimates in 28 days, so no 28-day robust VO2 reference is offered. Three isolated values do not justify a precise personal baseline. Numeric floors prevent zero/tiny MAD from creating infinite or exaggerated ratios; none is a normal/abnormal medical boundary. Floor sensitivity must be tested before release.

Eligibility requires n >= the applicable table minimum and n <= E; otherwise the reference value, scale-based deviation, and dependent component are unavailable. Short/sparse reference outputs remain explicitly descriptive and carry n, E and support diagnostics. Composite references additionally require mature 28-day history, n>=21, c_B>=0.75, and the confidence gates below. Seven-day and 90-day references are never substituted for a missing primary 28-day reference.

### 4.3 Coverage and evidence support [V]

```text
n_B = count of eligible daily representatives in D(b,W)
c_B = n_B / E(b,W), or unavailable if E=0
Q_B = mean(q_j for accepted daily representatives)
C_B = P * c_B * Q_B
```

For sparse sensors c_B is **observed-date density**, not the fraction of scheduled readings received: expected schedules are not present in the schemas. Report its meaning and n; a low density does not prove a collection fault. Daily core-score features use daily opportunities, so their coverage denominator is meaningful for the proposed daily score. Rejected/null days stay in E. Do not reduce E after observing missingness.

Provenance multiplier P [V]: 0.90 for a clearly labeled, single-version synthetic generator stream; 0.80 for a stable non-synthetic stream with nonempty device and explicit method but incomplete acquisition-protocol information; 0.60 for unknown device/source-only acquisition information. A conflicted stream has no eligible comparison. Synthetic sleep uses P=0.90 because generator identity is declared in the dataset metadata; this is reproducible scenario provenance, not confidence in real physiology. A future non-synthetic sleep stream with only source has P=0.60. Live scoring remains release-blocked under section 3.2.

These coefficients are uncalibrated operational evidence weights. **C_B is not a statistical confidence level, a probability of accuracy, or a clinical confidence measure.** Do not present 0.8 as an 80% chance of being correct. Report support as a continuous index with its factors; do not invent precision intervals or success probabilities from this formula. Autocorrelation means n is not an independent sample size.

### 4.4 Gradual initialization [V]

1. Fewer than five eligible dates: show available values/counts only; no reference/deviation/score.
2. A qualifying 7-day reference: label short-history descriptive; no combined score. Continue to show missingness and source identity.
3. A 28-day reference can be numerically descriptive at n>=21, but becomes score-eligible only when its full elapsed reference interval lies after the first observed whole-date start in that stream/epoch, c_B>=0.75, and all quality gates pass. No padding of the pre-observation part with zeros.
4. Sleep regularity uses a seven-date evaluation after its separate 28-day reference. Consequently even perfect daily data cannot produce the combined scores before approximately day 35, not day 8 or simply day 29. DST and source epochs can delay eligibility further. The exact interval/coverage gates, not an approximate day label, govern.
5. A qualifying 90-day reference is a long-context estimate. Distinguish partial observed history from a fully observed 90-day interval; current 90-day fixtures cannot provide 90 preceding days for a day-90 comparison. It is never required for the initial composite.

Source changes, unresolved timezone changes and invalidated provenance restart the affected initialization. A baseline update happens only at a completed analysis date using the explicit preceding window. No hidden population prior or borrowed other-user reference is used.

## 5. Outlier policy and temporal comparisons

### 5.1 Potential outliers [S/V]

For an eligible current value, label `unusual_relative_to_reference` when abs(z)>3.5 [V adoption of an established statistical labeling convention]. With a nonbinding floor, this is the usual scaled-MAD modified-z rule. With a binding epsilon it is a deliberately regularized heuristic, not the unmodified textbook test. Equality at 3.5 does not trigger the label.

The 3.5 convention is discussed by [NIST](https://itl.nist.gov/div898/handbook/eda/section3/eda35h.htm); its use here is not a false-alarm guarantee. Do not label disease or psychological stress. Do not remove a valid low HRV/high RHR/short-sleep value because it is unusual: that would delete the signal being investigated. Eligible unusual historical points remain in median/MAD references. Structural invalidity, suspect provenance and conflicts are separate exclusion reasons. Any manually resolved correction needs a new input snapshot and result revision.

Scoring uses z_clipped=clip(z,-3,3) [V] solely to bound contributions; raw values, unclipped deviations and flags remain in explanations. If MAD=0, report that the epsilon floor was used; equal current/reference values give z=0. No division by zero, invented variance, or infinite score is allowed. Thresholds are not progressively tightened based on the current profile's desired outcome.

### 5.2 Weekly and monthly change [S/V]

For a feature available on at least 5 of the last 7 local dates, report its recent median r_7 and compare it to a **nonoverlapping** preceding 28-elapsed-day reference ending at the start of those seven dates. For a recent 28-date view require at least 21 eligible dates and compare with a preceding separate 28-day reference. Report:

```text
delta_raw = M(current raw daily representatives) - raw_median_reference
delta_pct = 100 * delta_raw / raw_median_reference, only if reference > 0
delta_z   = (M(current transformed representatives) - mu_reference) / s_reference
```

If reference is zero, relative percent is unavailable, not infinity. Trend direction is the sign of delta_raw; a notable relative-change descriptor additionally requires abs(delta_z)>=1 [V]. These are descriptive changes, not significance tests. Do not infer a trend from merely comparing the first and last sample. A 90-date trailing median/MAD and eligible-date count provide long context when n>=63 for daily features; they may overlap shorter current views and must not be presented as an independent comparator. Sparse metrics use their table minima for their own contextual windows and are labeled sparse.

No p-values, IID standard errors, confidence intervals or causal attribution are produced in v0.1. Daily serial dependence, repeated comparisons and changing rolling references make naive significance claims inappropriate. A sustained changed routine can be absorbed by a rolling baseline; show window values and long context rather than assuming that normalization means recovery.

## 6. HRV intelligence

Inputs: HealthMetric.metric_type=hrv_sdnn, value in ms, measured_at, source, device, method, data_quality, unit, created_at; user/timezone epoch. Use the eligible daily SDNN representative and the HRV transform/reference in section 4.

Daily descriptors: raw SDNN, accepted raw sample count, n/E, raw median/MAD, log-space z, potential-outlier flag, source/time band, floor-use flag and support index. Report weekly delta_raw in ms and percent where defined, delta_z in transformed units, monthly nonoverlapping change, and 90-date long context when eligible. A null/omitted current HRV yields no daily comparison or score component, even if last week's reference is excellent.

Recording length, posture, NN filtering, exercise context and acquisition protocol are not in current schemas. Matching device/method/time band is only partial comparability. Changes across unknown protocols cannot be interpreted as physiological changes. [The ESC/NASPE HRV standards](https://www.escardio.org/static-file/Escardio/Guidelines/Scientific-Statements/guidelines-Heart-Rate-Variability-FT-1996.pdf) distinguish time-domain measures and caution against comparing different recording durations. No population HRV ranges from that source are adopted here. SDNN and RMSSD are different quantities and are never mixed.

Lower-than-personal HRV is only one experimental relative pattern. Higher HRV is not automatically better health, and HRV is not a direct measurement of psychological stress. No anxiety, stress, illness or recovery diagnosis may be generated from these descriptors.

## 7. Cardiovascular descriptors

### Resting heart rate

Use resting_heart_rate daily estimates in bpm from one selected stream/band. Baseline and change formulas are identity-transform versions of sections 4 and 5. Higher-than-personal RHR is an adverse-direction heuristic for the experimental composite, not a disease marker. A missing RHR leaves this component unavailable; no substitution by the lowest ordinary heart-rate sample is permitted.

### Sample-average heart rate

Use only daily point-sample averages passing the 3-sample/3-band gate. Contextual weekly/monthly medians use that feature's eligible dates. There is no continuous trace, rest/activity classifier, time weighting, or evidence that these averages reflect the whole day. Workout heart-rate means are session-specific and must not be pooled with daily samples or resting estimates. This feature contributes no Recovery/Vital weight.

### Cardio recovery

Known input is a recorded bpm value. A timed post-exercise drop cannot be reconstructed from WorkoutSession.average_heart_rate/maximum_heart_rate and the absence of a post-exercise trace. Existing cardio_recovery values are explicitly synthetic daily estimates without recovery-interval metadata.

Current behavior: list count and descriptive range/median of recorded values by stream, label protocol unknown, do not classify unusual physiological recovery, do not combine workout types to imply comparable tests, and do not contribute to scores. The proposed count/floor parameters in section 4 become usable only after an approved protocol-comparability contract. Absence of a value is unknown, not failed recovery. No cardiovascular diagnosis or disease-risk inference is in scope.

## 8. Sleep intelligence

Inputs: selected primary SleepSession's start/end, total_sleep_minutes, time_in_bed_minutes, awake_minutes, optional stage durations, source and data_quality. The session interval is a recorded time-in-bed interval; do not relabel its start as exact physiological sleep onset.

### 8.1 Duration and interruptions

Known duration is x_d=total_sleep_minutes, in minutes. Null stays unknown even if arithmetic involving other fields might suggest an estimate. An explicit zero remains zero; it is not a missing night. Use the raw-median/MAD reference and weekly/monthly changes from sections 4 and 5 with sleep-duration minima. Long-duration values do not receive an unlimited wellness reward.

When awake_minutes is known and time_in_bed_minutes>0, report:

```text
awake_fraction_d = awake_minutes / time_in_bed_minutes
known_sleep_fraction_d = total_sleep_minutes / time_in_bed_minutes, if total is known
```

These are recorded-session fractions, not clinically validated sleep efficiency. Weekly/monthly interruption-burden descriptors are medians of available awake fractions with 5/7 or 21/28 valid dates [V]. Unknown awake minutes do not mean uninterrupted sleep. **Number, duration sequence and timing of awakenings are unavailable**; no episode count or fragmentation index may be invented from a single total awake duration.

### 8.2 Clock regularity on a circle [S/V]

Compute a session midpoint in actual time: midpoint_UTC = start_time + (end_time-start_time)/2. Convert that instant to Z and express its wall-clock minute theta_d in [0,1440), including seconds/60. This is a time-in-bed midpoint proxy, not measured sleep midpoint. Circular distance is:

```text
dist(a,b) = min(abs(a-b), 1440-abs(a-b)) minutes
```

For the accepted timing observations in the preceding reference interval, define a circular medoid theta_B as the observed candidate minimizing sum_j dist(theta_j, candidate). Equal minima use the smallest clock minute. Circular distances and the medoid objective are statistical constructions [S]; this discrete candidate/tie convention and using this midpoint proxy are [V]. 23:55 and 00:05 are 10 minutes apart, not 1430.

Candidate clock values are evaluated once, but identical values on different dates remain separate observations in the objective and n. For baseline distances a_j=dist(theta_j,theta_B):

```text
m_a = median(a_j)
s_a = max(1.482602218505602 * median(|a_j-m_a|), 15 minutes)
r_7 = median(dist(theta_j,theta_B) for known timing in J(d,7))
z_reg = (r_7 - m_a) / s_a
```

Require at least 5 distinct timing dates out of the current 7, and a mature separate 28-day timing reference with at least 21 accepted dates. The reference ends at T(d-6), so none of the current seven nights enters it. Report current median timing distance in minutes and the reference dispersion. Larger-than-usual timing displacement is the adverse direction. Equal-or-lower displacement is not rewarded beyond the neutral score level.

This detects relative schedule displacement as well as irregularity; it is not a validated Sleep Regularity Index, and a stable shifted schedule can temporarily look displaced. A bimodal/shift-work schedule can make a single timing center misleading; the medoid tie rule ensures reproducibility, not validity for every schedule. Such schedules require a separate future model rather than a claim that this proxy captures their sleep quality. Do not use a trademarked/clinical regularity interpretation. DST in the same IANA zone is handled by actual UTC intervals and local wall-clock conversion; clock changes can still affect this descriptor and must be flagged when an evaluation/reference includes a UTC-offset transition. A zero/tiny reference spread uses the explicitly disclosed floor.

### 8.3 Stages and availability

Report stage availability separately from total-duration coverage. For a set of eligible primary sessions, the availability of stage k is count(stage_k known)/count(sessions). If there are no sessions the ratio is unavailable. To summarize stage shares use only sessions where all three stages and a positive total are known:

```text
share_k = sum(stage_k_minutes) / sum(total_sleep_minutes)
```

Do not substitute a missing stage with zero, renormalize known stages, or infer stages from total duration. If no complete-stage denominator exists, every aggregate stage share is unavailable. Shares apply to the complete-case subset, with its count displayed; they do not characterize the missing nights. Stage shares have zero composite weight.

Consumer stage estimates are not equivalent to polysomnography. The [AASM consumer sleep technology position statement](https://pmc.ncbi.nlm.nih.gov/articles/PMC5940440/) provides the relevant validation boundary; this specification imports no diagnostic criteria or recommended stage percentages. The fixture has no true sleep-stage ground truth.

## 9. Component normalization and contribution explanations [V]

Define clip(v,a,b)=min(b,max(a,v)) and penalty(a)=100*clip(a,0,3)/3. For each currently eligible component use its frozen mature 28-day reference. All component outputs are in [0,100]; 100 is the chosen reference-alignment ceiling, not a healthy/unhealthy cutoff. One adverse scaled-MAD unit subtracts 100/3 points until saturation at three units. This one-sided penalty mapping can reach the full 0-100 range without inventing a bonus for extra sleep. It is a transparent prototype mapping, not a learned or clinically validated utility function.

Let z_H be current log-HRV deviation, z_R current RHR deviation, z_D current known sleep-duration deviation, z_reg the current seven-night timing descriptor above, and z_steps,d current daily step-total deviation. Define:

```text
H = 100 - penalty(-z_H)       # lower relative HRV is adverse heuristic
R = 100 - penalty(z_R)        # higher relative RHR is adverse heuristic
D = 100 - penalty(-z_D)       # shorter relative sleep is adverse heuristic
G = 100 - penalty(z_reg)      # larger timing displacement is adverse heuristic
```

All four use adverse-direction penalties only. HRV at/above its reference, RHR at/below its reference, sleep at/above its reference, and timing within its usual pattern receive 100 without an additional bonus. Long sleep, extremely high HRV or unusually low RHR can still be labeled unusual in descriptive output; this score does not evaluate their medical meaning. A maximum component is only absence of its chosen relative penalty. It does not certify good health, optimal sleep, or physiological recovery. Directional assumptions remain unvalidated and may miss meaningful changes in the opposite direction; explanations must preserve that limit.

Each term explanation must show the raw current value or evaluated feature, canonical unit, reference median, date/window, n/E, transformed deviation, floor/quality/source flags, component value and weighted contribution. Describe arithmetic evidence (e.g. shorter than the recorded reference) rather than inventing causes such as illness or psychological stress. Do not populate AIInsight or generate AI text in this task.

## 10. Recovery indicator [V]

### 10.1 Recent physical-activity context

Use steps as a deliberately limited recorded-activity proxy, not total training load. Do not add active_energy, workout duration and steps as separate load components: they overlap and their absence does not prove inactivity. Daily active_energy already includes workout energy in these fixtures. Cycling/strength load is inadequately represented by steps; this is a known model limitation.

For Recovery on date d, require known valid step totals on all three dates d-1,d-2,d-3, one selected stable stream, and a mature 28-day step reference ending T(d-3), wholly before those dates. Standardize each of the three totals against that **same** frozen reference:

```text
z_load = 0.50*clip(z_steps,d-1,-3,3)
       + 0.30*clip(z_steps,d-2,-3,3)
       + 0.20*clip(z_steps,d-3,-3,3)
L = 100 - penalty(z_load)
```

All three totals are required for L; do not renormalize lag weights around missing dates. The 3-day lag and 0.50/0.30/0.20 weights are design choices, not a physiological recovery time constant. Activity at/below routine has L=100, meaning no excess-recorded-load penalty; this cannot distinguish inadequate activity from appropriate rest and is not a benefit claim. Higher-than-usual recorded steps provide a small recent-load context penalty, not proof of poor recovery. A high-activity person's own baseline can accommodate a high routine, so profile C is not assigned better or worse recovery by identity.

### 10.2 Explicit weights and gates

```text
w_H=0.25, w_R=0.25, w_D=0.28, w_G=0.12, w_L=0.10
available_i in {0,1}
W_R = sum(w_i * available_i)
Recovery = sum(w_i * available_i * component_i) / W_R
```

H, R, D and G are mandatory. L is optional, but when used must also have C_L>=0.60; otherwise it is unavailable. Thus W_R must be at least 0.90; missing any mandatory component returns **no score**, even if a weight sum alone would pass. Each mandatory component also requires C_i>=0.60, and total score evidence C_Recovery>=0.60. These are [V] release gates, not clinical thresholds. No short-history fallback. If any gate fails the result is null with precise reasons, not 0, 50, 100 or yesterday's score.

When L is unavailable, explicitly label a core-only variant and renormalize only the four eligible core weights, by dividing by 0.90. The missing activity component contributes neither a fabricated neutral value nor apparent evidence. This limited renormalization is a deliberate tradeoff; histories with different masks must not be compared as identical scores. Explanations show the active mask and actual normalized weights.

Nominal domains cap autonomic contribution at 50%, sleep contribution at 40%, activity at 10%. Within-domain correlation is acknowledged rather than treated as independent corroboration. In the optional-activity-missing variant the normalized domain caps become 50/90 and 40/90; disclose that shift.

## 11. Vital Score [V]

Vital Score is a separate 0-100 **personal-pattern wellness prototype**, not Recovery added to its own ingredients. It intentionally uses disjoint grouped domains to avoid reusing the same physiological evidence twice at the top level:

```text
A = 0.50*H + 0.50*R
S = 0.70*D + 0.30*G
P_activity = 100 - penalty(abs(z_steps,d))
Vital = 0.40*A + 0.40*S + 0.20*P_activity
```

P_activity describes consistency of current recorded steps relative to routine. Both higher and lower departures can reduce this domain; it is not an exercise recommendation, fitness score or evidence that routine inactivity is beneficial. Do not describe it as meeting an activity target. This conservative consistency proxy is proposed because no individual activity goals, intensity or complete training-load observations exist. Owner approval of this interpretation is essential; deferring Vital Score is preferable to presenting it as medical wellness.

Equivalent input weights are H=0.20, R=0.20, D=0.28, G=0.12, current-step consistency=0.20. Recovery is **not** another Vital input; cardio-recovery, sample-average HR, oxygen, temperature, VO2, stage ratios and lifestyle logs have no additional hidden weights. No score is multiplied by its confidence/evidence index.

All five underlying components are mandatory. Nominal available weight W_V must equal 1.00, every component must satisfy its mature primary reference and current-data requirements, every C_i>=0.60, and C_Vital>=0.60. There is no renormalized partial Vital score in v0.1. Missing current steps cannot be replaced by active_energy, workout duration or an old value. This stricter minimum makes the score comparable across its published dates, at the cost of more unavailable dates.

Reference-aligned inputs produce 100, not a claim of average population health or perfect health. A score of 100 means absence of the selected personal-relative penalties, even if a medically meaningful change exists in an unpenalized direction. The mapping can miss opposite-direction changes and penalize ordinary intentional activity changes; these are explicit reasons to keep both scores experimental. The reference-alignment ceiling produces saturation and limits discrimination among ordinary days; owner approval of that tradeoff is required.

## 12. Score completeness versus confidence/evidence

Completeness is available **nominal component weight**: W_R or W_V, with no missing-weight renormalization in the completeness number. It is distinct from baseline date coverage c_B, recent-window coverage, or the Task 002 nine-slot completeness field. Report each denominator separately.

For component i define current support c_U=n_U/E_U and Q_U as mean quality over that component's accepted current dates. E_U=1 for current HRV/RHR/duration/steps; E_U=7 for timing regularity; E_U=3 for Recovery's lagged step feature. Current missing mandatory values are unavailable, not c_U=1 based on a surviving subset. Let c_B,Q_B be the matching mature 28-day reference's factors. Then:

```text
C_i = P_i * min(c_B*Q_B, c_U*Q_U)
C_Recovery = 0.25*C_H + 0.25*C_R + 0.28*C_D + 0.12*C_G + 0.10*C_L
C_Vital    = 0.20*C_H + 0.20*C_R + 0.28*C_D + 0.12*C_G + 0.20*C_steps
```

An unavailable component contributes zero evidence; it does not contribute a numerical wellness value. C_Recovery is **not** divided by W_R: absent data cannot improve the evidence index. For its lag feature all three dates are required even though the general formula defines a fraction. Provenance P is the matching stream multiplier from section 4.3. Clipping/outlier size does not automatically lower C_i: reliable evidence of a large deviation must not be hidden by making confidence inversely related to the score.

This is an operational support index named and explained separately from the score. It is neither an estimated probability nor a statistical interval. Sample count enters through eligibility and coverage; do not multiply additional identical n/E factors and pretend they are independent evidence. Correlated H/R or duration/regularity do not justify multiplying confidence probabilities. For current nullable schema confidence fields, keep null; a future calibrated meaning or explicit support-index result contract requires approval.

No numeric uncertainty interval is proposed for a score. To establish one would require an explicitly validated measurement/error model or appropriate dependence-aware evaluation; three fictional profiles cannot provide it. The minimum 0.60 support gate, P coefficients, and quality weights are all tunable design parameters, not scientific confidence cutoffs.

For a published Recovery score, explain contribution t_i=w_i*available_i*component_i/W_R, whose sum equals the score. For Vital use the equivalent five weights. For a penalty explanation, lost_points_i=normalized_weight_i*(100-component_i); these sum to 100-score and are always nonnegative. Do not describe a high confidence index as a high wellness result.

## 13. Formal missing-data, conflict and change policy

| Situation | Required behavior |
| --- | --- |
| Null metric | Exclude from value statistics; retain null/missing reason and planned-date denominator |
| Entire absent day | No representative; stays in coverage denominator; no interpolation or carry-forward |
| Known zero | Preserve if schema-valid, including steps=0 and explicit total_sleep_minutes=0; relative percent with zero reference is unavailable |
| Incomplete sleep stages, known total | Duration/timing may remain usable; stage missingness reported separately; do not fill stages |
| Unknown total sleep, known session interval | Duration/component unavailable; timing may be usable; time in bed is not a replacement for sleep |
| Unknown awake duration | Interruption descriptor unavailable; no invented awakening count or uninterrupted-sleep claim |
| Sparse HRV | Report n and density; if reference minimum fails, no baseline/deviation/component; current HRV required on the scored date |
| Invalid structural value or suspect quality | Exclude with explicit reason; do not remove date from denominator; no numerical score for a missing required component |
| Valid statistical outlier | Keep raw data and reference membership; label unusual, use robust reference and clipped score contribution; not a diagnosis |
| Duplicate ID or semantic key, even identical repeated input | Match current strict duplicate rejection. Do not count either copy as independent evidence; affected stream/date unavailable pending resolution |
| Conflicting value under the same event key | Quarantine the affected stream/date; no last-write-wins, mean, max or silent correction |
| Near-duplicate/overlapping totals from different providers | No pooling. Select configured stream; unresolved overlaps within that stream make the date unavailable |
| Different method/device/source or HRV band | Separate references. Frozen selection; no day-by-day source fallback |
| Absent workouts | Unknown real-world coverage. Existing synthetic zero schedule may be described only as fictional schedule, never generalized to real rest |
| Timezone change with known new epoch | Freeze old Z for old results; start a new epoch/reference; do not reinterpret old records under the new profile zone |
| Timezone history unknown | Historical score is unavailable unless a frozen single-zone snapshot is explicitly supplied; do not infer travel from UTC timestamps |
| DST without changing IANA zone | Preserve actual UTC durations, compute calendar membership and E exactly, flag offset transition for timing; no automatic epoch reset |
| Insufficient primary reference | Unavailable primary component/score; optional short-history descriptors only, explicitly labeled |
| Reference exists but current input is old/missing | No daily score; old observations are not current-day evidence |
| Delayed import or correction | New frozen snapshot/revision; never silently replace historical output |
| Gate fails | Return unavailable with reasons, coverage/counts and existing descriptors; not a low score |

The batch validator currently rejects duplicates globally; a future analytics boundary must route an affected slice to explicit unavailable status without bypassing its validation. Input corruption versus source absence remain distinct states. No duplicate-resolution implementation is introduced here.

## 14. Correlation and double-counting assessment

Grouped weights are a transparent budget, not a mathematical guarantee of independence. HRV/RHR can share autonomic and acquisition effects; duration/regularity share the same sessions. Steps, active energy and workout minutes share activity, and fixture active energy explicitly already contains workout energy. Therefore there is one activity proxy per composite, no stage-fraction score, no additional average-HR contribution, and no Recovery-plus-inputs Vital aggregation.

As a read-only descriptive check of existing DailySummary exports, Pearson correlations on pairwise non-null values were:

| Pair | A: r (paired n) | B: r (paired n) | C: r (paired n) |
| --- | --- | --- | --- |
| HRV / resting HR | 0.017 (73) | -0.415 (75) | 0.118 (72) |
| Sleep minutes / HRV | -0.116 (67) | 0.648 (69) | 0.082 (66) |
| Steps / active energy | 0.516 (84) | 0.435 (84) | 0.475 (84) |

These are whole-series exploratory correlations, not adjusted effects, significance tests, clinical evidence or estimated independent information. In particular, B's imposed sleep windows drive part of its correlation, and weak A/C HRV-RHR correlation does not establish physiological independence. Pooling users with different levels could create additional spurious relationships. No weights are fitted to these three profiles, and no data-dependent weight changes are permitted in v0.1.

For traceability the check uses existing summary fields, pairwise deletion, and the standard Pearson expression [S]: r=sum((x-xbar)*(y-ybar))/sqrt(sum((x-xbar)^2)*sum((y-ybar)^2)). It is undefined if either variance is zero. This is a one-off dataset inspection, not implementation of any proposed analytics function. No evaluation scripts or executable engine were added.

## 15. Existing synthetic scenarios: evidence and validation limits

The immutable fixture has 3 users, 90 dates each and 4,594 records. Each user has 83 known sleep durations, 74 sessions with complete stages, and only 72-75 known daily HRV values. These limitations constrain how many dates could eventually satisfy score gates; this task does not calculate eligible score counts or scores.

### 15.1 Read-only scenario inspection

The following means/counts are descriptive summaries of already exported daily summaries, not algorithm performance results. All nulls were excluded without zero replacement. Dates 1-20 are 2026-07-01..20; dates 21-34 are July 21..August 3, the first designed disrupted period.

| Scenario / period | Sleep mean, minutes (n) | HRV mean, ms (n) | RHR mean, bpm (n) |
| --- | --- | --- | --- |
| A, dates 1-20 | 437.56 (18) | 50.24 (17) | 62.47 (20) |
| A, dates 21-34 | 450.64 (14) | 52.05 (10) | 63.82 (14) |
| B, dates 1-20 | 441.22 (18) | 48.31 (18) | 62.41 (20) |
| B, dates 21-34 | 343.43 (14) | 40.73 (14) | 64.85 (14) |
| C, dates 1-20 | 435.06 (18) | 59.90 (14) | 56.51 (20) |
| C, dates 21-34 | 432.21 (14) | 56.72 (11) | 57.36 (14) |

Full-history steps average 7,873.44 / 7,698.85 / 12,853.13 for A/B/C, each based on 87 known dates; recorded workout counts are 39 / 29 / 74. This confirms the designed higher-activity scenario is present. B's second disrupted period (dates 61-72) has mean known sleep 336.83 minutes (n=12), HRV 44.20 ms (n=6), and RHR 66.52 bpm (n=12). Its sparse HRV is especially important: some comparisons must be unavailable rather than producing an assumed poor score.

The proposed duration/relative-HRV/RHR descriptors have suitable inputs to distinguish B's imposed changes when their history gates pass; timing descriptors can describe the broader clock variation. A should usually be less variable in duration/timing, but random individual values can deviate. C should show higher recorded activity relative to A/B in raw context, yet its personal reference means no automatic higher or lower composite score. No profile-label ranking is an acceptance criterion.

The first B disruption starts before the strict composite warm-up is complete. This draft deliberately does not relax gates to manufacture an early Recovery/Vital result. Later windows contain some disrupted history and rolling references may partly absorb it; this is a modeling limit, not a reason to tune weights to enforce B<C<A.

### 15.2 What this fixture cannot validate

- Its HRV/RHR/sleep relations are constructed from shared latent sleep deficit and lagged scheduled workouts. Recovering those relations is partly circular, not independent validation.
- There are only three fictional people and one default seed, with bounded noise and simplified behavior. No real measurement error model, person-level generalization, clinical outcomes, calibrated labels, or causal ground truth exists.
- The main 90-date range contains no within-profile DST offset transition and no travel, source/method/device changes, or posture/recording-duration changes. Existing unit tests exercise a few DST generation boundaries but do not validate this proposed analytics math.
- No ECG/NN series, actual SDNN acquisition protocol, timed cardio-recovery protocol, stage timeline, awakening events, sleep/wake ground truth, exercise intensity, collection coverage or timezone history exists.
- Missingness is partly calendar/modulus-based and simplistic. It does not adequately cover missing-not-at-random behavior during illness, intense activity, device removal, medication changes or selective reporting.
- HR is only a few daily samples; session/energy/step relationships are simplified. Steps are a weak proxy for cycling/strength load, and workouts have at most one event/day.
- Ninety dates are insufficient for a fully observed 90-day reference followed by independent evaluation, or a proper multi-season study. The first disruption precedes composite maturity.
- Stage fractions are generated to reconcile arithmetically, not validated against polysomnography. Unknown stages and unknown total duration do not imply zero sleep.

### 15.3 Additional synthetic cases proposed, not created

Future approved fixtures should include at least 180 dates with independent perturbations and several unseen seeds; cold start and exact gate boundaries; constant/zero-MAD and quantized values; long gaps and missing-not-at-random HRV; known zero versus null steps/sleep; isolated spikes versus sustained shifts; equal-value changed IDs and conflicting duplicates; overlapping sources, cumulative intervals and cross-midnight workouts; unknown/changing devices and HRV protocols; timezone changes, DST spring/fall and 23:55/00:05 midpoint boundaries; split sleep/naps and partial stages; long/high activity with stable recovery inputs; low activity with poorer relative signals; improved sleep with missing HRV; highly correlated duplicate information; and deliberately independent signals.

These are specification requirements for later test design. No fixtures or generator parameters were changed in TASK 003.

## 16. Versioning, historical reproducibility and numerical behavior

The future replay identity must include algorithm identifier, full parameter manifest, source/schema/generator versions where present, selected stream keys and epochs, frozen Z and tzdata version, explicit as_of, input-record IDs plus canonical snapshot/content hashes, input cutoff policy, component mask, exact reference/evaluation intervals, and exclusion reasons. These are required replay metadata, not new sensor measurements or fields added in this task.

Use immutable snapshots and append-only result revisions. Fixing an old input creates a new replay identity; it must not overwrite the old score silently. A code/parameter/timezone-policy change requires a new algorithm version and explicit labeled recomputation. Histories from different algorithm versions or Recovery masks must not be presented as one comparable series without annotation. Every original result must remain reproducible using its original inputs and parameter version.

Current models lack full ingestion/correction/timezone history and score-result storage. Therefore replay can be guaranteed only from retained immutable snapshots; historical **as-known-then** results cannot be reconstructed from the present mutable records alone. Never use created_at for sessions that do not have that field or assume measured_at is arrival time. No persistence implementation is authorized here.

Future implementation should use deterministic ordering (UTC time, then canonical UUID), binary64 arithmetic, fixed versions, and the median/tie rules above. Perform gates on unrounded quantities. Keep full precision in the analysis result/manifest; proposed display rounding is one decimal for scores and two decimals for evidence indices [V]. Use decimal half-up only at the presentation boundary; formatting must not change eligibility. No random sampling, nondeterministic bootstrap or wall-clock default enters these formulas.

Floating operations/logarithms may vary slightly across runtimes. Replay bitwise equality requires a pinned runtime/math environment; otherwise compare numerical intermediates using a declared absolute tolerance of 1e-9 for dimensionless ratios/scores and scaled unit-appropriate checks [V]. Threshold equality uses the actual unrounded calculation and explicit inequalities; tests must cover both sides and equality. Dataset files remain unchanged and retain their existing SHA-256 metadata.

## 17. Future testing strategy and exact edge cases

No analytics tests were implemented or executed in TASK 003 because there is no approved engine. Existing Task 002 tests remain tests of schemas/storage/fixtures, not validation of this specification's scores. No clinical validation is claimed.

After approval, independently hand-calculated fixtures and invariant tests must cover:

1. Median of odd/even sets, raw versus log-space even-sample median, MAD scaling, zero MAD, finite epsilon and raw-unit persistence. For raw values [1,2,3,4,5], median=3 and MAD=1. This is a mathematical oracle, not computed health output.
2. All metric minima, n_min-1/n_min, sparse windows, E affected by DST, and no reference with fewer than five distinct dates. Hundreds of same-date samples must not become hundreds of baseline observations.
3. Strict reference/evaluation nonoverlap; weekly and monthly boundaries; source epoch start; inability to score before mature timing history; partial current day exclusion; HealthMetric.created_at after as_of.
4. Optional stages versus unknown total/awake minutes, zero sleep, no stages at all, complete-case stage denominators, overlapping sessions, primary-session tie order and 23:55/00:05 circular distance=10 minutes.
5. Valid outliers retained rather than erased; abs(z)=3.5 versus >3.5; clipped score terms without changing raw evidence. Missing remains missing after clipping/normalization.
6. Signed directions and plateaus: at z=0 each base component is 100; H at z=1 remains 100 and at z=-1 is 200/3; R at z=1 is 200/3; duration at z=-1 is 200/3 and at z=+1 stays 100; current steps at abs(z)=1 yield activity-consistency 200/3. Positive recent z_load=1 gives L=200/3; nonpositive load gives 100. At three adverse scaled units a component reaches 0. No health interpretation is attached to these test numbers.
7. Recovery reference-aligned=100 with all inputs, and core-only reference-aligned=100 with W_R=0.90; removing any mandatory feature yields no score. Missing L cannot increase evidence support, and mask changes are disclosed. The active contribution sum must equal the score and lost-point terms must sum to 100-score.
8. Vital reference-aligned=100; any required component missing or W_V<1 yields no score. Recovery must not be an additional Vital input. Score remains bounded in [0,100]; evidence remains [0,1] and does not scale the numerical score.
9. Every C_i and total-evidence gate at, below, and above 0.60. Current quality versus missingness, baseline coverage versus score weight coverage, and synthetic provenance versus clinical confidence must stay distinct.
10. Adding rejected/null/duplicate observations cannot improve n or completeness; adding an old observation outside the window cannot alter the result; permuting input order cannot change it. Changing a source cannot silently reuse the old baseline. No fallback to an unselected source occurs.
11. Frozen snapshots reproduce result/mask/reasons under the same version. Corrected data creates a distinct revision; unknown timezone history and missing session arrival timestamps do not create false historical certainty.
12. Profile scenarios have explicit availability results; assert individual metric changes where signal is known, not a universal rank of profiles. Reserve unseen seeds/longer fixtures for engineering evaluation. No fitting and checking weights on the same three users.

Potential statistical failure modes include serial dependence, selective missingness, protocol shifts, outlier masking, regression to the mean, seasonal/circadian effects, overlapping derived features, baseline adaptation to a prolonged adverse routine, floor domination, score saturation, complete-case selection bias and correlations induced by the synthetic generator. None is resolved by assigning a confidence percentage. Sensitivity evaluation must vary the chosen windows, floors, weights and missingness patterns before any product release; no tuning to force a desired profile ranking is acceptable.

## 18. Parameter register and owner approval checklist

All constants appearing in formulas are classified here or at their defining table. Numeric values below are proposals; no product behavior is activated by this document.

| Parameter / policy | Proposed value | Classification / reason |
| --- | --- | --- |
| Reference windows | 7,28,90 elapsed UTC days | [V]; supplied candidate horizons, exact storage compatibility [C] |
| Day/date rules | Completed local dates; whole-date reference containment | [V] boundary policy; UTC storage and field names [C] |
| Core recent windows | Daily L=1, weekly L=7, monthly L=28 | [V]; nonoverlap is required to avoid leakage |
| Median, MAD, arithmetic mean, circular distance/medoid, Pearson formula | Definitions in sections 4,8,14 | [S]; using these estimators for these features is [V] |
| MAD scaling k | 1/Phi_inverse(.75), about 1.482602218505602 | [S] Gaussian consistency; no Gaussian assumption/clinical inference implied |
| HRV transform | ln(1+x/(1 ms)) | [V] application of a standard log1p transform |
| Per-feature n minima and epsilon floors | Every value in section 4.2 | [V], no medical reference ranges |
| Composite baseline maturity | Full 28-elapsed-day history; n>=21; c_B>=.75 | [V]; no 7/90-day fallback |
| Source/time band | Frozen source; six-hour bands for selected metrics | [V]; cannot establish missing protocol metadata |
| Default stream tie | Greatest historical accepted-day count, then canonical tuple | [V], initialization only; not a quality hierarchy |
| HR sample gate | >=3 samples in >=3 six-hour bands | [V]; sparse-sample mean only |
| Sleep choice/timing | Longest bed interval; earliest-start/UUID ties; candidate circular-medoid ties smallest minute | [V]; not physiological sleep-onset knowledge |
| Current timing and stage rules | >=5 of 7 timing dates; stage shares on complete positive-total sessions only | [V]; stage fields/unknowns [C] |
| Quality weights | complete 1; usable partial .75; excluded 0, with duration/timing field exception | [V] operational support |
| Provenance weights | synthetic .90; named stable stream .80; unknown/source-only .60 | [V], not calibrated reliability |
| Outlier label | abs(z)>3.5 | [V] adaptation of [S] modified-z convention, no automatic deletion |
| Notable trend | abs(delta_z)>=1 | [V] descriptive label, not significance |
| Component range and mapping | penalty(a)=100*clip(a,0,3)/3; reference-alignment ceiling 100; score 0..100 | [V], transparent arbitrary prototype scale; ceiling is not perfect health |
| Recovery lags | 3 full prior dates; .50/.30/.20; all required if activity used | [V], no physiological time constant claim |
| Recovery component weights | .25/.25/.28/.12/.10 | [V]; four mandatory, activity optional |
| Recovery completeness | W_R>=.90 plus mandatory-feature gates | [V]; explicit core-only mask when activity missing |
| Vital domain weights | .40 autonomic, .40 sleep, .20 current-step consistency | [V]; underlying weights .20/.20/.28/.12/.20 |
| Vital completeness | W_V=1 and all five underlying features required | [V], no partial-score variant |
| Evidence gates | Every mandatory C_i>=.60; total index>=.60 | [V], neither probability nor clinical confidence |
| Display and numerical checks | Score 1 decimal; index 2 decimals; 1e-9 dimensionless replay tolerance outside pinned bitwise environment | [V]; gates use full unrounded arithmetic |
| Publication | Synthetic-only experimental evaluation until further release review | [V]; no clinical validation or diagnostic claims |

Owner decisions required before implementation:

- Approve the meaning and names of Recovery/Vital as experimental personal-relative indicators, including reference-alignment ceiling=100, saturation, one-sided penalties and the risk of a stable unhealthy reference; alternatively defer one or both scores.
- Approve all [V] parameters, conservative sample gates, delayed initialization, one-sided sleep/lagged-activity penalties, and symmetric Vital activity-consistency interpretation.
- Approve grouped weights, Recovery's optional-activity variant and its comparison limitations, and Vital's all-input requirement. No score will be promised for every fixture date.
- Approve operational evidence indices with explicit non-probability wording; keep current confidence fields null until a separate calibrated meaning is agreed.
- Resolve future persistence for sleep/timing references, score diagnostics and immutable replay manifests without pretending current schemas already support them; decide timezone/provenance history policy before live ingestion.
- Keep cardio_recovery descriptive until acquisition protocol is actually representable and verified. Do not substitute RMSSD or infer missing sensor data.
- Approve an implementation/testing task and additional synthetic cases separately. TASK 004 must not begin merely because this specification exists.

## 19. TASK 003 verification record

Only this specification document is a deliverable. Existing schemas, engine code, synthetic files, metadata, dependency manifests and tests are not edited. Read-only fixture counts, pairwise correlations and period means informed sections 14-15; no proposed score, baseline engine, normalization implementation or medical inference was run. Mathematical test oracles above are design examples, not claims of executed future tests.

The Task 002 report records 76 passing tests; this suite was not rerun for a documentation-only task. TASK 003 does not reinterpret those tests as analytics validation. SHA-256 comparison confirmed all 65 pre-existing project files were byte-identical, including schemas, datasets and tests. Document heading, code-fence balance and whitespace checks passed; these are document checks, not analytics tests. The new document is the only added project artifact. No health data was uploaded, no package installed, no commit/push or external publication performed.
