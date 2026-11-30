"""All scenarios here are fictional synthetic validation fixtures."""

from dataclasses import replace
from datetime import UTC,date,datetime,timedelta
from math import log1p
from uuid import uuid4

import pytest

from analytics_helpers import approved_synthetic
from app.analytics.activity_engine import activity_component
from app.analytics.aggregation import aggregate
from app.analytics.baseline_engine import BaselineBook,build_baseline,reference_dates
from app.analytics.data_quality import midnight,validate_inputs
from app.analytics.hrv_engine import hrv_component
from app.analytics.recovery_engine import recovery_score
from app.analytics.sleep_engine import describe_sleep
from app.analytics.types import Component,DailyView,Observation
from app.analytics.vital_score_engine import vital_score
from app.schemas.health import Quality
from test_analytics_baseline_engine import synthetic_view


@pytest.mark.parametrize('window,minimum',[(7,5),(28,21),(90,63)])
@pytest.mark.parametrize('offset',[-1,0,1])
@pytest.mark.parametrize('feature',['hrv_sdnn','resting_heart_rate','steps'])
def test_exact_distinct_valid_date_thresholds(window,minimum,offset,feature):
    count=minimum+offset
    view=synthetic_view(feature,[60.]*count+[None]*(window-count))
    end=midnight(date(2026,1,1)+timedelta(days=window),'UTC')
    reference=build_baseline(view,feature,('synthetic-stream',),end,window,snapshot_id='synthetic-snapshot')
    assert reference.count==count
    assert (reference.center is not None)==(count>=minimum)
    assert reference.expected_dates==window


@pytest.mark.parametrize('offset,available',[(-1,True),(0,False),(1,False)])
def test_expiry_exact_boundary_in_seconds(offset,available):
    view,book,b=approved_synthetic('steps',[8000.]*100)
    at=b.window_end+timedelta(days=56,seconds=offset)
    assert (book.select(view,'steps',b.stream,at)[0] is not None)==available


def test_duplicate_daily_dates_cannot_inflate_baseline():
    view=synthetic_view('resting_heart_rate',[60.]*28)
    duplicate=replace(view,observations=view.observations+(view.observations[0],))
    with pytest.raises(ValueError,match='Duplicate daily'):
        build_baseline(duplicate,'resting_heart_rate',('synthetic-stream',),datetime(2026,1,29,tzinfo=UTC),snapshot_id='synthetic-snapshot')


def test_finite_inputs_with_overflowed_derived_statistic_never_activate():
    view=synthetic_view('resting_heart_rate',[1e308]*28)
    end=datetime(2026,1,29,tzinfo=UTC)
    reference=build_baseline(view,'resting_heart_rate',('synthetic-stream',),end,snapshot_id='synthetic-snapshot')
    assert reference.center is None and 'nonfinite_derived_statistic' in reference.reasons
    with pytest.raises(ValueError,match='Mature candidate'):
        BaselineBook().approve(reference,decision_at=end,effective_at=end,actor='synthetic-reviewer',reason='synthetic overflow case')


def test_review_cadence_counts_valid_dates_not_calendar_dates():
    view,book,b=approved_synthetic('steps',[8000.]*28+[None]*4+[8000.]*68)
    assert book.propose_due(view,'steps',b.stream,b.window_end+timedelta(days=7),'synthetic-snapshot') is None
    candidate=book.propose_due(view,'steps',b.stream,b.window_end+timedelta(days=11),'synthetic-snapshot')
    assert candidate is not None
    assert book.propose_due(view,'steps',b.stream,b.window_end+timedelta(days=12),'synthetic-snapshot') is None
    assert len(book.approvals)==1


def test_explicit_replacement_and_append_only_review_resolution():
    view,book,b=approved_synthetic('resting_heart_rate',[60.]*28+[65.]*72)
    book.monitor(b,view.observations,date(2026,2,10))
    pending=tuple(e['event_id'] for e in book.events if e['state']=='pending')
    for event_id in pending:
        book.disposition(event_id,actor='synthetic-reviewer',reason='Acknowledged fictional routine change',at=datetime(2026,3,1,tzinfo=UTC))
    cutoff=datetime(2026,3,1,tzinfo=UTC)
    candidate=build_baseline(view,b.feature,b.stream,cutoff,snapshot_id='synthetic-snapshot')
    book.approve(candidate,decision_at=cutoff,effective_at=cutoff,actor='synthetic-reviewer',reason='Explicit synthetic replacement')
    assert book.select(view,b.feature,b.stream,cutoff-timedelta(days=1))[0]==b
    assert book.select(view,b.feature,b.stream,cutoff)[0]==candidate
    assert b.center==60 and candidate.center==65
    assert any(e['state']=='pending' for e in book.events) and any(e['state']=='resolved' for e in book.events)


