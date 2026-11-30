"""Shared gate/normalization code used by the individual domain engines."""

from datetime import date, timedelta
from statistics import median

from app.analytics.baseline_engine import FLOORS, BaselineBook, build_baseline, deviation, transform
from app.analytics.confidence_engine import component_support
from app.analytics.data_quality import is_outlier, midnight
from app.analytics.types import Component, DailyView


def clip(value: float, low: float = -3, high: float = 3) -> float:
    return min(high, max(low, value))


def penalty(adverse: float) -> float:
    return 100 * clip(adverse, 0, 3) / 3


def selected_days(view: DailyView, feature: str, stream: tuple[str, ...], day: date, length: int = 1):
    return tuple(o for o in view.series(feature, stream) if day - timedelta(days=length-1) <= o.day <= day)


def scalar_component(view: DailyView, book: BaselineBook, feature: str, name: str,
                     stream: tuple[str, ...], day: date, direction: float, symmetric=False) -> Component:
    start, end = midnight(day, view.timezone), midnight(day+timedelta(days=1), view.timezone)
    reference, reason = book.select(view, feature, stream, start)
    current = selected_days(view, feature, stream, day)
    base = dict(name=name, period_start=start, period_end=end)
    if reason:
        return Component(**base, value=None, reason=reason)
    base.update(baseline_id=reference.baseline_id, reference=reference.raw_median,
                diagnostics={"baseline_count": reference.count, "baseline_expected_dates": reference.expected_dates,
                             "baseline_coverage": reference.coverage, "baseline_quality": reference.quality,
                             "baseline_age_days": (start-reference.window_end).total_seconds()/86400,
                             "source": list(stream), "baseline_window_start": reference.window_start.isoformat(),
                             "baseline_window_end": reference.window_end.isoformat(), "mature": reference.mature})
    if len(current) != 1 or current[0].value is None or current[0].reason:
        return Component(**base, value=None, reason=current[0].reason if len(current)==1 and current[0].reason else "current_measurement_unavailable")
    observation = current[0]
    if set(observation.input_ids) & set(reference.input_ids):
        return Component(**base, value=None, reason="reference_evaluation_overlap")
    z = deviation(reference, observation.value)
    support = component_support(reference, current, 1)
    adverse = abs(z) if symmetric else direction*z
    base["diagnostics"].update(unusual=is_outlier(z), current_count=1, current_expected_dates=1,
                               current_quality=observation.quality, provenance=min(reference.provenance, observation.provenance),
                               scale=reference.scale, floor=reference.scale == FLOORS[feature])
    return Component(**base, value=100-penalty(adverse) if support >= .6 else None,
                     support=support, reason=None if support >= .6 else "insufficient_support",
                     raw_value=observation.value, deviation=z, unit=observation.unit, input_ids=observation.input_ids)


def trend(view: DailyView, feature: str, stream: tuple[str, ...], day: date, length: int) -> dict:
    if length not in {7, 28, 90}:
        raise ValueError("Unsupported trend length")
    current = [o for o in selected_days(view, feature, stream, day, length) if o.value is not None and not o.reason and o.quality > 0]
    minimum = {7: 5, 28: 21, 90: 63}[length]
    if len(current) < minimum:
        return {"status": "unavailable", "reason": "insufficient_current_dates", "count": len(current), "expected": length}
    raw = median(o.value for o in current)
    result = {"status": "available", "count": len(current), "expected": length, "median": raw,
              "mad": median(abs(o.value-raw) for o in current), "input_ids": sorted({i for o in current for i in o.input_ids})}
    if length == 90:
        return {**result, "comparison": "overlapping_context_only"}
    start = midnight(day-timedelta(days=length-1), view.timezone)
    reference = build_baseline(view, feature, stream, start, snapshot_id=view.snapshot_id)
    if reference.center is None:
        return {**result, "comparison": "unavailable", "comparison_reason": list(reference.reasons)}
    delta = raw-reference.raw_median
    z = (median(transform(feature, o.value) for o in current)-reference.center)/reference.scale
    return {**result, "comparison": "nonoverlapping", "delta": delta,
            "delta_percent": 100*delta/reference.raw_median if reference.raw_median > 0 else None,
            "delta_z": z, "notable": abs(z) >= 1, "reference_id": reference.baseline_id,
            "reference_input_ids": list(reference.input_ids)}
