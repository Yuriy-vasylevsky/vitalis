from datetime import date

import pytest

from app.analytics.explanations import explain,rounded
from app.analytics.recovery_engine import recovery_score
from app.analytics.types import Component


def test_traceable_contributions_and_nonmedical_wording():
    result=recovery_score('synthetic-user',date(2026,1,1),{n:Component(n,80,.8) for n in ('hrv','rhr','duration','regularity')})
    description=explain(result)
    assert sum(c['contribution'] for c in description['components'] if c['contribution'] is not None)==pytest.approx(result.value)
    assert sum(c['lost_points'] for c in description['components'] if c['lost_points'] is not None)==pytest.approx(100-result.value)
    assert description['missing_components']==['load']
    assert 'does not indicate perfect health' in description['interpretation']
    assert rounded(99.96)=='100.0' and result.value==80
