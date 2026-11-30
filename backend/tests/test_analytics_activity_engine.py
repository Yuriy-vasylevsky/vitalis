from datetime import date

import pytest

from analytics_helpers import approved_synthetic
from app.analytics.activity_engine import activity_component,recent_activity_component
from app.analytics.baseline_engine import BaselineBook


def test_symmetric_adherence_and_unknown_routine():
    # A zero-MAD reference uses the approved 500-step numerical floor.
    view,book,b=approved_synthetic('steps',[8000.]*40+[8500.,7500.]+[8000.]*58)
    a=activity_component(view,book,b.stream,date(2026,2,10))
    c=activity_component(view,book,b.stream,date(2026,2,11))
    assert a.value==pytest.approx(200/3) and c.value==pytest.approx(200/3)
    assert activity_component(view,BaselineBook(),b.stream,date(2026,2,10)).value is None


def test_lag_requires_all_three_dates():
    view,book,b=approved_synthetic('steps',[8000.]*40+[None]+[8000.]*59)
    c=recent_activity_component(view,book,b.stream,date(2026,2,12))
    assert c.value is None and c.reason=='three_lag_dates_required'
