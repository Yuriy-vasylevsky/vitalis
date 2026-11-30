"""Recovery full/core variants with fixed nominal evidence weights."""

from app.analytics.confidence_engine import score_support
from app.analytics.types import Component, Score
from app.analytics.versioning import ALGORITHM_VERSION, PARAMETERS


def recovery_score(user_id, day, components: dict[str, Component], *, algorithm_version=ALGORITHM_VERSION) -> Score:
    weights = PARAMETERS['recovery_weights']
    available = {name: components[name] for name in weights if name in components and components[name].available}
    completeness = sum(weights[name] for name in available)
    support = score_support(available, weights)
    mandatory = ('hrv','rhr','duration','regularity')
    reasons = [f'{name}:{components[name].reason or "insufficient_support"}' if name in components else f'{name}:missing_component'
               for name in mandatory if name not in available]
    if completeness < .90:
        reasons.append('insufficient_component_completeness')
    if support < .60:
        reasons.append('insufficient_total_support')
    value = None if reasons else sum(weights[n]*c.value for n,c in available.items())/completeness
    variant = 'full' if 'load' in available else 'core_only'
    return Score('recovery', str(user_id), day, value, support, completeness, variant,
                 tuple(components.get(n, Component(n,None,reason='missing_component')) for n in weights),
                 tuple((n, weights[n]/completeness) for n in available) if value is not None else (),
                 tuple(reasons), algorithm_version)
