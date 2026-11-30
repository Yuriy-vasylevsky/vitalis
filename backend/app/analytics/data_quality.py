"""Validated source inputs and strict slice-level duplicate quarantine."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from pydantic import TypeAdapter, ValidationError

from app.schemas.health import HealthMetric, SleepSession, Source, Timestamp, UserProfile, WorkoutSession
from app.services.data_integrity import IDENTIFIERS, duplicate_key

BANDS = {"hrv_sdnn", "resting_heart_rate", "respiratory_rate", "wrist_temperature", "vo2_max"}


def aware(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("An explicit aware timestamp is required")
    return value.astimezone(UTC)


def midnight(day: date, timezone: str) -> datetime:
    return datetime.combine(day, time(), ZoneInfo(timezone)).astimezone(UTC)


def metric_day(record: HealthMetric, timezone: str) -> date:
    return (record.interval_start or record.measured_at).astimezone(ZoneInfo(timezone)).date()


def event_day(record, timezone: str) -> date:
    if isinstance(record, HealthMetric):
        return metric_day(record, timezone)
    instant = record.start_time if isinstance(record, WorkoutSession) else record.end_time
    return instant.astimezone(ZoneInfo(timezone)).date()


def stream_key(record, timezone: str, epoch: str) -> tuple[str, ...]:
    if isinstance(record, HealthMetric):
        band = str(record.measured_at.astimezone(ZoneInfo(timezone)).hour // 6) if record.metric_type.value in BANDS else "all"
        return (str(record.user_id), str(record.source), record.device or "", record.measurement_method, record.unit, epoch, band)
    return (str(record.user_id), str(record.source), epoch)


def provenance(record) -> float:
    if record.is_synthetic:
        return .9
    return .8 if isinstance(record, HealthMetric) and record.device else .6


def quality(record) -> float:
    return {"complete": 1.0, "partial": .75}.get(str(record.data_quality), 0.0)


def is_outlier(deviation: float | None) -> bool:
    return deviation is not None and abs(deviation) > 3.5


@dataclass(frozen=True)
class QuarantineSlice:
    feature: str
    day: date | None
    stream: tuple[str | None, ...] | None

    def matches(self, feature: str, day: date, stream: tuple[str, ...]) -> bool:
        family_match=self.feature==feature or (self.feature=='all_metrics' and feature not in {'sleep','workout_duration'})
        return (family_match and (self.day is None or self.day==day)
                and (self.stream is None or (len(self.stream)==len(stream)
                     and all(a is None or a==b for a,b in zip(self.stream,stream)))))


def malformed_scope(payload, cls, fallback, timezone, epoch) -> QuarantineSlice:
    """Recover identity only, never repair or accept the malformed measurement.

    Unknown time is a wildcard within the identifiable source; completely unknown
    identity is conservatively quarantined only within its record family.
    """
    if not isinstance(payload,dict): return QuarantineSlice(fallback,None,None)
    def parsed(field,annotation):
        try:return TypeAdapter(annotation).validate_python(payload.get(field))
        except (ValueError,TypeError):return None
    def text(field):
        value=payload.get(field)
        return value if isinstance(value,str) and value else None
    user=parsed('user_id',UserProfile.model_fields['user_id'].annotation)
    source=parsed('source',Source)
    user,source=str(user) if user else None,str(source) if source else None
    if cls is HealthMetric:
        feature=text('metric_type') or fallback
        instant=parsed('measured_at',Timestamp)
        interval=parsed('interval_start',Timestamp)
        day=(interval or instant).astimezone(ZoneInfo(timezone)).date() if (interval or instant) else None
        raw_device=payload.get('device')
        device='' if raw_device is None else (raw_device if isinstance(raw_device,str) else None)
        band=str(instant.astimezone(ZoneInfo(timezone)).hour//6) if instant and feature in BANDS else (None if feature in BANDS else 'all')
        stream=(user,source,device,text('measurement_method'),text('unit'),epoch,band)
        identifiable=bool(user or source or device)
    else:
        feature=fallback
        instant=parsed('start_time' if cls is WorkoutSession else 'end_time',Timestamp)
        day=instant.astimezone(ZoneInfo(timezone)).date() if instant else None
        stream=(user,source,epoch)
        identifiable=bool(user or source)
    return QuarantineSlice(feature,day,stream if identifiable else None)


@dataclass(frozen=True)
class ValidatedBatch:
    profile: UserProfile
    metrics: tuple[HealthMetric, ...]
    sleep: tuple[SleepSession, ...]
    workouts: tuple[WorkoutSession, ...]
    issues: tuple[str, ...]
    blocked: tuple[QuarantineSlice, ...]
    as_of: datetime
    epoch: str


def validate_inputs(profile, metrics=(), sleep=(), workouts=(), *, as_of: datetime, epoch: str = "initial") -> ValidatedBatch:
    as_of = aware(as_of)
    profile = UserProfile.model_validate(profile.model_dump() if isinstance(profile, UserProfile) else profile)
    accepted, issues, blocked = [], [], set()
    zone = profile.timezone
    for cls, items, fallback in ((HealthMetric, metrics, "all_metrics"), (SleepSession, sleep, "sleep"), (WorkoutSession, workouts, "workout_duration")):
        for raw in items:
            payload = raw.model_dump() if isinstance(raw, cls) else raw
            try:
                record = cls.model_validate(payload)
            except (ValidationError, TypeError, ValueError):
                blocked.add(malformed_scope(payload,cls,fallback,zone,epoch))
                issues.append(f"invalid_{cls.__name__}")
                continue
            feature = str(record.metric_type) if isinstance(record, HealthMetric) else fallback
            day = event_day(record, zone)
            if str(record.user_id) != str(profile.user_id) or record.is_synthetic != profile.is_synthetic:
                blocked.add(QuarantineSlice(feature,day,stream_key(record,zone,epoch)))
                issues.append("profile_provenance_mismatch")
                continue
            event_end = record.measured_at if isinstance(record, HealthMetric) else record.end_time
            if event_end > as_of or (isinstance(record, HealthMetric) and record.created_at > as_of):
                issues.append("after_as_of")
                continue
            accepted.append(record)
    ids, keys = defaultdict(list), defaultdict(list)
    for record in accepted:
        ids[(type(record), getattr(record, IDENTIFIERS[type(record)]))].append(record)
        keys[(type(record), duplicate_key(record))].append(record)
    for group in (*ids.values(), *keys.values()):
        if len(group) > 1:
            issues.append("duplicate_conflict")
            for record in group:
                feature = str(record.metric_type) if isinstance(record, HealthMetric) else ("sleep" if isinstance(record, SleepSession) else "workout_duration")
                day = event_day(record, zone)
                blocked.add(QuarantineSlice(feature,day,stream_key(record,zone,epoch)))
    return ValidatedBatch(profile, tuple(r for r in accepted if isinstance(r, HealthMetric)),
                          tuple(r for r in accepted if isinstance(r, SleepSession)),
                          tuple(r for r in accepted if isinstance(r, WorkoutSession)),
                          tuple(sorted(set(issues))), tuple(sorted(blocked, key=str)), as_of, epoch)


def completeness(known: int, expected: int) -> float:
    if expected <= 0 or not 0 <= known <= expected:
        raise ValueError("Invalid completeness denominator")
    return known / expected
