"""SDNN only. No RR reconstruction, RMSSD conversion or stress inference."""

from app.analytics.common import scalar_component, trend


def hrv_component(view, book, stream, day):
    return scalar_component(view, book, "hrv_sdnn", "hrv", stream, day, -1)


def analyze_hrv(view, book, stream, day):
    return {"metric": "hrv_sdnn", "unit": "ms", "component": hrv_component(view, book, stream, day),
            "weekly": trend(view, "hrv_sdnn", stream, day, 7),
            "monthly": trend(view, "hrv_sdnn", stream, day, 28),
            "long_context": trend(view, "hrv_sdnn", stream, day, 90),
            "limitations": "SDNN protocol is not fully represented; this is not a psychological stress measurement."}
