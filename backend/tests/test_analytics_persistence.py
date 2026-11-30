from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
import json
import sqlite3

import pytest

from app.analytics.baseline_engine import build_baseline
from app.analytics.data_quality import midnight
from app.analytics.engine import AnalyticsEngine, FEATURES
from app.analytics.persistence import AnalyticsStore
from app.analytics.versioning import canonical


def synthetic_engine(data):
    engine=AnalyticsEngine(data,as_of=datetime(2026,10,1,tzinfo=UTC))
    end=midnight(date(2026,8,5),engine.view.timezone)
    engine.configure_streams(end)
    for feature in FEATURES:
        candidate=build_baseline(engine.view,feature,engine.streams[feature],end,snapshot_id=engine.snapshot_id)
        engine.book.approve(candidate,decision_at=end+timedelta(minutes=5),effective_at=end+timedelta(minutes=5),
                            actor='synthetic-evaluation-config',reason='Fixed initial evaluation cutoff; no automatic replacement')
    return engine


def test_local_persistence_replay_idempotence_and_immutable_history(datasets,tmp_path):
    engine=synthetic_engine(datasets['profile_a'])
    score=engine.calculate(date(2026,8,22))[0]
    store=AnalyticsStore(tmp_path/'synthetic-analytics.sqlite')
    try:
        key=store.save(engine,score)
        assert canonical(store.replay(key))==canonical(score)
        assert store.save(engine,score)==key
        assert store.connection.execute('SELECT count(*) FROM analytics_results').fetchone()[0]==1
        assert store.connection.execute('SELECT count(*) FROM analytics_runs').fetchone()[0]==2
        with pytest.raises(sqlite3.IntegrityError,match='immutable'):
            store.connection.execute('UPDATE analytics_results SET value=0')
        store.connection.rollback()
        changed=replace(score,algorithm_version='synthetic-test-version-0.3.0')
        new_key=store.save(engine,changed,supersedes=key)
        assert new_key!=key
        assert canonical(store.replay(key))==canonical(score)
        assert canonical(store.replay(new_key))==canonical(changed)
    finally:
        store.close()


def test_transaction_rollback_and_cross_user_reference(datasets):
    engine=synthetic_engine(datasets['profile_a'])
    score=engine.calculate(date(2026,8,22))[0]
    store=AnalyticsStore()
    try:
        with pytest.raises(ValueError,match='Cross-user'):
            store.save(engine,replace(score,user_id='other-synthetic-user'))
        assert store.connection.execute('SELECT count(*) FROM analytics_results').fetchone()[0]==0
        key=store.save(engine,score)
        with pytest.raises(ValueError,match='same user/kind/date/epoch'):
            store.save(engine,engine.calculate(date(2026,8,23))[0],supersedes=key)
        assert store.connection.execute('SELECT count(*) FROM analytics_results').fetchone()[0]==1
    finally:
        store.close()


def test_midtransaction_failure_has_no_partial_results_or_snapshots(datasets):
    engine=synthetic_engine(datasets['profile_a'])
    # Synthetic tampering simulates an inconsistent candidate, not a real user record.
    engine.book.candidates=(replace(engine.book.approvals[0].baseline,snapshot_id='unknown-synthetic-snapshot'),)
    store=AnalyticsStore()
    try:
        with pytest.raises(ValueError,match='content hash'):
            store.save(engine,engine.calculate(date(2026,8,22))[0])
        assert store.connection.execute('SELECT count(*) FROM analytics_snapshots').fetchone()[0]==0
        assert store.connection.execute('SELECT count(*) FROM analytics_algorithms').fetchone()[0]==0
        assert store.connection.execute('SELECT count(*) FROM analytics_results').fetchone()[0]==0
        assert store.connection.execute('SELECT status FROM analytics_runs').fetchone()[0]=='failed:ValueError'
    finally:
        store.close()


