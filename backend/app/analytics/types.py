"""Immutable analytics values; existing health contracts are unchanged."""

from dataclasses import dataclass, field
from datetime import date, datetime
from math import isfinite


@dataclass(frozen=True)
class Observation:
    user_id: str
    feature: str
    day: date
    value: float | None
    unit: str
    stream: tuple[str, ...]
    input_ids: tuple[str, ...]
    quality: float = 1.0
    provenance: float = .9
    reason: str | None = None
    known_at: datetime | None = None
    input_hashes: tuple[str, ...] = ()

    def __post_init__(self):
        if self.value is not None and (isinstance(self.value, bool) or not isfinite(self.value)):
            raise ValueError("Observation must contain a finite numeric value or null")
        if not 0 <= self.quality <= 1 or not 0 <= self.provenance <= 1:
            raise ValueError("Invalid observation support")


@dataclass(frozen=True)
class DailyView:
    user_id: str
    timezone: str
    epoch: str
    observations: tuple[Observation, ...]
    issues: tuple[str, ...] = ()
    snapshot_id: str = "synthetic-view"

    def series(self, feature: str, stream: tuple[str, ...]) -> tuple[Observation, ...]:
        return tuple(o for o in self.observations if o.feature == feature and o.stream == stream)

    def streams(self, feature: str) -> tuple[tuple[str, ...], ...]:
        return tuple(sorted({o.stream for o in self.observations if o.feature == feature}))


@dataclass(frozen=True)
class Baseline:
    baseline_id: str
    user_id: str
    feature: str
    timezone: str
    epoch: str
    stream: tuple[str, ...]
    snapshot_id: str
    window_start: datetime
    window_end: datetime
    window_days: int
    dates: tuple[date, ...]
    expected_dates: int
    input_ids: tuple[str, ...]
    raw_median: float | None
    raw_mad: float | None
    center: float | None
    scale: float | None
    quality: float
    provenance: float
    mature: bool
    theta: float | None = None
    reasons: tuple[str, ...] = ()
    latest_input_at: datetime | None = None
    observations_hash: str = ""

    @property
    def count(self) -> int:
        return len(self.dates)

    @property
    def coverage(self) -> float:
        return self.count / self.expected_dates if self.expected_dates else 0.0

    @property
    def score_ready(self) -> bool:
        return (not self.reasons and self.window_days == 28 and self.mature
                and self.count >= 21 and self.coverage >= .75)


@dataclass(frozen=True)
class Component:
    name: str
    value: float | None
    support: float = 0.0
    reason: str | None = None
    raw_value: float | None = None
    reference: float | None = None
    deviation: float | None = None
    unit: str | None = None
    baseline_id: str | None = None
    input_ids: tuple[str, ...] = ()
    period_start: datetime | None = None
    period_end: datetime | None = None
    diagnostics: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.value is not None and (isinstance(self.value, bool) or not isfinite(self.value) or not 0 <= self.value <= 100):
            raise ValueError("Invalid component score")
        if not isfinite(self.support) or not 0 <= self.support <= 1:
            raise ValueError("Invalid component support")

    @property
    def available(self) -> bool:
        return self.value is not None and self.reason is None and self.support >= .60


@dataclass(frozen=True)
class Score:
    kind: str
    user_id: str
    day: date
    value: float | None
    support: float
    completeness: float
    variant: str
    components: tuple[Component, ...]
    weights: tuple[tuple[str, float], ...]
    reasons: tuple[str, ...]
    algorithm_version: str

    @property
    def status(self) -> str:
        return "available" if self.value is not None else "unavailable"
