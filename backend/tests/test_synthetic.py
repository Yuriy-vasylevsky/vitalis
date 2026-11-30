import hashlib
import json
from collections import defaultdict
from datetime import UTC, date, timedelta
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import pytest

from app.schemas.health import MetricType
from app.services.data_integrity import validate_records
from app.services.synthetic import DAYS, START, ProfileDataset, generate, write_dataset


def test_three_profiles_and_90_calendar_days(datasets):
    expected = {START + timedelta(days=i) for i in range(DAYS)}
    assert set(datasets) == {"profile_a", "profile_b", "profile_c"}
    for data in datasets.values():
        assert {s.date for s in data.daily_summaries} == expected
        assert len(data.daily_summaries) == DAYS
        validate_records(data.records())
        assert {m.metric_type for m in data.health_metrics} == set(MetricType)
        assert all(record.source == "synthetic" and record.is_synthetic for record in data.records())
        assert all("Apple" not in (m.device or "") for m in data.health_metrics)


def test_missingness_and_frequencies(datasets):
    for data in datasets.values():
        hrv = [m for m in data.health_metrics if m.metric_type == "hrv_sdnn"]
        assert len(hrv) < DAYS
        assert any(m.value is None for m in hrv)
        assert len(data.sleep_sessions) < DAYS
        assert any(s.rem_minutes is None and s.total_sleep_minutes is not None for s in data.sleep_sessions)
        assert any(s.total_sleep_minutes is None for s in data.sleep_sessions)
        counts = defaultdict(int)
        for metric in data.health_metrics:
            counts[metric.metric_type] += 1
        assert counts["heart_rate"] > counts["resting_heart_rate"] > counts["vo2_max"]
        assert len({w.workout_type for w in data.workouts}) >= 3


def test_independently_reconcile_all_summaries(datasets):
    for data in datasets.values():
        zone = ZoneInfo(data.user.timezone)
        metrics = defaultdict(list)
        for metric in data.health_metrics:
            # Interval end is next midnight; totals belong to their start date.
            day = (metric.interval_start or metric.measured_at).astimezone(zone).date()
            metrics[day].append(metric)
        sleeps = {s.end_time.astimezone(zone).date(): s for s in data.sleep_sessions}
        workouts = defaultdict(list)
        for workout in data.workouts:
            workouts[workout.start_time.astimezone(zone).date()].append(workout)
        for summary in data.daily_summaries:
            by_type = defaultdict(list)
            for metric in metrics[summary.date]:
                if metric.value is not None:
                    by_type[metric.metric_type].append(metric.value)
            heart = by_type["heart_rate"]
            assert summary.average_heart_rate == (round(mean(heart), 2) if heart else None)
            for kind, field in (("resting_heart_rate", "resting_heart_rate"), ("hrv_sdnn", "average_hrv"),
                                ("steps", "steps"), ("active_energy", "active_energy")):
                assert getattr(summary, field) == (by_type[kind][0] if by_type[kind] else None)
            sleep = sleeps.get(summary.date)
            assert summary.sleep_duration == (sleep.total_sleep_minutes if sleep else None)
            assert summary.workout_duration == sum(w.duration_minutes for w in workouts[summary.date])
            available = sum(len(by_type[k]) for k in ("heart_rate", "resting_heart_rate", "hrv_sdnn", "steps", "active_energy"))
            available += int(sleep is not None and sleep.total_sleep_minutes is not None)
            assert summary.data_completeness == round(available / 9, 4)
            assert summary.generated_at.astimezone(zone).date() > summary.date


def test_scenario_signals_are_not_diagnoses(datasets):
    b = datasets["profile_b"]
    disrupted = [s for i, s in enumerate(b.daily_summaries) if 20 <= i < 34 or 60 <= i < 72]
    stable = [s for i, s in enumerate(b.daily_summaries) if i < 20]
    assert mean(s.sleep_duration for s in disrupted if s.sleep_duration is not None) < mean(s.sleep_duration for s in stable if s.sleep_duration is not None)
    assert mean(s.average_hrv for s in disrupted if s.average_hrv is not None) < mean(s.average_hrv for s in stable if s.average_hrv is not None)
    assert mean(s.resting_heart_rate for s in disrupted) > mean(s.resting_heart_rate for s in stable)
    assert len(datasets["profile_c"].workouts) > len(datasets["profile_a"].workouts)


def test_reproducible_and_seed_sensitive(datasets):
    again = generate()
    assert {k: v.model_dump(mode="json") for k, v in datasets.items()} == {k: v.model_dump(mode="json") for k, v in again.items()}
    changed = generate(seed=123, days=2)
    assert changed["profile_a"].health_metrics[0].value != datasets["profile_a"].health_metrics[0].value


def test_file_bytes_reproducible_and_protected(tmp_path):
    first, second = tmp_path / "one", tmp_path / "two"
    write_dataset(first, days=5)
    write_dataset(second, days=5)
    files = [p.relative_to(first) for p in first.rglob("*.json")]
    assert len(files) == 19
    assert all((first / p).read_bytes() == (second / p).read_bytes() for p in files)
    marker = first / "keep.txt"
    marker.write_text("preserve")
    with pytest.raises(FileExistsError):
        write_dataset(first)
    assert marker.read_text() == "preserve"


def test_committed_dataset_contract_and_hashes(datasets):
    root = Path(__file__).resolve().parents[2] / "test-data" / "synthetic"
    metadata = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["days_per_profile"] == 90
    assert metadata["synthetic"] is True
    for path, digest in metadata["file_sha256"].items():
        assert hashlib.sha256((root / path).read_bytes()).hexdigest() == digest
    for profile, expected_counts in metadata["record_counts"].items():
        payload = {name: json.loads((root / profile / f"{name}.json").read_text(encoding="utf-8")) for name in ProfileDataset.model_fields}
        data = ProfileDataset.model_validate(payload)
        assert payload == datasets[profile].model_dump(mode="json")
        validate_records(data.records())
        assert len(data.daily_summaries) == 90
        assert expected_counts == {key: 1 if key == "user" else len(value) for key, value in payload.items()}


@pytest.mark.parametrize("start", [date(2026, 3, 7), date(2026, 10, 24), date(2026, 10, 31)])
def test_daylight_saving_boundaries(start):
    for data in generate(start=start, days=4).values():
        zone = ZoneInfo(data.user.timezone)
        for metric in data.health_metrics:
            assert metric.measured_at.utcoffset() == timedelta(0)
            if metric.interval_start is not None:
                assert metric.interval_start.astimezone(zone).time().isoformat() == "00:00:00"
                assert metric.interval_end.astimezone(zone).time().isoformat() == "00:00:00"
                assert (metric.interval_end.astimezone(zone).date() - metric.interval_start.astimezone(zone).date()).days == 1
        for sleep in data.sleep_sessions:
            assert (sleep.end_time - sleep.start_time).total_seconds() / 60 == sleep.time_in_bed_minutes


@pytest.mark.parametrize("days", [0, -1, 3651, True])
def test_invalid_generation_length(days):
    with pytest.raises(ValueError):
        generate(days=days)
