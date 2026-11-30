"""Reproducible fictional fixtures; no sensor access, AI, or clinical inference."""

import argparse
import hashlib
import json
import random
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from statistics import mean
from uuid import NAMESPACE_URL, UUID, uuid5
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.health import (
    DailySummary, HealthMetric, LifestyleLog, MetricType, Quality, SleepSession,
    TOTAL_METRICS, UNITS, UserProfile, WorkoutSession,
)
from app.services.data_integrity import validate_records

SEED = 20261107
START = date(2026, 7, 1)
DAYS = 90
VERSION = "synthetic-v1"
PROVENANCE = {"source": "synthetic", "is_synthetic": True}
DEFAULT_OUTPUT = Path(__file__).resolve().parents[3] / "test-data" / "synthetic"


class ProfileDataset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    user: UserProfile
    health_metrics: list[HealthMetric] = Field(default_factory=list)
    sleep_sessions: list[SleepSession] = Field(default_factory=list)
    workouts: list[WorkoutSession] = Field(default_factory=list)
    daily_summaries: list[DailySummary] = Field(default_factory=list)
    lifestyle_logs: list[LifestyleLog] = Field(default_factory=list)

    def records(self):
        yield self.user
        for name in type(self).model_fields:
            if name != "user":
                yield from getattr(self, name)


def identifier(seed: int, profile: str, label: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"vitalis/{VERSION}/{seed}/{profile}/{label}")


def bounded(rng: random.Random, center: float, spread: float, low: float, high: float) -> float:
    """Scenario design envelope only; these are not medical reference ranges."""
    return round(min(high, max(low, rng.gauss(center, spread))), 2)