def test_five_of_seven_and_slow_shift_monitoring():
    view,book,b=approved_synthetic('resting_heart_rate',[60.]*28+[61.]*4+[None]*3+[60.5]*24)
    assert 'persistent_departure' not in book.monitor(b,view.observations,date(2026,2,4))
    assert 'sustained_departure' in book.monitor(b,view.observations,date(2026,3,1))
    assert book.approvals[0].baseline==b


def test_no_future_approval_or_implicit_epoch_change():
    view,book,b=approved_synthetic('steps',[8000.]*100)
    with pytest.raises(ValueError,match='retroactively'):
        BaselineBook().approve(b,decision_at=b.window_end,effective_at=b.window_end-timedelta(seconds=1),actor='synthetic-reviewer',reason='synthetic')
    changed=replace(view,timezone='Europe/Kyiv')
    assert book.select(changed,'steps',b.stream,b.window_end)[0] is None
    with pytest.raises(ValueError,match='local midnight'):
        build_baseline(view,'steps',b.stream,b.window_end+timedelta(hours=1),snapshot_id='synthetic-snapshot')


def test_fall_dst_has_six_whole_dates_and_no_fake_seventh():
    end=midnight(date(2026,11,4),'America/New_York')
    dates=reference_dates(end,7,'America/New_York')
    assert len(dates)==6


def test_incompatible_devices_never_pool_or_backfill(datasets):
    data=datasets['profile_a']
    metric=next(m for m in data.health_metrics if m.metric_type=='hrv_sdnn' and m.value is not None)
    other=metric.model_copy(update={'metric_id':uuid4(),'device':'synthetic-alt-device','value':1000.})
    view=aggregate(validate_inputs(data.user,[metric,other],as_of=datetime(2026,10,1,tzinfo=UTC)))
    assert len(view.streams('hrv_sdnn'))==2
    assert {o.value for o in view.observations}=={metric.value,1000.}


def test_overnight_workout_duplicate_is_quarantined_on_start_date(datasets):
    data=datasets['profile_a']
    original=data.workouts[0]
    start=datetime(2026,7,1,20,30,tzinfo=UTC) # local 23:30 Kyiv
    workout=original.model_copy(update={'start_time':start,'end_time':start+timedelta(hours=2),'duration_minutes':120.})
    view=aggregate(validate_inputs(data.user,workouts=[workout,workout],as_of=datetime(2026,10,1,tzinfo=UTC)))
    assert view.observations[0].day==date(2026,7,1)
    assert view.observations[0].value is None


def test_missing_all_stages_preserves_total_duration(datasets):
    data=datasets['profile_a']
    sleeps=[s.model_copy(update={'rem_minutes':None,'core_minutes':None,'deep_minutes':None,'data_quality':Quality.PARTIAL}) for s in data.sleep_sessions[:8]]
    view=aggregate(validate_inputs(data.user,sleep=sleeps,as_of=datetime(2026,10,1,tzinfo=UTC)))
    stream=view.streams('sleep_duration')[0]
    result=describe_sleep(view,stream,date(2026,7,7),7)
    assert all(v is None for v in result['stage_shares'].values())
    assert all(v==0 for v in result['stage_availability'].values())
    known=next(o for o in view.observations if o.feature=='sleep_duration' and o.value is not None)
    assert known.quality==1
    assert result['awakening_count'] is None


@pytest.mark.parametrize('support,valid',[(.599999,False),(.6,True),(.600001,True)])
def test_full_composite_support_boundaries(support,valid):
    parts={n:Component(n,100,support) for n in ('hrv','rhr','duration','regularity','load','activity')}
    assert (recovery_score('synthetic-user',date(2026,1,1),parts).value is not None)==valid
    assert (vital_score('synthetic-user',date(2026,1,1),parts).value is not None)==valid


def test_optional_loss_may_raise_score_but_not_evidence():
    parts={n:Component(n,100,.8) for n in ('hrv','rhr','duration','regularity')}
    full=recovery_score('synthetic-user',date(2026,1,1),parts|{'load':Component('load',0,.8)})
    core=recovery_score('synthetic-user',date(2026,1,1),parts)
    assert core.value>full.value and core.support<full.support
    assert core.variant!=full.variant


@pytest.mark.parametrize('z,expected',[(-10,0),(-3,0),(-1,200/3),(0,100),(1,100),(10,100)])
def test_hrv_direction_and_saturation(z,expected):
    # log1p values chosen from the declared synthetic baseline, not physiological claims.
    from math import expm1
    value=expm1(log1p(50)+.05*z)
    view,book,b=approved_synthetic('hrv_sdnn',[50.]*40+[value]+[50.]*59)
    result=hrv_component(view,book,b.stream,date(2026,2,10))
    assert result.value==pytest.approx(expected,abs=1e-10)
