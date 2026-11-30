"""Routine similarity and lagged recorded steps, never an exercise prescription."""

from datetime import timedelta

from app.analytics.baseline_engine import deviation
from app.analytics.common import clip, penalty, scalar_component, selected_days
from app.analytics.confidence_engine import component_support
from app.analytics.data_quality import midnight
from app.analytics.types import Component


def activity_component(view, book, stream, day):
    return scalar_component(view, book, "steps", "activity", stream, day, 1, symmetric=True)


def recent_activity_component(view, book, stream, day):
    start = midnight(day-timedelta(days=3), view.timezone)
    end = midnight(day, view.timezone)
    reference, reason = book.select(view, "steps", stream, start)
    base = dict(name="load", value=None, period_start=start, period_end=end)
    if reason:
        return Component(**base, reason=reason)
    current = selected_days(view, "steps", stream, day-timedelta(days=1), 3)
    base.update(baseline_id=reference.baseline_id, reference=reference.raw_median, unit="count")
    if len(current) != 3 or any(o.value is None or o.reason for o in current):
        return Component(**base, reason="three_lag_dates_required")
    current = tuple(sorted(current, key=lambda o: o.day, reverse=True))
    ids = tuple(sorted({i for o in current for i in o.input_ids}))
    if set(ids) & set(reference.input_ids):
        return Component(**base, reason="reference_evaluation_overlap")
    z = sum(weight*clip(deviation(reference, o.value)) for weight, o in zip((.5, .3, .2), current))
    support = component_support(reference, current, 3)
    base.update(value=100-penalty(z) if support >= .6 else None, support=support, input_ids=ids, deviation=z,
                reason=None if support >= .6 else "insufficient_support",
                raw_value=sum(w*o.value for w,o in zip((.5,.3,.2),current)),
                diagnostics={"daily_steps": [o.value for o in current], "lag_weights": [.5,.3,.2],
                             "current_count":3, "current_expected_dates":3, "baseline_count":reference.count,
                             "baseline_coverage":reference.coverage, "baseline_age_days":(start-reference.window_end).total_seconds()/86400,
                             "source":list(stream)})
    return Component(**base)
