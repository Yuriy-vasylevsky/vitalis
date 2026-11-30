"""TASK005.1 adversarial reliability regressions; synthetic data only."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import UTC,date,datetime,timedelta
import json
import sqlite3
from threading import Barrier
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.analytics.aggregation import aggregate
from app.analytics.baseline_engine import BaselineBook,build_baseline
from app.analytics.data_quality import validate_inputs
from app.analytics.engine import AnalyticsEngine
from app.analytics.persistence import AnalyticsStore,book_payload,restore_book
from app.analytics.storage_integrity import IntegrityFailure
from app.analytics.types import DailyView,Observation
from app.analytics.versioning import canonical,fingerprint
from app.schemas.health import Source
from test_analytics_persistence import synthetic_engine


def episode_fixture(values=None):
    values=values or [60.]*28+[65.]*7+[60.]*28+[65.]*7+[60.]*30
    view=DailyView('synthetic-review-user','UTC','test-epoch',tuple(
        Observation('synthetic-review-user','resting_heart_rate',date(2026,1,1)+timedelta(days=i),v,
                    'bpm',('synthetic-stream',),(f'input-{i}',)) for i,v in enumerate(values)))
    baseline=build_baseline(view,'resting_heart_rate',('synthetic-stream',),datetime(2026,1,29,tzinfo=UTC),snapshot_id='synthetic-snapshot')
    book=BaselineBook()
    return view,baseline,book


def approve(book,b,at=None,effective=None):
    return book.approve(b,decision_at=at or b.window_end,effective_at=effective or at or b.window_end,
                        actor='synthetic-reviewer',reason='Explicit synthetic test decision')


def test_two_episodes_require_new_acknowledgment():
    view,b,book=episode_fixture();approve(book,b)
    book.monitor(b,view.observations,date(2026,2,4))
    first=tuple(e for e in book.events if e['state']=='pending')
    assert len(first)==1
    book.monitor(b,view.observations,date(2026,2,4));assert len(book.events)==1
    book.disposition(first[0]['event_id'],actor='reviewer',reason='Resolved',at=datetime(2026,2,5,tzinfo=UTC))
    old=canonical(book.events)
    book.monitor(b,view.observations,date(2026,2,11))
    assert any(e['state']=='rearmed' for e in book.events)
    book.monitor(b,view.observations,date(2026,3,11))
    pending=[e for e in book.events if e['state']=='pending']
    assert len(pending)==2 and pending[0]==first[0] and pending[1]['event_id']!=first[0]['event_id']
    assert canonical(book.events[:2])==old
    count=len(book.events);book.monitor(b,view.observations,date(2026,3,11));assert len(book.events)==count
    candidate=build_baseline(view,b.feature,b.stream,datetime(2026,3,12,tzinfo=UTC),snapshot_id=b.snapshot_id)
    kwargs=dict(decision_at=candidate.window_end,effective_at=candidate.window_end,actor='reviewer',reason='Reviewed')
    for ack in ((),(first[0]['event_id'],)):
        with pytest.raises(ValueError,match='acknowledgment'):book.approve(candidate,acknowledge=ack,**kwargs)
    book.approve(candidate,acknowledge=(pending[1]['event_id'],),**kwargs)


def test_resolution_without_recovery_does_not_rearm():
    view,b,book=episode_fixture([60.]*28+[65.]*70);approve(book,b)
    book.monitor(b,view.observations,date(2026,2,4))
    event=book.events[0]
    book.disposition(event['event_id'],actor='reviewer',reason='Review alone',at=datetime(2026,2,5,tzinfo=UTC))
    book.monitor(b,view.observations,date(2026,2,10))
    assert len([e for e in book.events if e['state']=='pending' and e['trigger']=='persistent_departure'])==1
    assert not any(e['state']=='rearmed' for e in book.events)


def test_schedule_monotonicity_and_audited_cancellation():
    view,old,book=episode_fixture([60.]*28+[65.]*70)
    scheduled=approve(book,old,effective=datetime(2026,3,1,tzinfo=UTC))
    newer=build_baseline(view,old.feature,old.stream,datetime(2026,2,26,tzinfo=UTC),snapshot_id=old.snapshot_id)
    with pytest.raises(ValueError,match='Non-monotonic'):approve(book,newer)
    cancellation=book.cancel_activation(fingerprint(scheduled),actor='owner',reason='Superseded schedule',at=newer.window_end)
    assert book.cancel_activation(fingerprint(scheduled),actor='owner',reason='Superseded schedule',at=newer.window_end)==cancellation
    approve(book,newer)
    for day in (28,):assert book.select(view,old.feature,old.stream,datetime(2026,2,day,tzinfo=UTC))[0]==newer
    assert book.select(view,old.feature,old.stream,datetime(2026,3,1,tzinfo=UTC))[0]==newer
    assert len(book.approvals)==2 and book.events[0]['actor']=='owner'
    assert restore_book(book_payload(book)).events==book.events


def test_two_future_schedules_and_reverse_registration():
    view,old,book=episode_fixture([60.]*28+[65.]*70)
    newer=build_baseline(view,old.feature,old.stream,datetime(2026,2,26,tzinfo=UTC),snapshot_id=old.snapshot_id)
    approve(book,newer,effective=datetime(2026,3,2,tzinfo=UTC))
    approve(book,old,effective=datetime(2026,3,1,tzinfo=UTC))
    assert book.select(view,old.feature,old.stream,datetime(2026,3,1,tzinfo=UTC))[0]==old
    assert book.select(view,old.feature,old.stream,datetime(2026,3,2,tzinfo=UTC))[0]==newer
    bad=BaselineBook();approve(bad,newer,effective=datetime(2026,3,1,tzinfo=UTC))
    with pytest.raises(ValueError,match='Non-monotonic'):approve(bad,old,effective=datetime(2026,3,2,tzinfo=UTC))


@pytest.mark.parametrize('operation',['replace','update','delete'])
def test_history_write_guards(datasets,operation):
    engine=synthetic_engine(datasets['profile_a']);store=AnalyticsStore()
    try:
        score=engine.calculate(date(2026,8,22))[0];key=store.save(engine,score)
        # Even a separately configured connection with recursion disabled cannot REPLACE.
        store.connection.execute('PRAGMA recursive_triggers=OFF')
        with pytest.raises(sqlite3.IntegrityError,match='immutable'):
            if operation=='replace':
                row=list(store.connection.execute('SELECT * FROM analytics_results').fetchone());row[11]=12.345
                store.connection.execute('INSERT OR REPLACE INTO analytics_results VALUES('+','.join('?' for _ in row)+')',row)
            else:store.connection.execute('UPDATE analytics_results SET value=12.345' if operation=='update' else 'DELETE FROM analytics_results')
        store.connection.rollback()
        assert store.replay(key).value==score.value
    finally:store.close()


@pytest.mark.parametrize('target',['value','support','completeness','status','variant','algorithm_version','baseline_version',
                                   'score','component','component_identity','input_link','approval','snapshot','calculation_id'])
def test_replay_detects_tampering_even_without_guards(datasets,target):
    engine=synthetic_engine(datasets['profile_a']);store=AnalyticsStore()
    try:
        key=store.save(engine,engine.calculate(date(2026,8,22))[0])
        # Deliberately disable guards only in this fresh in-memory adversarial DB.
        for name, in store.connection.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall():
            store.connection.execute(f'DROP TRIGGER "{name}"')
        if target in {'value','support','completeness'}:store.connection.execute(f'UPDATE analytics_results SET {target}=0.123')
        elif target in {'status','variant','algorithm_version','baseline_version'}:store.connection.execute(f"UPDATE analytics_results SET {target}='tampered'")
        elif target=='score':
            payload=json.loads(store.connection.execute('SELECT score FROM analytics_results').fetchone()[0]);payload['value']=12.345
            store.connection.execute('UPDATE analytics_results SET score=?',(canonical(payload),))
        elif target=='component':store.connection.execute("UPDATE analytics_components SET payload='{}'")
        elif target=='component_identity':
            store.connection.commit();store.connection.execute('PRAGMA foreign_keys=OFF')
            store.connection.execute("UPDATE analytics_components SET name='forged' WHERE name=(SELECT name FROM analytics_components LIMIT 1)")
        elif target=='input_link':store.connection.execute('DELETE FROM analytics_input_links')
        elif target=='approval':store.connection.execute("UPDATE analytics_approval_ledger SET payload='{}'")
        elif target=='snapshot':store.connection.execute("UPDATE analytics_members SET content='{}'")
        else:
            # Turn off FKs outside a transaction to simulate an inconsistent externally edited identity.
            store.connection.commit();store.connection.execute('PRAGMA foreign_keys=OFF')
            store.connection.execute("UPDATE analytics_results SET calculation_id='forged'");key='forged'
        with pytest.raises((IntegrityFailure,ValueError),match='integrity|mismatch|archived'):store.replay(key)
    finally:store.close()


def conflicting_engines(data):
    first=synthetic_engine(data)
    training_id=next(a.baseline.input_ids[0] for a in first.book.approvals if a.baseline.feature=='resting_heart_rate')
    changed=[m.model_copy(update={'value':m.value+.01}) if str(m.metric_id)==training_id else m for m in data.health_metrics]
    return first,synthetic_engine(data.model_copy(update={'health_metrics':changed}))


def test_independent_book_conflict_is_atomic(datasets):
    first,second=conflicting_engines(datasets['profile_a']);store=AnalyticsStore()
    try:
        score=first.calculate(date(2026,8,22))[0];key=store.save(first,score)
        counts={t:store.connection.execute(f'SELECT count(*) FROM analytics_{t}').fetchone()[0]
                for t in ('snapshots','anchors','approval_ledger','results','components','input_links')}
        with pytest.raises(sqlite3.IntegrityError,match='activation'):store.save(second,second.calculate(score.day)[0])
        assert all(store.connection.execute(f'SELECT count(*) FROM analytics_{t}').fetchone()[0]==n for t,n in counts.items())
        assert store.save(first,score)==key
        assert canonical(store.replay(key))==canonical(score)
        assert store.connection.execute('SELECT count(*) FROM analytics_component_approvals').fetchone()[0]==5
    finally:store.close()


def test_concurrent_writers_conflict_and_safe_retry(datasets,tmp_path):
    engines=conflicting_engines(datasets['profile_a']);path=tmp_path/'concurrent.sqlite'
    AnalyticsStore(path).close();barrier=Barrier(2)
    def write(engine):
        store=AnalyticsStore(path)
        try:
            barrier.wait(timeout=10)
            return ('saved',store.save(engine,engine.calculate(date(2026,8,22))[0]))
        except sqlite3.IntegrityError:return ('rejected',None)
        finally:store.close()
    with ThreadPoolExecutor(2) as pool:results=list(pool.map(write,engines))
    assert sorted(r[0] for r in results)==['rejected','saved']
    store=AnalyticsStore(path)
    try:
        assert store.connection.execute('SELECT count(*) FROM analytics_results').fetchone()[0]==1
        assert store.connection.execute('PRAGMA foreign_key_check').fetchall()==[]
        store.replay(next(r[1] for r in results if r[0]=='saved'))
    finally:store.close()


def scheduled_engine(data,cutoff,effective):
    engine=synthetic_engine(data)
    original=next(a for a in engine.book.approvals if a.baseline.feature=='resting_heart_rate')
    engine.book.approvals=tuple(a for a in engine.book.approvals if a is not original)
    candidate=build_baseline(engine.view,original.baseline.feature,original.baseline.stream,cutoff,snapshot_id=engine.snapshot_id)
    approve(engine.book,candidate,effective=effective)
    return engine


def test_cancel_persist_and_replay_across_activation_boundary(datasets):
    first=synthetic_engine(datasets['profile_a'])
    old=next(a for a in first.book.approvals if a.baseline.feature=='resting_heart_rate')
    future=old.baseline.window_end+timedelta(days=20)
    first=scheduled_engine(datasets['profile_a'],old.baseline.window_end,future)
    scheduled=next(a for a in first.book.approvals if a.baseline.feature=='resting_heart_rate')
    store=AnalyticsStore()
    try:
        before=first.calculate(date(2026,8,18))[0];old_key=store.save(first,before)
        stale=AnalyticsEngine(first.dataset,as_of=first.as_of,book=restore_book(book_payload(first.book)),streams=first.streams)
        at=old.baseline.window_end+timedelta(days=15)
        first.book.cancel_activation(fingerprint(scheduled),actor='owner',reason='Explicit supersession',at=at)
        newer=build_baseline(first.view,old.baseline.feature,old.baseline.stream,at,snapshot_id=first.snapshot_id)
        approve(first.book,newer)
        after=first.calculate(date(2026,8,27))[0];key=store.save(first,after)
        assert canonical(store.replay(old_key))==canonical(before)
        assert canonical(store.replay(key))==canonical(after)
        with pytest.raises(IntegrityFailure,match='Stale approval context'):
            store.save(stale,stale.calculate(date(2026,8,28))[0])
        assert store.save(stale,before)==old_key
        assert store.connection.execute('SELECT count(*) FROM analytics_activation_cancellations').fetchone()[0]==1
        assert store.connection.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    finally:store.close()


def test_concurrent_schedule_registration_rejects_backwards_union(datasets,tmp_path):
    initial=synthetic_engine(datasets['profile_a'])
    cutoff=next(a.baseline.window_end for a in initial.book.approvals)
    engines=(scheduled_engine(datasets['profile_a'],cutoff,cutoff+timedelta(days=20)),
             scheduled_engine(datasets['profile_a'],cutoff+timedelta(days=15),cutoff+timedelta(days=15)))
    path=tmp_path/'schedule-conflict.sqlite';AnalyticsStore(path).close();barrier=Barrier(2)
    def register(engine):
        store=AnalyticsStore(path)
        try:
            barrier.wait(timeout=10);store.save(engine,engine.calculate(date(2026,8,27))[0]);return True
        except sqlite3.IntegrityError:return False
        finally:store.close()
    with ThreadPoolExecutor(2) as pool:assert sorted(pool.map(register,engines))==[False,True]


def test_concurrent_identical_retry(datasets,tmp_path):
    engine=synthetic_engine(datasets['profile_a']);path=tmp_path/'retry.sqlite'
    AnalyticsStore(path).close();barrier=Barrier(2)
    def write(_):
        store=AnalyticsStore(path)
        try:
            barrier.wait(timeout=10)
            return store.save(engine,engine.calculate(date(2026,8,22))[0])
        finally:store.close()
    with ThreadPoolExecutor(2) as pool:keys=list(pool.map(write,range(2)))
    assert keys[0]==keys[1]
    store=AnalyticsStore(path)
    try:
        assert store.connection.execute('SELECT count(*) FROM analytics_results').fetchone()[0]==1
        assert store.connection.execute('SELECT count(*) FROM analytics_runs').fetchone()[0]==2
        store.replay(keys[0])
    finally:store.close()


@pytest.mark.parametrize('scope',['device','method','band','source'])
def test_quarantine_preserves_other_full_stream_dimensions(datasets,scope):
    data=datasets['profile_a'];as_of=datetime(2026,10,1,tzinfo=UTC)
    original=next(m for m in data.health_metrics if str(m.metric_type)=='hrv_sdnn' and m.value is not None)
    change={'metric_id':uuid4()}
    if scope=='device':change['device']='unselected-device'
    elif scope=='method':change['measurement_method']='point_sample' if original.measurement_method!='point_sample' else 'daily_estimate'
    elif scope=='band':change['measured_at']=original.measured_at+timedelta(hours=6)
    else:change['source']=Source.MANUAL
    other=original.model_copy(update=change)
    first=aggregate(validate_inputs(data.user,[original],as_of=as_of))
    changed=aggregate(validate_inputs(data.user,[original,other,other.model_copy(update={'metric_id':uuid4()})],as_of=as_of))
    selected=first.observations[0]
    assert changed.series(selected.feature,selected.stream)==first.observations


def test_identifiable_bad_time_is_isolated_to_device(datasets):
    data=datasets['profile_a'];as_of=datetime(2026,10,1,tzinfo=UTC)
    original=next(m for m in data.health_metrics if str(m.metric_type)=='hrv_sdnn' and m.value is not None)
    bad=original.model_dump(mode='json');bad.update(metric_id=str(uuid4()),device='other-device',measured_at='invalid-time')
    first=aggregate(validate_inputs(data.user,[original],as_of=as_of))
    changed=aggregate(validate_inputs(data.user,[original,bad],as_of=as_of))
    assert changed.observations==first.observations


def test_duplicate_device_engine_and_persistence_invariance(datasets):
    data=datasets['profile_a'];engine=synthetic_engine(data)
    originals=[]
    for day in (date(2026,8,1),date(2026,8,22)):
        originals.append(next(m for m in data.health_metrics if str(m.metric_type)=='hrv_sdnn' and m.value is not None
                              and m.measured_at.astimezone(ZoneInfo(data.user.timezone)).date()==day))
    extras=[]
    for original in originals:
        other=original.model_copy(update={'metric_id':uuid4(),'device':'unselected-device'})
        extras.extend((other,other.model_copy(update={'metric_id':uuid4()})))
    changed=AnalyticsEngine(data.model_copy(update={'health_metrics':[*data.health_metrics,*extras]}),
                            as_of=engine.as_of,book=restore_book(book_payload(engine.book)),streams=engine.streams)
    selected=engine.streams['hrv_sdnn']
    assert fingerprint(changed.view.series('hrv_sdnn',selected))==fingerprint(engine.view.series('hrv_sdnn',selected))
    before=engine.calculate(date(2026,8,22));after=changed.calculate(date(2026,8,22))
    assert canonical(before)==canonical(after)
    store=AnalyticsStore()
    try:
        store.save_snapshot(engine.snapshot)
        for score in after:
            key=store.save(changed,score)
            assert canonical(store.replay(key))==canonical(score)
    finally:store.close()


@pytest.mark.parametrize('malformed',[False,True])
def test_unselected_source_invariance(datasets,malformed):
    data=datasets['profile_a'];engine=synthetic_engine(data)
    selected=engine.streams['hrv_sdnn']
    original=next(m for m in data.health_metrics if str(m.metric_type)=='hrv_sdnn' and m.value is not None)
    other=original.model_copy(update={'metric_id':uuid4(),'device':'unselected-synthetic-device'})
    extras=[other.model_dump(mode='json')]
    if malformed:extras[0]['value']='invalid-number'
    else:extras.append(other.model_copy(update={'metric_id':uuid4()}).model_dump(mode='json'))
    batch=validate_inputs(data.user,[*data.health_metrics,*extras],data.sleep_sessions,data.workouts,as_of=engine.as_of,epoch=engine.view.epoch)
    changed=aggregate(batch)
    assert canonical(changed.series('hrv_sdnn',selected))==canonical(engine.view.series('hrv_sdnn',selected))
    # Reuse the frozen approved references; an unrelated raw snapshot is not a reason to replace them.
    clone=AnalyticsEngine(data,as_of=engine.as_of,book=restore_book(book_payload(engine.book)),streams=engine.streams)
    clone.view=changed
    for day in (date(2026,8,22),date(2026,8,23)):
        assert canonical(clone.calculate(day))==canonical(engine.calculate(day))
    b=engine.book.approvals[0].baseline
    selected_before=engine.book.select(engine.view,b.feature,b.stream,datetime(2026,8,22,tzinfo=UTC))[0]
    selected_after=clone.book.select(changed,b.feature,b.stream,datetime(2026,8,22,tzinfo=UTC))[0]
    assert selected_before==selected_after
