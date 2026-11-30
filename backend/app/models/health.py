"""Typed SQLAlchemy storage model; writes must pass Pydantic and batch integrity checks."""

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator[datetime]):
    """SQLite stores naive UTC; Python callers always receive aware UTC."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Any) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Naive database timestamps are forbidden")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Any) -> datetime | None:
        return value.replace(tzinfo=UTC) if value is not None else None


class Base(DeclarativeBase):
    pass


class Provenance:
    source: Mapped[str] = mapped_column(String(30))
    is_synthetic: Mapped[bool] = mapped_column(Boolean)
    deduplication_key: Mapped[str] = mapped_column(String(64), unique=True)


class UserProfileRow(Provenance, Base):
    __tablename__ = "user_profiles"
    user_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    biological_sex: Mapped[str | None] = mapped_column(String(100))
    height_cm: Mapped[float | None] = mapped_column(Float)
    weight_kg: Mapped[float | None] = mapped_column(Float)
    timezone: Mapped[str] = mapped_column(String(100))
    preferred_units: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    metrics: Mapped[list["HealthMetricRow"]] = relationship()
    sleep_sessions: Mapped[list["SleepSessionRow"]] = relationship()
    workouts: Mapped[list["WorkoutSessionRow"]] = relationship()
    summaries: Mapped[list["DailySummaryRow"]] = relationship()
    baselines: Mapped[list["PersonalBaselineRow"]] = relationship()
    lifestyle_logs: Mapped[list["LifestyleLogRow"]] = relationship()
    insights: Mapped[list["AIInsightRow"]] = relationship()


class HealthMetricRow(Provenance, Base):
    __tablename__ = "health_metrics"
    metric_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("user_profiles.user_id"), index=True)
    metric_type: Mapped[str] = mapped_column(String(50))
    value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(30))
    measured_at: Mapped[datetime] = mapped_column(UTCDateTime(), index=True)
    device: Mapped[str | None] = mapped_column(String(500))
    measurement_method: Mapped[str] = mapped_column(String(30))
    data_quality: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime())
    interval_start: Mapped[datetime | None] = mapped_column(UTCDateTime())
    interval_end: Mapped[datetime | None] = mapped_column(UTCDateTime())


class SleepSessionRow(Provenance, Base):
    __tablename__ = "sleep_sessions"
    sleep_session_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("user_profiles.user_id"), index=True)
    start_time: Mapped[datetime] = mapped_column(UTCDateTime())
    end_time: Mapped[datetime] = mapped_column(UTCDateTime())
    total_sleep_minutes: Mapped[float | None] = mapped_column(Float)
    time_in_bed_minutes: Mapped[float] = mapped_column(Float)
    awake_minutes: Mapped[float | None] = mapped_column(Float)
    rem_minutes: Mapped[float | None] = mapped_column(Float)
    core_minutes: Mapped[float | None] = mapped_column(Float)
    deep_minutes: Mapped[float | None] = mapped_column(Float)
    data_quality: Mapped[str] = mapped_column(String(20))


class WorkoutSessionRow(Provenance, Base):
    __tablename__ = "workout_sessions"
    workout_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("user_profiles.user_id"), index=True)
    workout_type: Mapped[str] = mapped_column(String(30))
    start_time: Mapped[datetime] = mapped_column(UTCDateTime())
    end_time: Mapped[datetime] = mapped_column(UTCDateTime())
    duration_minutes: Mapped[float] = mapped_column(Float)
    active_energy: Mapped[float | None] = mapped_column(Float)
    average_heart_rate: Mapped[float | None] = mapped_column(Float)
    maximum_heart_rate: Mapped[float | None] = mapped_column(Float)


class DailySummaryRow(Provenance, Base):
    __tablename__ = "daily_summaries"
    __table_args__ = (UniqueConstraint("user_id", "date", "timezone", "algorithm_version"),)
    summary_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("user_profiles.user_id"), index=True)
    date: Mapped[date] = mapped_column(Date)
    timezone: Mapped[str] = mapped_column(String(100))
    average_heart_rate: Mapped[float | None] = mapped_column(Float)
    resting_heart_rate: Mapped[float | None] = mapped_column(Float)
    average_hrv: Mapped[float | None] = mapped_column(Float)
    sleep_duration: Mapped[float | None] = mapped_column(Float)
    steps: Mapped[int | None] = mapped_column(Integer)
    active_energy: Mapped[float | None] = mapped_column(Float)
    workout_duration: Mapped[float | None] = mapped_column(Float)
    data_completeness: Mapped[float] = mapped_column(Float)
    generated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    algorithm_version: Mapped[str] = mapped_column(String(100))


class PersonalBaselineRow(Provenance, Base):
    __tablename__ = "personal_baselines"
    __table_args__ = (UniqueConstraint("user_id", "metric_type", "window_start", "window_end", "algorithm_version"),)
    baseline_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("user_profiles.user_id"), index=True)
    metric_type: Mapped[str] = mapped_column(String(50))
    unit: Mapped[str] = mapped_column(String(30))
    baseline_value: Mapped[float] = mapped_column(Float)
    median_value: Mapped[float] = mapped_column(Float)
    variability: Mapped[float] = mapped_column(Float)
    observation_count: Mapped[int] = mapped_column(Integer)
    window_days: Mapped[int] = mapped_column(Integer)
    confidence: Mapped[float | None] = mapped_column(Float)
    window_start: Mapped[datetime] = mapped_column(UTCDateTime())
    window_end: Mapped[datetime] = mapped_column(UTCDateTime())
    calculated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    algorithm_version: Mapped[str] = mapped_column(String(100))


class LifestyleLogRow(Provenance, Base):
    __tablename__ = "lifestyle_logs"
    log_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("user_profiles.user_id"), index=True)
    category: Mapped[str] = mapped_column(String(30))
    value: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(30))
    timestamp: Mapped[datetime] = mapped_column(UTCDateTime())
    notes: Mapped[str | None] = mapped_column(String(2000))


class AIInsightRow(Provenance, Base):
    __tablename__ = "ai_insights"
    insight_id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("user_profiles.user_id"), index=True)
    insight_type: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(500))
    description: Mapped[str] = mapped_column(String(4000))
    confidence: Mapped[float | None] = mapped_column(Float)
    observation_start: Mapped[datetime] = mapped_column(UTCDateTime())
    observation_end: Mapped[datetime] = mapped_column(UTCDateTime())
    observed_facts: Mapped[list[str]] = mapped_column(JSON)
    hypotheses: Mapped[list[str]] = mapped_column(JSON)
    generated_at: Mapped[datetime] = mapped_column(UTCDateTime())
    algorithm_version: Mapped[str] = mapped_column(String(100))
    evidence: Mapped[list["InsightMetricLink"]] = relationship()


class InsightMetricLink(Base):
    __tablename__ = "insight_metric_links"
    insight_id: Mapped[UUID] = mapped_column(ForeignKey("ai_insights.insight_id"), primary_key=True)
    metric_id: Mapped[UUID] = mapped_column(ForeignKey("health_metrics.metric_id"), primary_key=True)
