# Data dictionary

Contract version 2.0, implemented in `backend/app/schemas/health.py`. This replaces the Task 001 draft vocabulary (`record_id`, `subject_id`, `recorded_at`, `metric`) with entity-specific identifiers, `user_id`, `measured_at`, and `metric_type`. No existing observations required migration: Task 001 contained no health records.

## Shared conventions

All entity identifiers and references are UUIDs. Every entity includes `source` (enum: `synthetic`, `manual`, `imported`) and `is_synthetic` (boolean, defaults false). These fields must agree: a synthetic source requires true and a non-synthetic source requires false. Only synthetic records are generated; the other enum values reserve future provenance, not implemented integrations.

Timestamps require an explicit offset; naive timestamps and numeric epoch shortcuts are rejected. Offset-aware inputs normalize to UTC and JSON uses ISO 8601 with Z. Dates are calendar dates, not timestamps. Nullable fields accept JSON null; null and absent observations are never substituted with zero. Sensitive profile fields can be omitted. Units are canonical storage units regardless of preferred display units.

Measurements use finite binary64 floats, suitable for noisy engineering fixtures; these are not exact financial quantities. Steps are numerically integral; daily-summary steps use integer JSON values. Numeric strings, booleans, NaN and infinity are rejected as measurements. Physical/structural checks do not define medical reference ranges. Most measurements have no clinical upper/lower bounds; arbitrary physiological values are not certified as medically valid by schema validation.

Unknown fields are rejected. Pydantic records are frozen at field-assignment level; nested list contents are not deeply immutable. Revalidate records at a write boundary, including objects created via model_copy/model_construct.

## User Profile

Grain: one profile per fictional user. Table: `user_profiles`.

| Field | Type | Meaning / constraint |
| --- | --- | --- |
| user_id | UUID | Primary key |
| date_of_birth | date, nullable | Optional; cannot follow profile creation date |
| biological_sex | string, nullable | Optional, user-provided text; no inference; maximum 100 characters |
| height_cm | number, nullable | Optional positive height in cm |
| weight_kg | number, nullable | Optional positive current profile weight in kg; not a weight history |
| timezone | string | Valid IANA zone, e.g. Europe/Kyiv; Windows uses tzdata |
| preferred_units | enum | metric or imperial; does not change storage units |
| created_at | UTC timestamp | Profile creation |
| updated_at | UTC timestamp | Must be at or after created_at |

All four sensitive biological fields are null in the generated profiles. Folder names identify fictional scenarios; no real names or demographics are used.

## Health Metric

Grain: one metric observation or one explicitly bounded total, distinguished by method and interval. Table: `health_metrics`.

| Field | Type | Meaning / constraint |
| --- | --- | --- |
| metric_id | UUID | Primary key |
| user_id | UUID | Profile foreign key |
| metric_type | enum | See canonical unit catalog |
| value | number, nullable | Null requires data_quality=missing; observed zero is allowed where meaningful |
| unit | string | Must match metric_type exactly |
| measured_at | UTC timestamp | Observation instant; daily totals use interval end |
| source | enum | Required shared provenance |
| device | string, nullable | Generator label, never an actual Apple Watch claim |
| measurement_method | enum | point_sample, daily_total, daily_estimate, session_summary |
| data_quality | enum | complete, partial, missing, suspect; record quality, not daily coverage |
| created_at | UTC timestamp | At or after measured_at |
| interval_start | UTC timestamp, nullable | Required for daily totals; inclusive boundary |
| interval_end | UTC timestamp, nullable | Required for daily totals; exclusive boundary; start < end <= measured_at |

Both interval endpoints must be provided together. Steps and energy require daily_total and explicit bounds. Other metrics cannot use daily_total. The current generator emits one non-overlapping local-day interval for each total; a future ingestion layer must reconcile overlapping providers before summing.

| metric_type | Canonical unit | Integrity checks / fixture frequency |
| --- | --- | --- |
| heart_rate | bpm | Positive; 4 planned samples/day, with some absent slots |
| resting_heart_rate | bpm | Positive; one daily estimate |
| hrv_sdnn | ms | Nonnegative; one planned daily estimate, some omitted or null |
| respiratory_rate | breaths/min | Positive; one daily estimate |
| oxygen_saturation | % | 0..100 percentage; every 3 days |
| wrist_temperature | degC | Above absolute zero; every 2 days; surface temperature, not core temperature |
| steps | count | Nonnegative integral count; one local-day total |
| active_energy | kcal | Nonnegative; one local-day total including workout energy |
| basal_energy | kcal | Nonnegative; one local-day total |
| vo2_max | mL/kg/min | Positive; weekly fictional estimate |
| walking_heart_rate_average | bpm | Positive; weekday fictional estimate |
| cardio_recovery | bpm | Nonnegative fictional heart-rate drop on workout days; not Recovery Score |

Frequency is a generator design, not an Apple sensor capability. daily_estimate and session_summary values are not interchangeable with raw beat-to-beat signals. No real RR intervals, oxygen readings, or device measurements are present.

