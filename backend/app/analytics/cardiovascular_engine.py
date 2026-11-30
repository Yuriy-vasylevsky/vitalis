"""Resting-HR comparisons and contextual sample averages, without diagnoses."""

from statistics import median

from app.analytics.common import scalar_component, selected_days, trend


def rhr_component(view, book, stream, day):
    return scalar_component(view, book, "resting_heart_rate", "rhr", stream, day, 1)


def analyze_cardiovascular(view, book, stream, day):
    return {"rhr": rhr_component(view, book, stream, day),
            "weekly": trend(view, "resting_heart_rate", stream, day, 7),
            "monthly": trend(view, "resting_heart_rate", stream, day, 28),
            "long_context": trend(view, "resting_heart_rate", stream, day, 90)}


def describe_recorded_metric(view, feature, stream, day):
    if feature not in {"heart_rate", "cardio_recovery"}:
        raise ValueError("Unsupported contextual metric")
    known = [o.value for o in selected_days(view, feature, stream, day, 28) if o.value is not None and not o.reason]
    return {"metric": feature, "count": len(known), "median": median(known) if len(known) >= 5 else None,
            "minimum": min(known) if known else None, "maximum": max(known) if known else None,
            "composite_weight": 0, "protocol": "unknown" if feature == "cardio_recovery" else "sparse sample average"}
