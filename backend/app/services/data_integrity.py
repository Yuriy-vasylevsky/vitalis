"""Cross-record checks shared by fixtures and future ingestion boundaries."""

from collections import defaultdict
from typing import Iterable
from uuid import UUID

from app.schemas.health import (
    AIInsight, DailySummary, HealthMetric, LifestyleLog, PersonalBaseline,
    Record, SleepSession, UserProfile, WorkoutSession,
)

IDENTIFIERS = {
    UserProfile: "user_id", HealthMetric: "metric_id", SleepSession: "sleep_session_id",
    WorkoutSession: "workout_id", DailySummary: "summary_id",
    PersonalBaseline: "baseline_id", LifestyleLog: "log_id", AIInsight: "insight_id",
}


def duplicate_key(record: Record) -> tuple:
    """Same source event with changed value is a conflict, never silently averaged."""
    if isinstance(record, UserProfile):
        return (record.user_id,)
    if isinstance(record, HealthMetric):
        return (record.user_id, record.metric_type, record.measured_at, record.source,
                record.device, record.measurement_method, record.interval_start, record.interval_end)
    if isinstance(record, (SleepSession, WorkoutSession)):
        return (record.user_id, record.start_time, record.end_time, record.source)
    if isinstance(record, DailySummary):
        return (record.user_id, record.date, record.timezone, record.algorithm_version)
    if isinstance(record, PersonalBaseline):
        return (record.user_id, record.metric_type, record.window_start, record.window_end, record.algorithm_version)
    if isinstance(record, LifestyleLog):
        return (record.user_id, record.category, record.timestamp, record.source)
    if isinstance(record, AIInsight):
        return (record.user_id, record.insight_type, record.observation_period.start,
                record.observation_period.end, record.algorithm_version, tuple(sorted(record.supporting_metrics)))
    raise TypeError(f"Unsupported record type: {type(record)}")


def validate_records(records: Iterable[Record]) -> None:
    """Check IDs, natural-key conflicts, foreign keys and insight evidence ownership."""
    records = list(records)
    ids: dict[type, set[UUID]] = defaultdict(set)
    keys: dict[type, set[tuple]] = defaultdict(set)
    for record in records:
        kind = type(record)
        identifier = getattr(record, IDENTIFIERS[kind])
        key = duplicate_key(record)
        if identifier in ids[kind] or key in keys[kind]:
            raise ValueError(f"Duplicate {kind.__name__}: {identifier}")
        ids[kind].add(identifier)
        keys[kind].add(key)
    users = {record.user_id: record for record in records if isinstance(record, UserProfile)}
    metrics = {record.metric_id: record for record in records if isinstance(record, HealthMetric)}
    for record in records:
        if record.user_id not in users:
            raise ValueError(f"Orphan user reference: {record.user_id}")
        user = users[record.user_id]
        if user.is_synthetic != record.is_synthetic:
            raise ValueError("Synthetic and non-synthetic records cannot share a profile")
        if isinstance(record, DailySummary) and record.timezone != user.timezone:
            raise ValueError("Summary timezone differs from profile timezone")
        if isinstance(record, AIInsight):
            for metric_id in record.supporting_metrics:
                metric = metrics.get(metric_id)
                if metric is None or metric.user_id != record.user_id:
                    raise ValueError("Missing or cross-user insight evidence")
                if not record.observation_period.start <= metric.measured_at < record.observation_period.end:
                    raise ValueError("Evidence falls outside observation period")