## Sleep Session

Grain: one overnight interval. Table: `sleep_sessions`. Summaries assign sleep to the local wake date.

| Field | Type | Meaning / constraint |
| --- | --- | --- |
| sleep_session_id | UUID | Primary key |
| user_id | UUID | Profile foreign key |
| start_time | UTC timestamp | Session start |
| end_time | UTC timestamp | Must follow start_time |
| total_sleep_minutes | number, nullable | Nonnegative known sleep; cannot exceed time in bed |
| time_in_bed_minutes | number | Positive elapsed interval in minutes |
| awake_minutes | number, nullable | Nonnegative; when total is known, awake + total equals time in bed |
| rem_minutes | number, nullable | Nonnegative known REM stage duration |
| core_minutes | number, nullable | Nonnegative known core stage duration |
| deep_minutes | number, nullable | Nonnegative known deep stage duration |
| source | enum | Shared provenance |
| data_quality | enum | complete requires all duration fields; partial permits missing details; missing is represented by no session |

Known stages cannot exceed known sleep or remaining time in bed. When all stages and total are known, they reconcile within 1e-6 minutes. Partial stages are not imputed and are not rescaled to total. Some whole sessions are absent. No clinical sleep classification is performed.

## Workout Session

Grain: one workout interval. Table: `workout_sessions`.

| Field | Type | Meaning / constraint |
| --- | --- | --- |
| workout_id | UUID | Primary key |
| user_id | UUID | Profile foreign key |
| workout_type | enum | walking, running, cycling, strength, yoga |
| start_time | UTC timestamp | Session start |
| end_time | UTC timestamp | Must follow start_time |
| duration_minutes | number | Positive elapsed interval in minutes; matches timestamps |
| active_energy | number, nullable | Nonnegative kcal; already included in known daily active_energy |
| average_heart_rate | number, nullable | Positive bpm when known |
| maximum_heart_rate | number, nullable | Positive bpm; cannot be below known average |
| source | enum | Shared provenance |

Missing energy/heart rate is null, not zero. The generator has at most one workout per local day. Daily assignment uses start date; cross-midnight splitting is a future ingestion decision.

## Daily Summary

Grain: user + local date + timezone + algorithm_version. Table: `daily_summaries`. These are explicitly derived fixture aggregates, not a production analytics engine.

| Field | Type | Meaning / constraint |
| --- | --- | --- |
| summary_id | UUID | Primary key |
| user_id | UUID | Profile foreign key |
| date | date | Local calendar date |
| timezone | string | Zone snapshot; batch validator requires profile agreement |
| average_heart_rate | number, nullable | Arithmetic mean of available point samples, bpm, rounded to 2 decimals; not continuous/time-weighted HR |
| resting_heart_rate | number, nullable | Available daily estimate in bpm |
| average_hrv | number, nullable | Mean available daily HRV estimate in ms; fixture has at most one |
| sleep_duration | number, nullable | Known total sleep minutes on wake date; no session/unknown total stays null |
| steps | integer, nullable | Available daily total, count |
| active_energy | number, nullable | Available daily total, kcal; do not add workout energy |
| workout_duration | number, nullable | Sum of fixture workout minutes by start date; zero means no scheduled fictional workout |
| data_completeness | number | Fraction 0..1, rounded to 4 decimals; not confidence or medical quality |
| generated_at | UTC timestamp | After the summary's local calendar day |
| algorithm_version | string | fixture-summary-v1 |

Completeness denominator is exactly 9 planned core slots: four HR samples, RHR, HRV, steps, active energy, and known sleep duration. Only known values count; missing stage detail does not remove a known total sleep slot. Other metrics and lifestyle entries do not enter the denominator. Real-world workout absence would need collection coverage; this fixture's known schedule is not such evidence.

## Personal Baseline

Grain: user + metric + explicit window + algorithm version. Table: `personal_baselines`. Schema and storage only; no baseline records or algorithm are generated.

| Field | Type | Meaning / constraint |
| --- | --- | --- |
| baseline_id | UUID | Primary key |
| user_id | UUID | Profile foreign key |
| metric_type | enum | Canonical metric catalog |
| unit | string | Canonical metric unit |
| baseline_value | number | Finite reference statistic; exact estimator must be defined by future algorithm_version |
| median_value | number | Finite median; can be fractional even for step counts |
| variability | number | Nonnegative dispersion in metric units; future algorithm must define estimator |
| observation_count | integer | Positive number of accepted observations, not necessarily number of days |
| window_days | integer | Positive elapsed UTC days, matches explicit interval |
| confidence | number, nullable | Optional 0..1; remains unknown until a calibrated method exists |
| window_start | UTC timestamp | Inclusive observation boundary |
| window_end | UTC timestamp | Exclusive boundary, follows start |
| calculated_at | UTC timestamp | At or after window_end |
| algorithm_version | string | Required future calculation/estimator version |

Measurement physical bounds also apply to baseline and median values, but step averages/medians may be fractional. This fixed elapsed-day window differs from local calendar dates across DST; a later algorithm must choose and version its convention.

