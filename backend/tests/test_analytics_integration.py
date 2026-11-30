from datetime import date,timedelta

import pytest

from app.analytics.explanations import explain
from app.analytics.persistence import AnalyticsStore
from app.analytics.versioning import canonical
from test_analytics_persistence import synthetic_engine


@pytest.mark.parametrize('profile',['profile_a','profile_b','profile_c'])
def test_synthetic_profiles_have_real_availability_and_replay(datasets,profile):
    engine=synthetic_engine(datasets[profile])
    assert all(score.value is None for score in engine.calculate(date(2026,7,10)))
    results=[score for i in range(90) for score in engine.calculate(date(2026,7,1)+timedelta(days=i))]
    assert any(score.value is not None for score in results)
    assert any(score.value is None for score in results)
    assert all(0<=score.value<=100 for score in results if score.value is not None)
    assert all(0<=score.support<=1 for score in results)
    store=AnalyticsStore()
    try:
        for kind in ('recovery','vital'):
            score=next(score for score in results if score.kind==kind and score.value is not None)
            assert canonical(store.replay(store.save(engine,score)))==canonical(score)
    finally:
        store.close()


def test_daily_review_creates_candidates_but_keeps_explicit_anchors(datasets):
    engine=synthetic_engine(datasets['profile_a'])
    original=tuple(a.baseline.baseline_id for a in engine.book.approvals)
    for i in range(90):
        engine.review_day(date(2026,7,1)+timedelta(days=i))
    assert tuple(a.baseline.baseline_id for a in engine.book.approvals)==original
    assert len(engine.book.candidates)>5
    assert any(e['state']=='pending' for e in engine.book.events)


def test_cardio_recovery_is_numerically_inert_and_future_day_is_unavailable(datasets):
    from app.analytics.engine import AnalyticsEngine
    engine=synthetic_engine(datasets['profile_a'])
    changed_metrics=[m.model_copy(update={'value':m.value+10}) if m.metric_type=='cardio_recovery' and m.value is not None else m
                     for m in engine.dataset.health_metrics]
    changed=AnalyticsEngine(engine.dataset.model_copy(update={'health_metrics':changed_metrics}),as_of=engine.as_of,
                            book=engine.book,streams=engine.streams)
    for old,new in zip(engine.calculate(date(2026,8,22)),changed.calculate(date(2026,8,22))):
        assert (old.value,old.support,old.completeness,old.variant)==(new.value,new.support,new.completeness,new.variant)
    for result in engine.calculate(date(2026,10,2)):
        assert result.value is None
        assert all(c.reason=='target_day_incomplete' for c in result.components)
