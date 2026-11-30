// Generated from backend OpenAPI. Edit the server DTO or generator, not this file.
export type BaselineDTO = { "id": string; "window_start": string; "window_end": string; "reference": number | null; "unit": string | null; "count": number; "mature": boolean };

export type ComponentDTO = { "name": string; "value": number | null; "raw_value": number | null; "unit": string | null; "reason": string | null; "support": number; "reference": number | null; "deviation": number | null; "effective_weight": number | null; "contribution": number | null; "lost_points": number | null; "period_start": string | null; "period_end": string | null; "baseline": BaselineDTO | null; "provenance": ProvenanceDTO | null };

export type DashboardDTO = { "profile": ProfileDTO; "date": string; "date_basis": "latest_persisted" | "explicit"; "scores": DateEntryDTO; "domains": DomainDayDTO };

export type DateEntryDTO = { "date": string; "state": "recorded" | "no_persisted_result"; "records": (ScoreDTO)[]; "selected": Record<string, string | null>; "ambiguous": (string)[]; "selection_basis": string };

export type DomainDTO = { "profile_id": string; "domain": "sleep" | "activity" | "heart" | "all"; "start_date": string; "end_date": string; "days": (DomainDayDTO)[]; "next_cursor": string | null };

export type DomainDayDTO = { "date": string; "timezone": string; "epoch": string | null; "input_as_of": string | null; "state": "recorded" | "no_persisted_result"; "measurements": (MeasurementDTO)[]; "sleep": (SleepDTO)[]; "workouts": (WorkoutDTO)[]; "summary": SummaryDTO | null; "components": (ComponentDTO)[]; "calculation_ids": (string)[] };

export type ErrorDTO = { "error": ErrorDetailDTO };

export type ErrorDetailDTO = { "code": string; "message": string };

export type HealthDTO = { "status"?: "ok"; "database_schema"?: 2; "mode"?: "synthetic-development" };

export type HistoryDTO = { "profile_id": string; "start_date": string; "end_date": string; "calendar": (HistoryDateDTO)[]; "records": (ScoreDTO)[]; "next_cursor": string | null };

export type HistoryDateDTO = { "date": string; "state": "recorded" | "no_persisted_result" };

export type MeasurementDTO = { "id": string; "metric": string; "date": string; "measured_at": string; "value": number | null; "unit": string; "quality": string; "provenance": ProvenanceDTO; "basis"?: "persisted_measurement" };

export type ProfileDTO = { "id": string; "name": string; "scenario": string; "timezone": string; "units": string; "is_synthetic"?: true; "first_date": string; "last_date": string; "provenance": string };

export type ProfilesDTO = { "profiles": (ProfileDTO)[]; "mode"?: "synthetic-development" };

export type ProvenanceDTO = { "source": string; "is_synthetic"?: true; "device"?: string | null; "measurement_method"?: string | null; "measurement_band"?: string | null; "epoch": string };

export type ScoreDTO = { "calculation_id": string; "supersedes": string | null; "kind": "recovery" | "vital"; "target_date": string; "timezone": string; "epoch": string; "algorithm_version": string; "baseline_version": string; "observation_start": string; "observation_end": string; "calculated_at": string; "input_as_of": string; "status": "available" | "unavailable"; "value": number | null; "variant": "full" | "core_only" | "all_components"; "reasons": (string)[]; "completeness": number; "support": number; "support_label": string; "explanation": string; "interpretation": string; "components": (ComponentDTO)[]; "is_synthetic"?: true };

export type ScoresDTO = { "profile_id": string; "start_date": string; "end_date": string; "days": (DateEntryDTO)[]; "next_cursor": string | null };

export type SleepDTO = { "id": string; "date": string; "start": string; "end": string; "total_minutes": number | null; "in_bed_minutes": number | null; "awake_minutes": number | null; "stages": SleepStagesDTO; "provenance": ProvenanceDTO; "basis"?: "persisted_session" };

export type SleepStagesDTO = { "rem_minutes": number | null; "core_minutes": number | null; "deep_minutes": number | null };

export type SummaryDTO = { "date": string; "steps": number | null; "active_energy": number | null; "workout_minutes": number | null; "basis"?: "persisted_fixture_summary"; "source": string };

export type WorkoutDTO = { "id": string; "date": string; "start": string; "end": string; "type": string; "duration_minutes": number; "active_energy": number | null; "provenance": ProvenanceDTO; "basis"?: "persisted_session" };
