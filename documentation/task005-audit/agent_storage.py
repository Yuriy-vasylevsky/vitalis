"""Audit-only reproductions. Uses fictional synthetic fixtures and NEW/in-memory DBs.

Run with the project venv Python. No production files or existing databases change.
"""
from pathlib import Path
import sys
sys.path.insert(0, 'C:/Projects/VITALIS/backend')

from datetime import UTC, date, datetime, timedelta
import json
import os
import sqlite3
import subprocess

from app.analytics.types import DailyView, Observation
from app.analytics.baseline_engine import BaselineBook, build_baseline
from app.analytics.data_quality import midnight
from app.analytics.engine import AnalyticsEngine, FEATURES
from app.analytics.persistence import AnalyticsStore
from app.analytics.validation import load_profile


def repeated_episode():
    values=[60.]*28+[62.]*7+[60.]*28+[62.]*7+[60.]*30
    observations=tuple(Observation('synthetic-audit-user','resting_heart_rate',date(2026,1,1)+timedelta(days=i),value,
                                   'bpm',('synthetic-audit-stream',),(f'synthetic-audit-{i}',)) for i,value in enumerate(values))
    view=DailyView('synthetic-audit-user','UTC','synthetic-audit-epoch',observations)
    end=datetime(2026,1,29,tzinfo=UTC)
    reference=build_baseline(view,'resting_heart_rate',('synthetic-audit-stream',),end,snapshot_id='synthetic-audit-snapshot')
    book=BaselineBook()
    book.approve(reference,decision_at=end,effective_at=end,actor='synthetic-reviewer',reason='Explicit fictional initial approval')
    first=book.monitor(reference,observations,date(2026,2,4))
    first_ids={event['event_id'] for event in book.events if event['state']=='pending'}
    for event_id in first_ids:
        book.disposition(event_id,actor='synthetic-reviewer',reason='First fictional episode resolved',at=datetime(2026,2,5,tzinfo=UTC))
    second=book.monitor(reference,observations,date(2026,3,11))
    second_ids={event['event_id'] for event in book.events if event['state']=='pending'}
    cutoff=datetime(2026,3,12,tzinfo=UTC)
    replacement=build_baseline(view,'resting_heart_rate',reference.stream,cutoff,snapshot_id='synthetic-audit-snapshot')
    accepted_without_ack=False
    try:
        book.approve(replacement,decision_at=cutoff,effective_at=cutoff,actor='synthetic-reviewer',reason='Second fictional episode; no acknowledgment supplied')
        accepted_without_ack=True
    except ValueError:
        pass
    return {'synthetic':True,'first_trigger':first,'second_trigger':second,'new_pending_events':len(second_ids-first_ids),
            'replacement_without_new_ack_accepted':accepted_without_ack,'expected':'New pending event; replacement without fresh acknowledgment must fail'}


def make_engine(data):
    engine=AnalyticsEngine(data,as_of=datetime(2026,10,1,tzinfo=UTC))
    cutoff=midnight(date(2026,8,5),engine.view.timezone)
    engine.configure_streams(cutoff)
    for feature in FEATURES:
        candidate=build_baseline(engine.view,feature,engine.streams[feature],cutoff,snapshot_id=engine.snapshot_id)
        engine.book.approve(candidate,decision_at=cutoff+timedelta(minutes=5),effective_at=cutoff+timedelta(minutes=5),
                            actor='synthetic-audit-reviewer',reason='Explicit fictional audit approval')
    return engine


