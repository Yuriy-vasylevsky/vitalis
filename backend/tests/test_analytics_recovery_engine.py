from datetime import date

import pytest

from app.analytics.recovery_engine import recovery_score
from app.analytics.types import Component


def test_full_core_arithmetic_and_nominal_support():
    parts={n:Component(n,v,.8) for n,v in zip(('hrv','rhr','duration','regularity'),(80,60,90,70))}
    core=recovery_score('synthetic-user',date(2026,1,1),parts)
    assert core.value==pytest.approx(68.6/.9) and core.support==pytest.approx(.72)
    assert core.variant=='core_only' and core.completeness==pytest.approx(.9)
    parts['load']=Component('load',50,.8)
    full=recovery_score('synthetic-user',date(2026,1,1),parts)
    assert full.value==pytest.approx(73.6) and full.support==pytest.approx(.8)
    for name in ('hrv','rhr','duration','regularity'):
        assert recovery_score('synthetic-user',date(2026,1,1),{k:v for k,v in parts.items() if k!=name}).value is None