def generate(seed: int = SEED, start: date = START, days: int = DAYS) -> dict[str, ProfileDataset]:
    if not isinstance(seed, int) or isinstance(seed, bool):
        raise ValueError("seed must be an integer")
    if not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 3650:
        raise ValueError("days must be an integer from 1 to 3650")
    result = {}
    for code, timezone in (("a", "Europe/Kyiv"), ("b", "America/New_York"), ("c", "Europe/London")):
        profile = f"profile_{code}"
        rng = random.Random(f"{VERSION}:{seed}:{profile}")
        zone = ZoneInfo(timezone)
        uid = identifier(seed, profile, "user")

        def local(day: date, hour: int = 0) -> datetime:
            return datetime.combine(day, time(hour), tzinfo=zone).astimezone(UTC)

        created = local(start) - timedelta(days=1)
        dataset = ProfileDataset(user=UserProfile(
            user_id=uid, timezone=timezone, preferred_units="metric",
            created_at=created, updated_at=created, **PROVENANCE,
        ))
        previous_load = 0.0
        for day_index in range(days):
            day = start + timedelta(days=day_index)
            begin, end = local(day), local(day + timedelta(days=1))
            disrupted = code == "b" and (20 <= day_index < 34 or 60 <= day_index < 72)
            sleep_center = 345 if disrupted else (445 if code != "c" else 430)
            sleep_minutes = round(bounded(rng, sleep_center, 36 if code == "b" else 15, 290, 510))
            sleep_deficit = max(0, 440 - sleep_minutes)
            workout_probability = {"a": 0.48, "b": 0.32, "c": 0.82}[code]
            has_workout = rng.random() < workout_probability
            duration = rng.randint(25, 85 if code == "c" else 60) if has_workout else 0
            workout_type = rng.choice(["running", "cycling", "strength", "yoga", "walking"])
            workout_energy = round(duration * rng.uniform(3, 8), 2)
            rhr = bounded(rng, (56 if code == "c" else 62) + sleep_deficit * 0.035 + previous_load * 0.006, 2, 48, 90)
            hrv = bounded(rng, (62 if code == "c" else 52) - sleep_deficit * 0.09 - previous_load * 0.02, 5, 20, 95)
            steps = round(bounded(rng, (11500 if code == "c" else 7200) + duration * 30, 1600, 1500, 23000))
            # Daily energy includes workout energy; summary must not add workouts again.
            energy = round(workout_energy + bounded(rng, 220 + steps * 0.018, 40, 150, 700), 2)

            def add_metric(kind: MetricType, value: float | None, at: datetime, suffix: str = ""):
                method = "daily_total" if kind in TOTAL_METRICS else (
                    "point_sample" if kind == MetricType.HEART_RATE else "daily_estimate")
                dataset.health_metrics.append(HealthMetric(
                    metric_id=identifier(seed, profile, f"{day}/{kind.value}/{suffix}"), user_id=uid,
                    metric_type=kind, value=value, unit=UNITS[kind], measured_at=at,
                    device="synthetic-generator-v1 (not a physical device)",
                    measurement_method=method, data_quality=Quality.MISSING if value is None else Quality.COMPLETE,
                    created_at=at + timedelta(seconds=1),
                    interval_start=begin if kind in TOTAL_METRICS else None,
                    interval_end=end if kind in TOTAL_METRICS else None, **PROVENANCE,
                ))

            metric_start = len(dataset.health_metrics)
            for hour in (8, 12, 16, 20):
                # Some expected slots have no record, not a fabricated zero.
                if rng.random() > 0.07:
                    add_metric(MetricType.HEART_RATE, bounded(rng, rhr + 13 + duration * 0.05, 6, 52, 115), local(day, hour), str(hour))
            add_metric(MetricType.RESTING_HEART_RATE, rhr, local(day, 7))
            if day_index % 17 == 0:
                add_metric(MetricType.HRV_SDNN, None, local(day, 7))
            elif rng.random() > 0.12:
                add_metric(MetricType.HRV_SDNN, hrv, local(day, 7))
            add_metric(MetricType.RESPIRATORY_RATE, bounded(rng, 14 + sleep_deficit * 0.004, 0.8, 10, 20), local(day, 7))
            if day_index % 3 == 0:
                add_metric(MetricType.OXYGEN_SATURATION, bounded(rng, 97.5, 0.6, 95, 100), local(day, 7))
            if day_index % 2 == 0:
                add_metric(MetricType.WRIST_TEMPERATURE, bounded(rng, 34.8, 0.35, 33.5, 36), local(day, 7))
            # Some explicitly unknown totals; observed zero remains valid but distinct.
            add_metric(MetricType.STEPS, None if day_index % 29 == 7 else steps, end)
            add_metric(MetricType.ACTIVE_ENERGY, None if day_index % 31 == 9 else energy, end)
            add_metric(MetricType.BASAL_ENERGY, bounded(rng, 1650, 40, 1400, 1900), end)
            if day_index % 7 == 0:
                add_metric(MetricType.VO2_MAX, bounded(rng, 47 if code == "c" else 39, 1, 30, 57), local(day, 18))
            if day.weekday() < 5:
                add_metric(MetricType.WALKING_HEART_RATE_AVERAGE, bounded(rng, rhr + 34, 5, 75, 125), local(day, 18))
            if has_workout:
                add_metric(MetricType.CARDIO_RECOVERY, bounded(rng, 30 - previous_load * 0.025 - sleep_deficit * 0.035, 4, 12, 45), local(day, 19))

            sleep = None
            # Missing whole sessions and separately missing stage detail.
            if day_index % 23 != 11:
                wake = local(day, 7) + timedelta(minutes=rng.randint(-75, 75) if code == "b" else rng.randint(-15, 15))
                awake = float(rng.randint(12, 48 if code == "b" else 28))
                bed = sleep_minutes + awake
                rem = round(sleep_minutes * rng.uniform(0.19, 0.25), 2)
                deep = round(sleep_minutes * rng.uniform(0.13, 0.20), 2)
                core = round(sleep_minutes - rem - deep, 2)
                incomplete = day_index % 9 == 3
                unknown_total = day_index % 37 == 5
                sleep = SleepSession(
                    sleep_session_id=identifier(seed, profile, f"{day}/sleep"), user_id=uid,
                    start_time=wake - timedelta(minutes=bed), end_time=wake,
                    total_sleep_minutes=None if unknown_total else sleep_minutes,
                    time_in_bed_minutes=bed, awake_minutes=None if unknown_total else awake,
                    rem_minutes=None if incomplete or unknown_total else rem,
                    core_minutes=None if incomplete or unknown_total else core,
                    deep_minutes=None if unknown_total else deep,
                    data_quality=Quality.PARTIAL if incomplete or unknown_total else Quality.COMPLETE,
                    **PROVENANCE,
                )
                dataset.sleep_sessions.append(sleep)

            if has_workout:
                workout_start = local(day, 17)
                avg = bounded(rng, 100 if workout_type == "yoga" else 132, 8, 80, 158)
                dataset.workouts.append(WorkoutSession(
                    workout_id=identifier(seed, profile, f"{day}/workout"), user_id=uid,
                    workout_type=workout_type, start_time=workout_start,
                    end_time=workout_start + timedelta(minutes=duration), duration_minutes=duration,
                    active_energy=workout_energy, average_heart_rate=None if day_index % 13 == 4 else avg,
                    maximum_heart_rate=None if day_index % 13 == 4 else round(avg + rng.uniform(8, 30), 2),
                    **PROVENANCE,
                ))

            day_metrics = dataset.health_metrics[metric_start:]

            def values(kind: MetricType):
                return [metric.value for metric in day_metrics if metric.metric_type == kind and metric.value is not None]

            def first(kind: MetricType):
                observed = values(kind)
                return observed[0] if observed else None

            hr_values = values(MetricType.HEART_RATE)
            observed_slots = sum(len(values(kind)) for kind in (
                MetricType.HEART_RATE, MetricType.RESTING_HEART_RATE, MetricType.HRV_SDNN,
                MetricType.STEPS, MetricType.ACTIVE_ENERGY,
            )) + int(sleep is not None and sleep.total_sleep_minutes is not None)
            day_steps = first(MetricType.STEPS)
            dataset.daily_summaries.append(DailySummary(
                summary_id=identifier(seed, profile, f"{day}/summary"), user_id=uid,
                date=day, timezone=timezone,
                average_heart_rate=round(mean(hr_values), 2) if hr_values else None,
                resting_heart_rate=first(MetricType.RESTING_HEART_RATE), average_hrv=first(MetricType.HRV_SDNN),
                sleep_duration=sleep.total_sleep_minutes if sleep else None,
                steps=int(day_steps) if day_steps is not None else None,
                active_energy=first(MetricType.ACTIVE_ENERGY), workout_duration=float(duration),
                data_completeness=round(observed_slots / 9, 4), generated_at=end + timedelta(minutes=5),
                algorithm_version="fixture-summary-v1", **PROVENANCE,
            ))
            logs = [
                ("hydration", round(rng.uniform(1500, 3000)), "mL"),
                ("caffeine", round(rng.uniform(60, 280 if disrupted else 180)), "mg"),
                ("fatigue", min(5, max(1, round(2 + sleep_deficit / 65 + rng.gauss(0, 0.7)))), "score_1_5"),
            ]
            for category, value, unit in logs:
                if rng.random() > 0.1:
                    dataset.lifestyle_logs.append(LifestyleLog(
                        log_id=identifier(seed, profile, f"{day}/{category}"), user_id=uid,
                        category=category, value=value, unit=unit, timestamp=local(day, 21),
                        notes="Fictional scenario entry; not a real personal record.", **PROVENANCE,
                    ))
            previous_load = duration * (1.3 if workout_type in {"running", "cycling"} else 0.7)
        validate_records(dataset.records())
        result[profile] = dataset
    validate_records(record for dataset in result.values() for record in dataset.records())
    return result


