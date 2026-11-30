from datetime import date

from analytics_helpers import approved_synthetic
from app.analytics.sleep_engine import duration_component,regularity_component,timing_change


def test_sleep_zero_not_missing_and_circular_regularity():
    view,book,b=approved_synthetic('sleep_duration',[450.]*40+[0.,None]+[450.]*58)
    assert duration_component(view,book,b.stream,date(2026,2,10)).value==0
    assert duration_component(view,book,b.stream,date(2026,2,11)).value is None
    timing,tbook,tbase=approved_synthetic('sleep_timing',[1435.]*40+[5.]*60)
    c=regularity_component(timing,tbook,tbase.stream,date(2026,2,15))
    assert c.raw_value==10 and c.value is not None


def test_no_approved_sleep_reference_is_unavailable():
    view,book,b=approved_synthetic('sleep_timing')
    assert regularity_component(view,book,b.stream,date(2026,1,30)).value is None


def test_monthly_timing_comparison_respects_circle_and_nonoverlap():
    view,book,b=approved_synthetic('sleep_timing',[1435.]*40+[5.]*60)
    result=timing_change(view,b.stream,date(2026,3,8),28)
    assert result['status']=='available' and result['comparison']=='nonoverlapping'
    assert not set(result['input_ids'])&set(result['reference_input_ids'])
