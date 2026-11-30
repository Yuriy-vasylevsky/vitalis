from datetime import date

import pytest

from app.analytics.types import Component
from app.analytics.vital_score_engine import vital_score


def test_vital_weights_no_recovery_reuse_and_support_gate():
    parts={n:Component(n,v,.8) for n,v in zip(('hrv','rhr','duration','regularity','activity'),(80,60,90,70,50))}
    result=vital_score('synthetic-user',date(2026,1,1),parts)
    assert result.value==pytest.approx(.2*80+.2*60+.28*90+.12*70+.2*50)
    parts['recovery']=Component('recovery',0,.8)
    assert vital_score('synthetic-user',date(2026,1,1),parts).value==result.value
    parts['activity']=Component('activity',100,.599999)
    assert vital_score('synthetic-user',date(2026,1,1),parts).value is None
