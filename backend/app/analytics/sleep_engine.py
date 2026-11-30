"""Recorded-session descriptors; unknown sleep/stages stay unknown."""

from datetime import timedelta
from statistics import median
from zoneinfo import ZoneInfo

from app.analytics.baseline_engine import build_baseline, circular_distance
from app.analytics.common import penalty, scalar_component, selected_days, trend
from app.analytics.confidence_engine import component_support
from app.analytics.data_quality import midnight
from app.analytics.types import Component


def duration_component(view, book, stream, day):
    return scalar_component(view, book, "sleep_duration", "duration", stream, day, -1)


def regularity_component(view, book, stream, day):
    start = midnight(day-timedelta(days=6), view.timezone)
    end = midnight(day+timedelta(days=1), view.timezone)
    reference, reason = book.select(view, "sleep_timing", stream, start)
    base = dict(name="regularity", value=None, period_start=start, period_end=end)
    if reason:
        return Component(**base, reason=reason)
    current = tuple(o for o in selected_days(view, "sleep_timing", stream, day, 7) if o.value is not None and not o.reason and o.quality > 0)
    base.update(baseline_id=reference.baseline_id, reference=reference.center, unit="minutes",
                input_ids=tuple(sorted({i for o in current for i in o.input_ids})))
    if len(current) < 5:
        return Component(**base, reason="insufficient_timing_dates")
    if set(base['input_ids']) & set(reference.input_ids):
        return Component(**base, reason="reference_evaluation_overlap")
    distance = median(circular_distance(o.value, reference.theta) for o in current)
    z = (distance-reference.center)/reference.scale
    support = component_support(reference, current, 7)
    base.update(value=100-penalty(z) if support >= .6 else None, raw_value=distance, deviation=z, support=support,
                reason=None if support >= .6 else "insufficient_support",
                diagnostics={"current_count": len(current), "current_expected_dates": 7, "baseline_count": reference.count,
                             "baseline_expected_dates": reference.expected_dates, "baseline_coverage": reference.coverage,
                             "baseline_age_days": (start-reference.window_end).total_seconds()/86400,
                             "theta": reference.theta, "source": list(stream), "scale": reference.scale,
                             "offset_transition": len({midnight(o.day, view.timezone).astimezone(ZoneInfo(view.timezone)).utcoffset() for o in current}) > 1})
    return Component(**base)


def describe_sleep(view, stream, day, length=7):
    if length not in {7, 28}:
        raise ValueError("Unsupported sleep descriptor period")
    timing = [o for o in selected_days(view, "sleep_timing", stream, day, length) if o.value is not None and not o.reason]
    features = {f: {o.day: o for o in selected_days(view, f, stream, day, length)} for f in
                ("sleep_duration", "time_in_bed", "awake_minutes", "rem_minutes", "core_minutes", "deep_minutes")}
    stages = ("rem_minutes", "core_minutes", "deep_minutes")
    available = {f: sum(features[f].get(o.day) is not None and features[f][o.day].value is not None for o in timing) for f in stages}
    complete = [o.day for o in timing if all(features[f].get(o.day) is not None and features[f][o.day].value is not None for f in (*stages, "sleep_duration"))
                and features['sleep_duration'][o.day].value > 0]
    denominator = sum(features['sleep_duration'][d].value for d in complete)
    ratios = []
    for o in timing:
        awake, bed = features['awake_minutes'].get(o.day), features['time_in_bed'].get(o.day)
        if awake and bed and awake.value is not None and bed.value is not None and bed.value > 0:
            ratios.append(awake.value/bed.value)
    minimum = {7: 5, 28: 21}[length]
    return {"known_sessions": len(timing), "stage_availability": {f: available[f]/len(timing) if timing else None for f in stages},
            "stage_shares": {f: sum(features[f][d].value for d in complete)/denominator if denominator else None for f in stages},
            "complete_stage_sessions": len(complete), "awake_fraction_count": len(ratios),
            "median_awake_fraction": median(ratios) if len(ratios) >= minimum else None,
            "awakening_count": None, "limitation": "Recorded time-in-bed midpoint and stage estimates are not polysomnography."}


def analyze_sleep(view, book, stream, day):
    return {"duration": duration_component(view, book, stream, day), "regularity": regularity_component(view, book, stream, day),
            "weekly": trend(view, "sleep_duration", stream, day, 7), "monthly": trend(view, "sleep_duration", stream, day, 28),
            "long_context":trend(view,"sleep_duration",stream,day,90),
            "weekly_timing_change":timing_change(view,stream,day,7),"monthly_timing_change":timing_change(view,stream,day,28),
            "weekly_sessions": describe_sleep(view, stream, day, 7), "monthly_sessions": describe_sleep(view, stream, day, 28)}


def timing_change(view,stream,day,length):
    if length not in {7,28}:
        raise ValueError('Unsupported timing trend window')
    current=tuple(o for o in selected_days(view,'sleep_timing',stream,day,length) if o.value is not None and not o.reason)
    if len(current)<{7:5,28:21}[length]:
        return {'status':'unavailable','reason':'insufficient_timing_dates','count':len(current)}
    start=midnight(day-timedelta(days=length-1),view.timezone)
    reference=build_baseline(view,'sleep_timing',stream,start,snapshot_id=view.snapshot_id)
    if reference.theta is None:
        return {'status':'unavailable','reason':'insufficient_reference','count':len(current)}
    distance=median(circular_distance(o.value,reference.theta) for o in current)
    return {'status':'available','comparison':'nonoverlapping','count':len(current),'expected_dates':length,
            'current_distance_minutes':distance,'reference_distance_minutes':reference.center,
            'delta_minutes':distance-reference.center,'delta_z':(distance-reference.center)/reference.scale,
            'reference_id':reference.baseline_id,'input_ids':sorted({i for o in current for i in o.input_ids}),
            'reference_input_ids':list(reference.input_ids)}
