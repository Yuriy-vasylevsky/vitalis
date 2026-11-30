"""Versioned, local, deterministic snapshot serialization."""

import hashlib
import json
import platform
from dataclasses import asdict, is_dataclass
from datetime import UTC, date, datetime
from enum import Enum
from importlib.metadata import version
from uuid import UUID

ALGORITHM_VERSION = "vitalis-relative-wellness-0.2.1"
PARAMETERS = {
    "windows": [7, 28, 90], "daily_minima": [5, 21, 63],
    "mad_scale": 1.482602218505602, "hrv_reference_ms": 1,
    "clip": 3, "expiry_days": 56, "review_valid_dates": 7,
    "support_gate": .60, "baseline_coverage": .75,
    "recovery_weights": {"hrv": .25, "rhr": .25, "duration": .28, "regularity": .12, "load": .10},
    "vital_weights": {"hrv": .20, "rhr": .20, "duration": .28, "regularity": .12, "activity": .20},
    "source_support": {"synthetic": .9, "named": .8, "unknown": .6},
    "quality_partial": .75, "outlier": 3.5, "trend": 1,
    "measurement_bands_hours":6,"hr_minimum_samples":3,"hr_minimum_bands":3,
    "timing_current_minimum":5,"timing_current_dates":7,"display_score_decimals":1,
    "display_support_decimals":2,"replay_tolerance":1e-9,
    "lag_weights": [.5, .3, .2], "review_fast": [5, 7, 1], "review_slow": [21, 28, .5],
    "decisions": "analytics-decisions-0.1.0", "serialization": "python-json-sorted-v1",
    "floors": {"heart_rate":1,"resting_heart_rate":1,"hrv_sdnn":.05,"respiratory_rate":.5,
               "oxygen_saturation":.5,"wrist_temperature":.1,"steps":500,"active_energy":50,
               "basal_energy":50,"vo2_max":1,"walking_heart_rate_average":1,"sleep_duration":15,"sleep_timing":15},
    "sparse_minima": {"oxygen_saturation":{28:7,90:21},"wrist_temperature":{28:10,90:30},
                      "vo2_max":{90:9},"walking_heart_rate_average":{7:5,28:14,90:45}},
}


def plain(value):
    if hasattr(value, "model_dump"):
        return plain(value.model_dump(mode="json"))
    if is_dataclass(value):
        return plain(asdict(value))
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Naive serialization timestamp")
        return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (UUID, Enum)):
        return str(value)
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [plain(v) for v in value]
    return value


def canonical(value) -> str:
    return json.dumps(plain(value), sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def fingerprint(value) -> str:
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def snapshot(records) -> dict:
    members = [{"entity_type": type(r).__name__, "content": plain(r)} for r in records]
    members.sort(key=canonical)
    return {"serialization": PARAMETERS["serialization"], "members": members}


def runtime_manifest() -> dict:
    return {"python": platform.python_version(), "pydantic": version("pydantic"),
            "sqlalchemy": version("sqlalchemy"), "tzdata": version("tzdata")}