## Lifestyle Log

Grain: user + category + timestamp + source. Table: `lifestyle_logs`.

| Field | Type | Meaning / constraint |
| --- | --- | --- |
| log_id | UUID | Primary key |
| user_id | UUID | Profile foreign key |
| category | enum | caffeine, alcohol, hydration, nutrition, mood, stress, fatigue, medication, custom_habit |
| value | number, nullable | Nonnegative finite quantity or unknown response |
| unit | string | Explicit category-compatible unit |
| timestamp | UTC timestamp | Event/log instant |
| notes | string, nullable | Optional text, maximum 2000 characters; synthetic notes only in fixtures |

Caffeine uses mg, alcohol g, hydration mL, nutrition kcal. Mood/stress/fatigue use integral score_1_5 (1..5), a fictional ordinal response scale, not a validated clinical instrument. Medication/custom_habit require an explicit caller-defined unit; no dosage interpretation or recommendation exists. Generator covers hydration, caffeine, and fatigue only; all nine categories are supported by schemas.

## AI Insight

Grain: user + type + observation period + evidence set + algorithm version. Tables: `ai_insights` and `insight_metric_links`. Contract only; no AI inference or insight generation.

| Field | Type | Meaning / constraint |
| --- | --- | --- |
| insight_id | UUID | Primary key |
| user_id | UUID | Profile foreign key |
| insight_type | enum | observation or hypothesis |
| title | string | Nonempty short label |
| description | string | Nonempty narrative, maximum 4000 characters |
| supporting_metrics | UUID list | Nonempty unique evidence references; normalized to link-table rows |
| observed_facts | string list | Nonempty list reserved for observed facts |
| hypotheses | string list | Separate unverified interpretations; empty for observation; nonempty for hypothesis |
| confidence | number, nullable | Optional 0..1; no fabricated confidence is generated |
| observation_period | object | start/end aware UTC timestamps; half-open interval, start < end |
| generated_at | UTC timestamp | At or after observation period end |
| algorithm_version | string | Required producer version |

Batch integrity checks require evidence to exist, belong to the same user, and fall inside the period. Structural separation does not prove that narrative text is factual; any future AI needs evidence-level evaluation. ORM stores period endpoints as observation_start/end, facts/hypotheses as JSON text arrays, and supporting metric membership as a normalized many-to-many association with composite primary key.

## Relationships, layers and duplicates

Every observation, session, summary, baseline, log, and insight belongs to one profile. Each profile has zero or more of each. Each insight references one or more metrics; a metric can support multiple insights. Batch validation checks user ownership and synthetic status; SQLite foreign keys are explicitly enabled by the engine factory.

- **Raw:** none supplied. The generator's latent scenario values are not a device export and are not public measurements.
- **Normalized:** canonical-unit HealthMetric, SleepSession, WorkoutSession, LifestyleLog and profile records. Some metrics are already estimates/totals, as the method/interval declares.
- **Aggregated:** DailySummary derived only from exported known fixture records, without imputation or double-counting energy.
- **Derived, reserved:** PersonalBaseline and AIInsight contracts, not populated datasets.

UUID primary keys detect repeated identifiers. `validate_records` additionally rejects semantic duplicates/conflicts: metrics use user/type/UTC instant/source/device/method/interval; sleep/workout use user/start/end/source; summaries and baselines use the grains above; logs use user/category/instant/source; insights include the sorted evidence set. The implementation intentionally flags a changed value under the same event key as a conflict rather than silently averaging or overwriting it. Different devices/sources are distinct; near-duplicates or overlapping intervals across sources need a future reconciliation policy.

`to_row` revalidates a schema and stores a SHA-256 canonical semantic key in a unique non-null deduplication_key column per entity table, preventing mapped duplicates across transactions even with nullable fields. This technical column is not an extra health measurement. Profile-sensitive values remain in optional profile columns. No generic unvalidated JSON health payload column is used. Current scope provides mappings and a local engine, not migrations, a persistent import API, or a write service. Direct raw SQL/ORM writes can bypass domain validation and are not a supported ingestion boundary; callers must use schemas, batch validation, and the mapping adapter.

## Synthetic artifact contract

The 19 JSON files comprise six files per fictional profile plus metadata.json. Default seed is 20261107; range is 2026-07-01 through 2026-09-28 inclusive, 90 local calendar dates per profile. Sleep intervals can begin before the first date and daily total endpoints extend to next midnight. Profile creation is the prior day; summary generation is five minutes after local midnight. These boundary timestamps are expected, not extra history days.

Profile A has a stable routine, B has planned shorter/irregular sleep windows (zero-based days 20..33 and 60..71), and C has higher activity. Noise and lagged workout effects produce non-deterministic relationships between individual measurements while the full generator remains seed-reproducible. None represents a diagnosis. Device labels explicitly identify a generator. metadata.json records method, units, frequencies via this catalog, missingness, counts, date basis, limitations, and SHA-256 hashes for all data files. No real personal data or external data service is used.
