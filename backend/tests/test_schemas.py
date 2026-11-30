from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.schemas.health import (
    AIInsight, DailySummary, HealthMetric, LifestyleLog, PersonalBaseline,
    SleepSession, UserProfile, WorkoutSession,
)
from app.services.data_integrity import validate_records


def test_valid_metric_and_optional_sensitive_profile(metric, datasets):
    assert HealthMetric(**metric).value > 0
    profile = datasets["profile_a"].user
    assert profile.date_of_birth is None
    assert profile.biological_sex is None
    assert profile.height_cm is None
    assert profile.weight_kg is None


@pytest.mark.parametrize("value", [-1, 0, float("nan"), float("inf"), True, "72"])
def test_invalid_heart_rate(metric, value):
    metric["value"] = value
    with pytest.raises(ValidationError):
        HealthMetric(**metric)


def test_null_and_zero_are_distinct(datasets):
    step = next(m for m in datasets["profile_a"].health_metrics if m.metric_type == "steps")
    raw = step.model_dump()
    with pytest.raises(ValidationError):
        HealthMetric(**(raw | {"value": 1.5}))
    raw["value"] = 0
    assert HealthMetric(**raw).value == 0
    raw.update(value=None, data_quality="missing")
    assert HealthMetric(**raw).value is None
    raw["data_quality"] = "complete"
    with pytest.raises(ValidationError):
        HealthMetric(**raw)


@pytest.mark.parametrize("changes", [
    {"unit": "ms"}, {"source": "synthetic", "is_synthetic": False},
    {"data_quality": "missing"}, {"metric_type": "unknown"}, {"unexpected": 1},
    {"created_at": "2000-01-01T00:00:00Z"},
])
def test_invalid_metric_contract(metric, changes):
    with pytest.raises(ValidationError):
        HealthMetric(**(metric | changes))


@pytest.mark.parametrize("timestamp", ["not-a-date", "2026-07-01T08:00:00", "2026-07-01", 1782892800, True])
def test_invalid_timestamp(metric, timestamp):
    metric["measured_at"] = timestamp
    with pytest.raises(ValidationError):
        HealthMetric(**metric)


def test_offset_normalizes_to_utc(metric):
    metric.update(measured_at="2026-07-01T11:00:00+03:00", created_at="2026-07-01T08:00:01Z")
    record = HealthMetric(**metric)
    assert record.measured_at == datetime(2026, 7, 1, 8, tzinfo=UTC)
    assert record.measured_at.utcoffset() == timedelta(0)
    assert record.model_dump(mode="json")["measured_at"].endswith("Z")


@pytest.mark.parametrize("changes", [
    {"metric_type": "oxygen_saturation", "unit": "%", "value": 101},
    {"metric_type": "wrist_temperature", "unit": "degC", "value": -274},
    {"metric_type": "steps", "unit": "count", "value": 1.5, "measurement_method": "daily_total"},
    {"metric_type": "active_energy", "unit": "kcal", "value": 20, "measurement_method": "daily_total"},
    {"interval_start": "2026-07-01T00:00:00Z"},
    {"interval_start": "2026-07-02T00:00:00Z", "interval_end": "2026-07-01T00:00:00Z"},
])
def test_metric_physical_constraints_and_grain(metric, changes):
    with pytest.raises(ValidationError):
        HealthMetric(**(metric | changes))


@pytest.mark.parametrize("changes", [
    {"total_sleep_minutes": 2000}, {"awake_minutes": -1},
    {"rem_minutes": 900}, {"time_in_bed_minutes": 1},
    {"rem_minutes": None, "data_quality": "complete"}, {"data_quality": "missing"},
    {"end_time": "2000-01-01T00:00:00Z"}, {"deep_minutes": 1},
])
def test_invalid_sleep(sleep, changes):
    with pytest.raises(ValidationError):
        SleepSession(**(sleep | changes))


def test_incomplete_sleep_is_valid(sleep):
    sleep.update(rem_minutes=None, core_minutes=None, data_quality="partial")
    assert SleepSession(**sleep).rem_minutes is None
    sleep.update(total_sleep_minutes=None, awake_minutes=None, deep_minutes=None)
    assert SleepSession(**sleep).total_sleep_minutes is None


def test_partial_sleep_known_stages_and_awake_cannot_exceed_bed(sleep):
    sleep.update(total_sleep_minutes=None, rem_minutes=None, core_minutes=None,
                 deep_minutes=400, awake_minutes=400, data_quality="partial")
    with pytest.raises(ValidationError):
        SleepSession(**sleep)


@pytest.mark.parametrize("changes", [
    {"duration_minutes": 0}, {"duration_minutes": 10000}, {"active_energy": -1},
    {"average_heart_rate": 150, "maximum_heart_rate": 100},
    {"end_time": "2000-01-01T00:00:00Z"}, {"workout_type": "unknown"},
])
def test_invalid_workout(workout, changes):
    with pytest.raises(ValidationError):
        WorkoutSession(**(workout | changes))


def test_workout_missing_sensor_values(workout):
    workout.update(active_energy=None, average_heart_rate=None, maximum_heart_rate=None)
    assert WorkoutSession(**workout).average_heart_rate is None


