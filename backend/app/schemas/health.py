"""Validated domain contracts. Bounds express data integrity, not medical ranges."""

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Annotated, Self
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field,
    StrictBool, StrictInt, field_validator, model_validator,
)


def numeric(value: object) -> object:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("Expected a JSON number, not a boolean or numeric string")
    return value


Number = Annotated[float, BeforeValidator(numeric), Field(allow_inf_nan=False)]
NonNegative = Annotated[Number, Field(ge=0)]
Positive = Annotated[Number, Field(gt=0)]
Fraction = Annotated[Number, Field(ge=0, le=1)]
Text = Annotated[str, Field(strict=True, min_length=1, max_length=500)]


def timestamp_input(value: object) -> object:
    if not isinstance(value, (datetime, str)):
        raise ValueError("Use an ISO 8601 timestamp with an explicit timezone")
    return value


def utc(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Naive timestamps are not accepted")
    return value.astimezone(UTC)


Timestamp = Annotated[datetime, BeforeValidator(timestamp_input), AfterValidator(utc)]


class Source(StrEnum):
    SYNTHETIC = "synthetic"
    MANUAL = "manual"
    IMPORTED = "imported"


class Quality(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    MISSING = "missing"
    SUSPECT = "suspect"


class MetricType(StrEnum):
    HEART_RATE = "heart_rate"
    RESTING_HEART_RATE = "resting_heart_rate"
    HRV_SDNN = "hrv_sdnn"
    RESPIRATORY_RATE = "respiratory_rate"
    OXYGEN_SATURATION = "oxygen_saturation"
    WRIST_TEMPERATURE = "wrist_temperature"
    STEPS = "steps"
    ACTIVE_ENERGY = "active_energy"
    BASAL_ENERGY = "basal_energy"
    VO2_MAX = "vo2_max"
    WALKING_HEART_RATE_AVERAGE = "walking_heart_rate_average"
    CARDIO_RECOVERY = "cardio_recovery"


UNITS: dict[MetricType, str] = {
    MetricType.HEART_RATE: "bpm", MetricType.RESTING_HEART_RATE: "bpm",
    MetricType.HRV_SDNN: "ms", MetricType.RESPIRATORY_RATE: "breaths/min",
    MetricType.OXYGEN_SATURATION: "%", MetricType.WRIST_TEMPERATURE: "degC",
    MetricType.STEPS: "count", MetricType.ACTIVE_ENERGY: "kcal",
    MetricType.BASAL_ENERGY: "kcal", MetricType.VO2_MAX: "mL/kg/min",
    MetricType.WALKING_HEART_RATE_AVERAGE: "bpm", MetricType.CARDIO_RECOVERY: "bpm",
}
TOTAL_METRICS = {MetricType.STEPS, MetricType.ACTIVE_ENERGY, MetricType.BASAL_ENERGY}


def validate_measurement_value(kind: MetricType, value: float, *, integral_steps: bool = True) -> None:
    if kind == MetricType.WRIST_TEMPERATURE:
        if value <= -273.15:
            raise ValueError("Temperature must exceed absolute zero")
    elif value < 0:
        raise ValueError("Negative metric value")
    if kind in {MetricType.HEART_RATE, MetricType.RESTING_HEART_RATE,
                MetricType.RESPIRATORY_RATE, MetricType.VO2_MAX,
                MetricType.WALKING_HEART_RATE_AVERAGE} and value == 0:
        raise ValueError("This measurement must be positive")
    if kind == MetricType.OXYGEN_SATURATION and value > 100:
        raise ValueError("Percentage exceeds 100")
    if kind == MetricType.STEPS and integral_steps and not value.is_integer():
        raise ValueError("Step counts must be integral")


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True, frozen=True)
    source: Source
    is_synthetic: StrictBool = False

    @model_validator(mode="after")
    def provenance(self) -> Self:
        if (self.source == Source.SYNTHETIC) != self.is_synthetic:
            raise ValueError("Synthetic source and synthetic flag must agree")
        return self


class UserProfile(Record):
    user_id: UUID
    date_of_birth: date | None = None
    biological_sex: Annotated[str, Field(max_length=100)] | None = None
    height_cm: Positive | None = None
    weight_kg: Positive | None = None
    timezone: Text
    preferred_units: Annotated[str, Field(pattern="^(metric|imperial)$")]
    created_at: Timestamp
    updated_at: Timestamp

    @field_validator("timezone")
    @classmethod
    def timezone_exists(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Unknown IANA timezone") from exc
        return value

    @model_validator(mode="after")
    def chronology(self) -> Self:
        if self.updated_at < self.created_at:
            raise ValueError("updated_at precedes created_at")
        if self.date_of_birth is not None and self.date_of_birth > self.created_at.date():
            raise ValueError("Birth date follows profile creation")
        return self


class HealthMetric(Record):
    metric_id: UUID
    user_id: UUID
    metric_type: MetricType
    value: Number | None
    unit: Text
    measured_at: Timestamp
    device: Text | None = None
    measurement_method: Annotated[str, Field(pattern="^(point_sample|daily_total|daily_estimate|session_summary)$")]
    data_quality: Quality
    created_at: Timestamp
    interval_start: Timestamp | None = None
    interval_end: Timestamp | None = None

    @model_validator(mode="after")
    def measurement(self) -> Self:
        if self.unit != UNITS[self.metric_type]:
            raise ValueError("Metric unit does not match its canonical unit")
        if (self.value is None) != (self.data_quality == Quality.MISSING):
            raise ValueError("Only missing-quality records may have null values")
        if self.value is not None:
            validate_measurement_value(self.metric_type, self.value)
        if self.created_at < self.measured_at:
            raise ValueError("Record creation precedes measurement")
        if (self.interval_start is None) != (self.interval_end is None):
            raise ValueError("Supply both interval endpoints or neither")
        if self.interval_start is not None and self.interval_end is not None:
            if not self.interval_start < self.interval_end <= self.measured_at:
                raise ValueError("Invalid observation interval")
        if self.metric_type in TOTAL_METRICS:
            if self.measurement_method != "daily_total" or self.interval_start is None:
                raise ValueError("Cumulative values require an explicit daily interval")
        elif self.measurement_method == "daily_total":
            raise ValueError("Non-additive metric cannot be a daily total")
        return self


class SleepSession(Record):
    sleep_session_id: UUID
    user_id: UUID
    start_time: Timestamp
    end_time: Timestamp
    total_sleep_minutes: NonNegative | None
    time_in_bed_minutes: Positive
    awake_minutes: NonNegative | None = None
    rem_minutes: NonNegative | None = None
    core_minutes: NonNegative | None = None
    deep_minutes: NonNegative | None = None
    data_quality: Quality

    @model_validator(mode="after")
    def durations(self) -> Self:
        elapsed = (self.end_time - self.start_time).total_seconds() / 60
        if elapsed <= 0 or abs(elapsed - self.time_in_bed_minutes) > 1e-6:
            raise ValueError("Time in bed must equal the positive session interval")
        stages = [self.rem_minutes, self.core_minutes, self.deep_minutes]
        known = sum(v for v in stages if v is not None)
        total = self.total_sleep_minutes
        if total is not None and total > self.time_in_bed_minutes:
            raise ValueError("Sleep exceeds time in bed")
        if known > (total if total is not None else self.time_in_bed_minutes) + 1e-6:
            raise ValueError("Known stages exceed available sleep duration")
        if all(v is not None for v in stages) and total is not None and abs(known - total) > 1e-6:
            raise ValueError("Complete stage durations must sum to total sleep")
        if self.awake_minutes is not None:
            if self.awake_minutes > self.time_in_bed_minutes:
                raise ValueError("Awake duration exceeds session")
            if known + self.awake_minutes > self.time_in_bed_minutes + 1e-6:
                raise ValueError("Known sleep stages and awake duration exceed session")
            if total is not None and abs(total + self.awake_minutes - self.time_in_bed_minutes) > 1e-6:
                raise ValueError("Awake and sleep durations must reconcile")
        complete = total is not None and self.awake_minutes is not None and all(v is not None for v in stages)
        if self.data_quality == Quality.COMPLETE and not complete:
            raise ValueError("Incomplete sleep cannot be marked complete")
        if self.data_quality == Quality.MISSING:
            raise ValueError("An absent session is represented by no record")
        return self


class WorkoutSession(Record):
    workout_id: UUID
    user_id: UUID
    workout_type: Annotated[str, Field(pattern="^(walking|running|cycling|strength|yoga)$")]
    start_time: Timestamp
    end_time: Timestamp
    duration_minutes: Positive
    active_energy: NonNegative | None = None
    average_heart_rate: Positive | None = None
    maximum_heart_rate: Positive | None = None

    @model_validator(mode="after")
    def session(self) -> Self:
        elapsed = (self.end_time - self.start_time).total_seconds() / 60
        if elapsed <= 0 or abs(elapsed - self.duration_minutes) > 1e-6:
            raise ValueError("Workout duration must equal its positive interval")
        if self.average_heart_rate is not None and self.maximum_heart_rate is not None:
            if self.maximum_heart_rate < self.average_heart_rate:
                raise ValueError("Maximum heart rate is below average")
        return self


class DailySummary(Record):
    summary_id: UUID
    user_id: UUID
    date: date
    timezone: Text
    average_heart_rate: Positive | None = None
    resting_heart_rate: Positive | None = None
    average_hrv: NonNegative | None = None
    sleep_duration: NonNegative | None = None
    steps: Annotated[StrictInt, Field(ge=0)] | None = None
    active_energy: NonNegative | None = None
    workout_duration: NonNegative | None = None
    data_completeness: Fraction
    generated_at: Timestamp
    algorithm_version: Text

    _timezone_exists = field_validator("timezone")(UserProfile.timezone_exists.__func__)

    @model_validator(mode="after")
    def generation_time(self) -> Self:
        if self.generated_at.astimezone(ZoneInfo(self.timezone)).date() <= self.date:
            raise ValueError("Summary must be generated after its local calendar day")
        return self


class PersonalBaseline(Record):
    baseline_id: UUID
    user_id: UUID
    metric_type: MetricType
    unit: Text
    baseline_value: Number
    median_value: Number
    variability: NonNegative
    observation_count: Annotated[StrictInt, Field(gt=0)]
    window_days: Annotated[StrictInt, Field(gt=0)]
    confidence: Fraction | None = None
    window_start: Timestamp
    window_end: Timestamp
    calculated_at: Timestamp
    algorithm_version: Text

    @model_validator(mode="after")
    def window(self) -> Self:
        if self.unit != UNITS[self.metric_type]:
            raise ValueError("Baseline unit mismatch")
        if not self.window_start < self.window_end <= self.calculated_at:
            raise ValueError("Invalid baseline window")
        if abs((self.window_end - self.window_start).total_seconds() / 86400 - self.window_days) > 1e-6:
            raise ValueError("window_days must match the UTC elapsed window")
        for value in (self.baseline_value, self.median_value):
            # A mean or median of integer step counts may be fractional.
            validate_measurement_value(self.metric_type, value, integral_steps=False)
        return self


class LifestyleCategory(StrEnum):
    CAFFEINE = "caffeine"
    ALCOHOL = "alcohol"
    HYDRATION = "hydration"
    NUTRITION = "nutrition"
    MOOD = "mood"
    STRESS = "stress"
    FATIGUE = "fatigue"
    MEDICATION = "medication"
    CUSTOM_HABIT = "custom_habit"


class LifestyleLog(Record):
    log_id: UUID
    user_id: UUID
    category: LifestyleCategory
    value: NonNegative | None
    unit: Text
    timestamp: Timestamp
    notes: Annotated[str, Field(max_length=2000)] | None = None

    @model_validator(mode="after")
    def category_units(self) -> Self:
        units = {"caffeine": "mg", "alcohol": "g", "hydration": "mL", "nutrition": "kcal",
                 "mood": "score_1_5", "stress": "score_1_5", "fatigue": "score_1_5"}
        if self.category.value in units and self.unit != units[self.category.value]:
            raise ValueError("Lifestyle category unit mismatch")
        if self.category in {LifestyleCategory.MOOD, LifestyleCategory.STRESS, LifestyleCategory.FATIGUE}:
            if self.value is not None and (not 1 <= self.value <= 5 or not self.value.is_integer()):
                raise ValueError("Ordinal responses use integer scores from 1 to 5")
        return self


class ObservationPeriod(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    start: Timestamp
    end: Timestamp

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.start >= self.end:
            raise ValueError("Empty or reversed observation period")
        return self


class AIInsight(Record):
    """Storage contract only; does not invoke or implement AI."""

    insight_id: UUID
    user_id: UUID
    insight_type: Annotated[str, Field(pattern="^(observation|hypothesis)$")]
    title: Text
    description: Annotated[str, Field(min_length=1, max_length=4000)]
    supporting_metrics: Annotated[list[UUID], Field(min_length=1)]
    observed_facts: Annotated[list[Text], Field(min_length=1)]
    hypotheses: list[Text] = Field(default_factory=list)
    confidence: Fraction | None = None
    observation_period: ObservationPeriod
    generated_at: Timestamp
    algorithm_version: Text

    @model_validator(mode="after")
    def evidence(self) -> Self:
        if len(set(self.supporting_metrics)) != len(self.supporting_metrics):
            raise ValueError("Duplicate evidence references")
        if self.generated_at < self.observation_period.end:
            raise ValueError("Insight precedes observation period end")
        if self.insight_type == "observation" and self.hypotheses:
            raise ValueError("Observations cannot contain hypotheses")
        if self.insight_type == "hypothesis" and not self.hypotheses:
            raise ValueError("Hypothesis insight requires separate hypotheses")
        return self
