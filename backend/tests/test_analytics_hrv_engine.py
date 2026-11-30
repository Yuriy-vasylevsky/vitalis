from datetime import date
from math import log1p

import pytest

from analytics_helpers import approved_synthetic
from app.analytics.baseline_engine import transform
from app.analytics.hrv_engine import analyze_hrv,hrv_component


def test_hrv_log_formula_and_missing_current():
    view,book,b=approved_synthetic('hrv_sdnn', [50.]*40+[None]+[40.]*59)
    assert b.center==log1p(50)
    assert transform('hrv_sdnn',0)==0
    component=hrv_component(view,book,b.stream,date(2026,2,12))
    assert component.deviation==pytest.approx((log1p(40)-log1p(50))/.05)
    assert component.value==0
    assert hrv_component(view,book,b.stream,date(2026,2,10)).value is None
    analysis=analyze_hrv(view,book,b.stream,date(2026,3,1))
    assert analysis['monthly']['comparison']=='nonoverlapping'
