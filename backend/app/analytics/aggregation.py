"""Single-stream daily views; no interpolation or source fallback."""

from collections import defaultdict
from datetime import timedelta
from statistics import mean, median
from zoneinfo import ZoneInfo

from app.analytics.data_quality import ValidatedBatch, metric_day, midnight, provenance, quality, stream_key
from app.analytics.types import DailyView, Observation
from app.schemas.health import TOTAL_METRICS
from app.services.data_integrity import IDENTIFIERS
from app.analytics.versioning import fingerprint, snapshot


def aggregate(batch: ValidatedBatch) -> DailyView:
    profile, zone = batch.profile, batch.profile.timezone
    groups, output = defaultdict(list), []

    def blocked(feature, day, stream):
        return any(scope.matches(feature,day,stream) for scope in batch.blocked)

    def emit(feature, day, value, unit, records, stream, q=1.0, reason=None):
        if midnight(day + timedelta(days=1), zone) > batch.as_of:
            return
        records = sorted(records, key=lambda r: str(getattr(r, IDENTIFIERS[type(r)])))
        output.append(Observation(str(profile.user_id), feature, day, value, unit, stream,
                                  tuple(str(getattr(r, IDENTIFIERS[type(r)])) for r in records),
                                  q, min(provenance(r) for r in records), reason,
                                  max(getattr(r, "created_at", None) or r.end_time for r in records),
                                  tuple(fingerprint(r) for r in records)))

    for record in batch.metrics:
        day = metric_day(record, zone)
        groups[(str(record.metric_type), day, stream_key(record, zone, batch.epoch))].append(record)
    for (feature, day, stream), records in groups.items():
        eligible = [r for r in records if r.value is not None and quality(r) > 0]
        reason = "duplicate_or_invalid" if blocked(feature, day, stream) else None
        value = None
        if feature in {str(m) for m in TOTAL_METRICS}:
            eligible = [r for r in eligible if r.interval_start == midnight(day, zone)
                        and r.interval_end == midnight(day + timedelta(days=1), zone)]
            if len(records) != 1 or len(eligible) != 1:
                reason = reason or "missing_or_conflicting_total"
            else:
                value = eligible[0].value
        elif feature == "heart_rate":
            eligible = [r for r in eligible if r.measurement_method == "point_sample"]
            bands = {r.measured_at.astimezone(ZoneInfo(zone)).hour // 6 for r in eligible}
            if len(eligible) >= 3 and len(bands) >= 3:
                value = mean(r.value for r in eligible)
            else:
                reason = reason or "insufficient_sample_bands"
        elif eligible:
            value = median(r.value for r in eligible)
        else:
            reason = reason or "missing_measurement"
        emit(feature, day, None if reason else value, records[0].unit, records, stream,
             mean(quality(r) for r in eligible) if eligible else 0, reason)
    sleep_groups = defaultdict(list)
    for record in batch.sleep:
        sleep_groups[(record.end_time.astimezone(ZoneInfo(zone)).date(), stream_key(record, zone, batch.epoch))].append(record)
    for (day, stream), records in sleep_groups.items():
        ordered = sorted(records, key=lambda r: (r.start_time, str(r.sleep_session_id)))
        conflict = blocked("sleep", day, stream) or any(a.end_time > b.start_time for a, b in zip(ordered, ordered[1:]))
        primary = min(records, key=lambda r: (-r.time_in_bed_minutes, r.start_time, str(r.sleep_session_id)))
        reason = "sleep_conflict" if conflict else ("suspect" if quality(primary) == 0 else None)
        midpoint = primary.start_time + (primary.end_time - primary.start_time) / 2
        clock = midpoint.astimezone(ZoneInfo(zone))
        timing = clock.hour * 60 + clock.minute + clock.second / 60 + clock.microsecond / 60000000
        fields = {"sleep_duration": (primary.total_sleep_minutes, "minutes"), "sleep_timing": (timing, "clock_minutes"),
                  "time_in_bed": (primary.time_in_bed_minutes, "minutes"), "awake_minutes": (primary.awake_minutes, "minutes"),
                  "rem_minutes": (primary.rem_minutes, "minutes"), "core_minutes": (primary.core_minutes, "minutes"),
                  "deep_minutes": (primary.deep_minutes, "minutes")}
        for feature, (value, unit) in fields.items():
            q = .75 if feature == "sleep_duration" and primary.awake_minutes is None else 1.0
            emit(feature, day, None if reason else value, unit, [primary], stream, q,
                 reason or ("missing_measurement" if value is None else None))
    workout_groups = defaultdict(list)
    for record in batch.workouts:
        workout_groups[(record.start_time.astimezone(ZoneInfo(zone)).date(), stream_key(record, zone, batch.epoch))].append(record)
    for (day, stream), records in workout_groups.items():
        ordered = sorted(records, key=lambda r: r.start_time)
        conflict = blocked("workout_duration", day, stream) or any(a.end_time > b.start_time for a, b in zip(ordered, ordered[1:]))
        emit("workout_duration", day, None if conflict else sum(r.duration_minutes for r in records), "minutes",
             records, stream, reason="workout_conflict" if conflict else None)
    return DailyView(str(profile.user_id), zone, batch.epoch,
                     tuple(sorted(output, key=lambda o: (o.feature, o.day, o.stream))), batch.issues,
                     fingerprint(snapshot([profile, *batch.metrics, *batch.sleep, *batch.workouts])))
