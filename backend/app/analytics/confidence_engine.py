"""Operational evidence support, never a calibrated probability."""

from statistics import mean

from app.analytics.types import Baseline, Component, Observation


def component_support(reference: Baseline, observations: tuple[Observation, ...], expected: int) -> float:
    if expected <= 0 or len({o.day for o in observations}) != len(observations) or len(observations) > expected:
        raise ValueError("Invalid support denominator or duplicate dates")
    valid = [o for o in observations if o.value is not None and o.reason is None and o.quality > 0]
    if not valid:
        return 0.0
    current = len(valid) / expected * mean(o.quality for o in valid)
    provenance = min(reference.provenance, *(o.provenance for o in valid))
    return provenance * min(reference.coverage * reference.quality, current)


def score_support(components: dict[str, Component], weights: dict[str, float]) -> float:
    return sum(weight * components[name].support for name, weight in weights.items()
               if name in components and components[name].available)
