"""Validated schema-to-row conversion; no database or AI side effects."""

import hashlib
import json

from app.models.health import (
    AIInsightRow, Base, DailySummaryRow, HealthMetricRow, InsightMetricLink,
    LifestyleLogRow, PersonalBaselineRow, SleepSessionRow, UserProfileRow, WorkoutSessionRow,
)
from app.schemas.health import (
    AIInsight, DailySummary, HealthMetric, LifestyleLog, PersonalBaseline,
    Record, SleepSession, UserProfile, WorkoutSession,
)
from app.services.data_integrity import duplicate_key

ROW_TYPES = {
    UserProfile: UserProfileRow, HealthMetric: HealthMetricRow, SleepSession: SleepSessionRow,
    WorkoutSession: WorkoutSessionRow, DailySummary: DailySummaryRow,
    PersonalBaseline: PersonalBaselineRow, LifestyleLog: LifestyleLogRow, AIInsight: AIInsightRow,
}


def to_row(record: Record) -> Base:
    # Revalidate even instances produced with model_construct/model_copy.
    record = type(record).model_validate(record.model_dump())
    data = record.model_dump()
    data["deduplication_key"] = hashlib.sha256(
        json.dumps(duplicate_key(record), default=str, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    if isinstance(record, AIInsight):
        period = data.pop("observation_period")
        data["observation_start"] = period["start"]
        data["observation_end"] = period["end"]
        data["evidence"] = [InsightMetricLink(metric_id=key) for key in data.pop("supporting_metrics")]
    return ROW_TYPES[type(record)](**data)