def concurrent_activation_conflict():
    data=load_profile(Path('C:/Projects/VITALIS/test-data/synthetic'),'profile_a')
    first=make_engine(data)
    training_id=next(a.baseline.input_ids[0] for a in first.book.approvals if a.baseline.feature=='resting_heart_rate')
    altered=[metric.model_copy(update={'value':metric.value+.01}) if str(metric.metric_id)==training_id else metric for metric in data.health_metrics]
    second=make_engine(data.model_copy(update={'health_metrics':altered}))
    store=AnalyticsStore() # only a NEW in-memory DB
    try:
        old_key=store.save(first,first.calculate(date(2026,8,22))[0])
        error=None
        new_key=None
        try:
            new_key=store.save(second,second.calculate(date(2026,8,22))[0])
        except Exception as exc:
            error=type(exc).__name__+': '+str(exc)
        missing=0
        if new_key:
            missing=store.connection.execute('''SELECT count(*) FROM analytics_components c
                LEFT JOIN analytics_approvals a ON a.anchor_id=c.anchor_id
                WHERE c.calculation_id=? AND c.anchor_id IS NOT NULL AND a.anchor_id IS NULL''',(new_key,)).fetchone()[0]
        return {'synthetic':True,'second_activation_conflict_rejected':error,'second_result_saved':new_key is not None,
                'components_without_normalized_approval':missing,
                'approval_rows':store.connection.execute('SELECT count(*) FROM analytics_approvals').fetchone()[0],
                'anchor_rows':store.connection.execute('SELECT count(*) FROM analytics_anchors').fetchone()[0],
                'expected':'Reject conflicting (user, feature, stream, effective_at) activation atomically; do not silently ignore it'}
    finally:
        store.close()


def replace_and_replay_blind_spot():
    data=load_profile(Path('C:/Projects/VITALIS/test-data/synthetic'),'profile_a')
    engine=make_engine(data)
    store=AnalyticsStore()
    try:
        score=engine.calculate(date(2026,8,22))[0]
        key=store.save(engine,score)
        columns=[row[1] for row in store.connection.execute('PRAGMA table_info(analytics_results)')]
        row=list(store.connection.execute('SELECT * FROM analytics_results WHERE calculation_id=?',(key,)).fetchone())
        original=row[columns.index('value')]
        row[columns.index('value')]=12.345
        error=None
        try:
            store.connection.execute('INSERT OR REPLACE INTO analytics_results VALUES('+','.join('?' for _ in row)+')',row)
            store.connection.commit()
        except sqlite3.Error as exc:
            error=str(exc)
        replay=store.replay(key)
        persisted=store.connection.execute('SELECT value FROM analytics_results WHERE calculation_id=?',(key,)).fetchone()[0]
        return {'synthetic':True,'replace_rejected':error,'original_value':original,'persisted_value_after_replace':persisted,
                'replay_returned_value':replay.value,'replay_detected_disagreement':False,
                'recursive_triggers':store.connection.execute('PRAGMA recursive_triggers').fetchone()[0],
                'expected':'Reject overwrite or detect stored numerical header mismatch during replay'}
    finally:
        store.close()


def crash_worker(path):
    data=load_profile(Path('C:/Projects/VITALIS/test-data/synthetic'),'profile_a')
    engine=make_engine(data)
    store=AnalyticsStore(path)
    store.save(engine,engine.calculate(date(2026,8,22))[0])
    def terminate(sql):
        if sql.startswith('INSERT INTO analytics_runs'):
            os._exit(73)
    store.connection.set_trace_callback(terminate)
    store.save(engine,engine.calculate(date(2026,8,23))[0])
    raise AssertionError('Crash injection did not execute')


def interrupted_transaction():
    # Fresh filename only; never overwrite or delete a historical audit/database.
    from uuid import uuid4
    path=Path(__file__).parent/f'synthetic-interruption-{uuid4().hex}.sqlite'
    process=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--crash-worker',str(path)],capture_output=True,text=True)
    connection=sqlite3.connect(path)
    try:
        return {'synthetic':True,'worker_exit':process.returncode,
                'results_after_recovery':connection.execute('SELECT count(*) FROM analytics_results').fetchone()[0],
                'dates_retained':connection.execute('SELECT target_date FROM analytics_results').fetchall(),
                'runs_after_recovery':connection.execute('SELECT count(*) FROM analytics_runs').fetchone()[0],
                'foreign_key_check':connection.execute('PRAGMA foreign_key_check').fetchall(),
                'integrity':connection.execute('PRAGMA integrity_check').fetchone()[0],
                'scratch_file':str(path),'expected':'Exit 73; only committed Aug 22 result/run remains; integrity ok'}
    finally:
        connection.close()


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--crash-worker':
        crash_worker(sys.argv[2])
    else:
        print(json.dumps({'repeated_episode':repeated_episode(),'activation_conflict':concurrent_activation_conflict(),
                          'replace_replay':replace_and_replay_blind_spot(),'interruption':interrupted_transaction()},indent=2))