def encode(value: object) -> bytes:
    return (json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def write_dataset(output: Path, seed: int = SEED, start: date = START, days: int = DAYS) -> dict:
    """Refuse existing destinations; regeneration uses a new directory, never a destructive flag."""
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite existing directory: {output}")
    datasets = generate(seed, start, days)
    files = {}
    counts = {}
    missingness = {}
    for name, dataset in datasets.items():
        payload = dataset.model_dump(mode="json")
        counts[name] = {key: 1 if key == "user" else len(value) for key, value in payload.items()}
        missingness[name] = {
            "explicit_null_metrics": sum(m.value is None for m in dataset.health_metrics),
            "absent_sleep_sessions": days - len(dataset.sleep_sessions),
            "partial_sleep_sessions": sum(s.data_quality == Quality.PARTIAL for s in dataset.sleep_sessions),
            "absent_hrv_days": days - sum(m.metric_type == MetricType.HRV_SDNN for m in dataset.health_metrics),
        }
        for key, value in payload.items():
            files[f"{name}/{key}.json"] = encode(value)
    metadata = {
        "schema_version": "2.0", "generator_version": VERSION,
        "synthetic": True, "source": "synthetic", "seed": seed,
        "start_date": start.isoformat(), "end_date": (start + timedelta(days=days - 1)).isoformat(),
        "days_per_profile": days, "date_basis": "profile local calendar date; sleep assigned to wake date",
        "units": {key.value: value for key, value in UNITS.items()},
        "summary_units": {"heart_rates": "bpm", "average_hrv": "ms", "sleep_duration": "minutes",
                          "steps": "count", "active_energy": "kcal", "workout_duration": "minutes",
                          "data_completeness": "fraction of 9 planned core slots"},
        "profiles": {"profile_a": "stable routine", "profile_b": "sleep disruption", "profile_c": "high activity"},
        "method": "Per-profile seeded Python Random, UUID5 IDs, fixed dates, bounded Gaussian noise; shared sleep deficit and lagged workout load with independent noise. Summaries reconcile actual exported observations, not hidden latent values.",
        "missing_data": missingness, "record_counts": counts,
        "summary_algorithm": "fixture-summary-v1; arithmetic sample mean HR; no interpolation; totals read once; sleep on wake date; workouts by start date; 9 core slots = 4 HR + RHR + HRV + steps + active energy + known sleep duration",
        "limitations": ["Fictional engineering scenarios, not diagnoses or medical reference ranges.",
                        "No actual Apple Watch, HealthKit, or personal data.",
                        "Sparse HR sampling is not a continuous daily physiological average.",
                        "Daily energy includes workouts and must not be added to workout energy.",
                        "Zero workout duration means the fictional schedule has no workout; real-world completeness cannot be inferred.",
                        "No baseline calculation, AI, Recovery Score, or clinical validity.",
                        "Reproducibility is scoped to generator version and pinned Python/tzdata environment; no wall-clock timestamps."],
        "file_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
    }
    output.mkdir(parents=True, exist_ok=False)
    for name, data in files.items():
        destination = output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("xb") as stream:
            stream.write(data)
    with (output / "metadata.json").open("xb") as stream:
        stream.write(encode(metadata))
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--start", type=date.fromisoformat, default=START)
    parser.add_argument("--days", type=int, default=DAYS)
    args = parser.parse_args()
    try:
        metadata = write_dataset(args.output, args.seed, args.start, args.days)
    except (ValueError, FileExistsError) as exc:
        parser.exit(2, f"{exc}\n")
    print(json.dumps(metadata["record_counts"], indent=2))


if __name__ == "__main__":
    main()
