"""Traceable deterministic explanations with no medical or causal inference."""

from decimal import Decimal, ROUND_HALF_UP

from app.analytics.types import Score
from app.analytics.versioning import plain


def rounded(value: float | None, places: int = 1) -> str | None:
    return None if value is None else str(Decimal(str(value)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def explain(score: Score) -> dict:
    weights = dict(score.weights)
    parts = []
    for component in score.components:
        weight = weights.get(component.name)
        item = plain(component)
        item.update(effective_weight=weight,
                    contribution=weight*component.value if weight is not None and component.available else None,
                    lost_points=weight*(100-component.value) if weight is not None and component.available else None)
        parts.append(item)
    missing = [c.name for c in score.components if not c.available]
    return {"kind":score.kind,"value":score.value,"display_value":rounded(score.value),
            "support_index":score.support,"display_support_index":rounded(score.support,2),"support_label":"Operational data support; not a calibrated probability",
            "nominal_completeness":score.completeness,"variant":score.variant,"status":score.status,
            "reasons":list(score.reasons),"missing_components":missing,"components":parts,
            "algorithm_version":score.algorithm_version,
            "text":("Selected personal-relative penalties were aggregated using the displayed component weights."
                    if score.value is not None else "No score: required observations, approved references or support gates are unavailable."),
            "interpretation":"100 means no selected personal-relative penalty at full precision; it does not indicate perfect health or medical status."}