@pytest.mark.parametrize("changes", [
    {"timezone": "Not/AZone"}, {"height_cm": -1},
    {"updated_at": "2000-01-01T00:00:00Z"}, {"date_of_birth": "2099-01-01"},
])
def test_invalid_profile(datasets, changes):
    raw = datasets["profile_a"].user.model_dump()
    with pytest.raises(ValidationError):
        UserProfile(**(raw | changes))


def test_summary_validation(datasets):
    raw = datasets["profile_a"].daily_summaries[0].model_dump()
    for changes in ({"data_completeness": 1.1}, {"steps": -1}, {"steps": True},
                    {"generated_at": "2026-07-01T00:00:00Z"}, {"timezone": "bad"}):
        with pytest.raises(ValidationError):
            DailySummary(**(raw | changes))


def baseline_data(user):
    return dict(baseline_id=uuid4(), user_id=user.user_id, source="synthetic", is_synthetic=True,
                metric_type="hrv_sdnn", unit="ms", baseline_value=50, median_value=49, variability=5,
                observation_count=25, window_days=30, confidence=None,
                window_start="2026-07-01T00:00:00Z", window_end="2026-07-31T00:00:00Z",
                calculated_at="2026-07-31T00:00:00Z", algorithm_version="contract-example-only")


def insight_data(user, metric):
    return dict(insight_id=uuid4(), user_id=user.user_id, source="synthetic", is_synthetic=True,
                insight_type="observation", title="Contract example", description="Not a generated insight.",
                supporting_metrics=[metric.metric_id], observed_facts=["Fixture has an observation."],
                confidence=None, observation_period={"start": "2026-07-01T00:00:00Z", "end": "2026-07-02T00:00:00Z"},
                generated_at="2026-07-02T00:00:00Z", algorithm_version="contract-example-only")


def test_baseline_contract(datasets):
    raw = baseline_data(datasets["profile_a"].user)
    assert PersonalBaseline(**raw).confidence is None
    for changes in ({"unit": "bpm"}, {"window_days": 29}, {"observation_count": 0},
                    {"variability": -1}, {"confidence": 1.1}, {"baseline_value": -1},
                    {"calculated_at": "2026-07-01T00:00:00Z"}):
        with pytest.raises(ValidationError):
            PersonalBaseline(**(raw | changes))


def test_step_baseline_can_be_fractional(datasets):
    raw = baseline_data(datasets["profile_a"].user)
    assert PersonalBaseline(**(raw | dict(metric_type="steps", unit="count", baseline_value=7500.4, median_value=7400.5))).baseline_value == 7500.4


def test_insight_facts_and_hypotheses_are_separate(datasets):
    dataset = datasets["profile_a"]
    raw = insight_data(dataset.user, dataset.health_metrics[0])
    observation = AIInsight(**raw)
    assert not observation.hypotheses
    for changes in ({"hypotheses": ["Unverified hypothesis"]}, {"supporting_metrics": []},
                    {"supporting_metrics": raw["supporting_metrics"] * 2}, {"confidence": -1},
                    {"insight_type": "hypothesis"}):
        with pytest.raises(ValidationError):
            AIInsight(**(raw | changes))
    assert AIInsight(**(raw | {"insight_type": "hypothesis", "hypotheses": ["Unverified example"]})).hypotheses
    validate_records([dataset.user, dataset.health_metrics[0], observation])


@pytest.mark.parametrize("category,unit,value", [
    ("hydration", "mg", 100), ("mood", "score_1_5", 6),
    ("stress", "score_1_5", 2.5), ("caffeine", "mg", -1),
])
def test_lifestyle_validation(datasets, category, unit, value):
    raw = datasets["profile_a"].lifestyle_logs[0].model_dump()
    with pytest.raises(ValidationError):
        LifestyleLog(**(raw | dict(category=category, unit=unit, value=value)))


def test_duplicates_ids_and_conflicting_values(datasets):
    dataset = datasets["profile_a"]
    metric = dataset.health_metrics[0]
    with pytest.raises(ValueError, match="Duplicate"):
        validate_records([dataset.user, metric, metric])
    changed = HealthMetric(**(metric.model_dump() | {"metric_id": uuid4(), "value": metric.value + 1}))
    with pytest.raises(ValueError, match="Duplicate"):
        validate_records([dataset.user, metric, changed])


def test_duplicate_equivalent_timezone(metric, datasets):
    first = HealthMetric(**(metric | {"measured_at": "2026-07-01T11:00:00+03:00", "created_at": "2026-07-01T09:00:00Z"}))
    second = HealthMetric(**(first.model_dump() | {"metric_id": uuid4(), "measured_at": "2026-07-01T08:00:00Z"}))
    with pytest.raises(ValueError, match="Duplicate"):
        validate_records([datasets["profile_a"].user, first, second])


def test_orphans_and_cross_user_evidence(datasets):
    a, b = datasets["profile_a"], datasets["profile_b"]
    with pytest.raises(ValueError, match="Orphan"):
        validate_records([a.health_metrics[0]])
    insight = AIInsight(**insight_data(a.user, b.health_metrics[0]))
    with pytest.raises(ValueError, match="cross-user"):
        validate_records([a.user, b.user, b.health_metrics[0], insight])
