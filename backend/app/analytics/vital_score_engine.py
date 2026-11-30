"""All-input personal-pattern score; Recovery is never an input."""

from app.analytics.confidence_engine import score_support
from app.analytics.types import Component, Score
from app.analytics.versioning import ALGORITHM_VERSION, PARAMETERS


def vital_score(user_id, day, components: dict[str, Component], *, algorithm_version=ALGORITHM_VERSION) -> Score:
    weights = PARAMETERS['vital_weights']
    available = {name: components[name] for name in weights if name in components and components[name].available}
    completeness = sum(weights[n] for n in available)
    support = score_support(available, weights)
    reasons = [f'{name}:{components[name].reason or "insufficient_support"}' if name in components else f'{name}:missing_component'
               for name in weights if name not in available]
    if support < .60:
        reasons.append('insufficient_total_support')
    value = None if reasons else sum(weights[n]*c.value for n,c in available.items())
    return Score('vital', str(user_id), day, value, support, completeness, 'all_components',
                 tuple(components.get(n, Component(n,None,reason='missing_component')) for n in weights),
                 tuple(weights.items()) if value is not None else (), tuple(reasons), algorithm_version)
