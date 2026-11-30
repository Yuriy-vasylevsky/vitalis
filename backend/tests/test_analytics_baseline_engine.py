from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

import pytest

from app.analytics.baseline_engine import BaselineBook, build_baseline, circular_distance, deviation, reference_dates
from app.analytics.data_quality import midnight
from app.analytics.types import DailyView, Observation


def synthetic_view(feature='resting_heart_rate', values=None, timezone='UTC'):
    values = values if values is not None else [60.0]*100
    obs = tuple(Observation('synthetic-user', feature, date(2026, 1, 1)+timedelta(days=i), v,
                            'synthetic-unit', ('synthetic-stream',), (f'synthetic-{i}',)) for i,v in enumerate(values))
    return DailyView('synthetic-user', timezone, 'synthetic-epoch', obs)


def test_math_mad_and_minimum_dates():
    view = synthetic_view(values=[1,2,3,4,5])
    end = datetime(2026, 1, 8, tzinfo=UTC)
    baseline = build_baseline(view, 'resting_heart_rate', ('synthetic-stream',), end, 7, snapshot_id='synthetic-snapshot')
    assert baseline.raw_median == 3 and baseline.raw_mad == 1
    assert baseline.scale == pytest.approx(1.482602218505602)
    assert deviation(baseline, 3) == 0
    short = build_baseline(replace(view, observations=view.observations[:4]), 'resting_heart_rate', ('synthetic-stream',), end, 7, snapshot_id='synthetic-snapshot')
    assert short.center is None


def test_explicit_approval_and_expiry():
    view = synthetic_view()
    end = datetime(2026, 1, 29, tzinfo=UTC)
    b = build_baseline(view, 'resting_heart_rate', ('synthetic-stream',), end, snapshot_id='synthetic-snapshot')
    book = BaselineBook()
    assert book.select(view, b.feature, b.stream, end)[0] is None
    book.approve(b, decision_at=end, effective_at=end, actor='synthetic-reviewer', reason='synthetic test activation')
    assert book.select(view, b.feature, b.stream, end)[0] == b
    assert book.select(view, b.feature, b.stream, end+timedelta(days=56))[1] == 'reference_review_required'
    assert b.center == 60


def test_persistent_adverse_shift_and_seven_valid_dates():
    view = synthetic_view(values=[60.]*28+[65.]*40)
    end = datetime(2026, 1, 29, tzinfo=UTC)
    b = build_baseline(view, 'resting_heart_rate', ('synthetic-stream',), end, snapshot_id='synthetic-snapshot')
    book = BaselineBook()
    book.approve(b, decision_at=end, effective_at=end, actor='synthetic-reviewer', reason='synthetic')
    assert book.propose_due(view, b.feature, b.stream, end+timedelta(days=6), 'synthetic-snapshot') is None
    assert book.propose_due(view, b.feature, b.stream, end+timedelta(days=7), 'synthetic-snapshot') is not None
    assert book.monitor(b, view.observations, date(2026, 2, 4))
    shifted = build_baseline(view, b.feature, b.stream, end+timedelta(days=28), snapshot_id='synthetic-snapshot')
    with pytest.raises(ValueError, match='acknowledgment'):
        book.approve(shifted, decision_at=shifted.window_end, effective_at=shifted.window_end, actor='synthetic-reviewer', reason='synthetic')
    assert book.select(view, b.feature, b.stream, shifted.window_end)[0].center == 60


def test_dst_reference_windows_and_circle():
    assert circular_distance(1435, 5) == 10
    end = midnight(date(2026, 3, 10), 'America/New_York')
    dates = reference_dates(end, 7, 'America/New_York')
    assert len(dates) == 7
    assert all(midnight(d, 'America/New_York') >= end-timedelta(days=7) for d in dates)
