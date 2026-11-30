from dataclasses import replace

import pytest

from analytics_helpers import approved_synthetic
from app.analytics.confidence_engine import component_support,score_support
from app.analytics.types import Component


def test_support_distinct_from_score_and_missing_denominator():
    view,_,b=approved_synthetic('resting_heart_rate')
    assert component_support(b,view.observations[-5:],7)==pytest.approx(.9*5/7)
    assert component_support(b,(),1)==0
    with pytest.raises(ValueError):
        component_support(b,(view.observations[0],view.observations[0]),2)
    components={n:Component(n,100,.8) for n in ('hrv','rhr','duration','regularity')}
    assert score_support(components,{'hrv':.25,'rhr':.25,'duration':.28,'regularity':.12,'load':.1})==pytest.approx(.72)
