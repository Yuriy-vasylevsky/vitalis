from datetime import date

from analytics_helpers import approved_synthetic
from app.analytics.cardiovascular_engine import analyze_cardiovascular,describe_recorded_metric,rhr_component


def test_rhr_outlier_retained_and_recovery_exclusion():
    view,book,b=approved_synthetic('resting_heart_rate',[60.]*40+[70.]*60)
    c=rhr_component(view,book,b.stream,date(2026,2,15))
    assert c.deviation==10 and c.diagnostics['unusual'] and c.raw_value==70
    assert c.value==0
    assert analyze_cardiovascular(view,book,b.stream,date(2026,3,1))['weekly']['median']==70
    result=describe_recorded_metric(view,'cardio_recovery',b.stream,date(2026,3,1))
    assert result['composite_weight']==0 and result['protocol']=='unknown'