def test_corrected_current_input_creates_revision_and_original_replays(datasets):
    engine=synthetic_engine(datasets['profile_a'])
    day=date(2026,8,22)
    store=AnalyticsStore()
    try:
        original=engine.calculate(day)[0]
        key=store.save(engine,original)
        from app.analytics.data_quality import metric_day
        metrics=[m.model_copy(update={'value':m.value+8}) if m.metric_type=='resting_heart_rate' and metric_day(m,engine.view.timezone)==day else m
                 for m in engine.dataset.health_metrics]
        data=engine.dataset.model_copy(update={'health_metrics':metrics})
        changed=AnalyticsEngine(data,as_of=engine.as_of,book=engine.book,streams=engine.streams)
        changed_result=changed.calculate(day)[0]
        new_key=store.save(changed,changed_result,supersedes=key)
        assert new_key!=key
        assert canonical(store.replay(key))==canonical(original)
        assert canonical(store.replay(new_key))==canonical(changed_result)
    finally:
        store.close()


def test_archived_runtime_required_and_algorithm_manifest_conflicts(datasets):
    engine=synthetic_engine(datasets['profile_a'])
    score=engine.calculate(date(2026,8,22))[0]
    store=AnalyticsStore()
    try:
        key=store.save(engine,score)
        original_bundle=store.bundle
        store.bundle={'synthetic-test':'changed implementation'}
        with pytest.raises(ValueError,match='archived algorithm'):
            store.replay(key)
        with pytest.raises(ValueError,match='different parameter/code manifest'):
            store.save(engine,score)
        store.bundle=original_bundle
        assert canonical(store.replay(key))==canonical(score)
    finally:
        store.close()


def test_duplicate_quarantine_result_is_persistable_and_replayable(datasets):
    engine=synthetic_engine(datasets['profile_a'])
    from app.analytics.data_quality import metric_day
    record=next(m for m in engine.dataset.health_metrics if m.metric_type=='hrv_sdnn' and m.value is not None
                and date(2026,8,15)<=metric_day(m,engine.view.timezone)<=date(2026,8,28))
    day=metric_day(record,engine.view.timezone)
    store=AnalyticsStore()
    try:
        store.save_snapshot(engine.snapshot)
        data=engine.dataset.model_copy(update={'health_metrics':engine.dataset.health_metrics+[record]})
        quarantined=AnalyticsEngine(data,as_of=engine.as_of,book=engine.book,streams=engine.streams)
        score=quarantined.calculate(day)[0]
        assert score.value is None
        key=store.save(quarantined,score)
        assert canonical(store.replay(key))==canonical(score)
        assert store.connection.execute('SELECT count(*) FROM analytics_members WHERE snapshot_id=? AND entity_id=?',
                                        (quarantined.snapshot_id,str(record.metric_id))).fetchone()[0]==0
    finally:
        store.close()


def test_correction_inside_approved_reference_requires_review(datasets):
    engine=synthetic_engine(datasets['profile_a'])
    anchor=next(a.baseline for a in engine.book.approvals if a.baseline.feature=='resting_heart_rate')
    record_id=anchor.input_ids[0]
    metrics=[m.model_copy(update={'value':m.value+.01}) if str(m.metric_id)==record_id else m for m in engine.dataset.health_metrics]
    changed=AnalyticsEngine(engine.dataset.model_copy(update={'health_metrics':metrics}),as_of=engine.as_of,
                            book=engine.book,streams=engine.streams)
    scores=changed.calculate(date(2026,8,22))
    assert all(s.value is None for s in scores)
    assert all(next(c for c in s.components if c.name=='rhr').reason=='reference_inputs_changed' for s in scores)
    store=AnalyticsStore()
    try:
        original=engine.calculate(date(2026,8,22))[0]
        key=store.save(engine,original)
        new_key=store.save(changed,scores[0],supersedes=key)
        assert canonical(store.replay(key))==canonical(original)
        assert store.replay(new_key).value is None
    finally:
        store.close()
