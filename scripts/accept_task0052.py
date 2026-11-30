"""Local-only migration acceptance; original history is never migrated in place."""
import argparse
from datetime import datetime,date
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import sys
from time import perf_counter

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from app.analytics.persistence import AnalyticsStore,restore_book
from app.analytics.storage_integrity import MigrationRequiredError
from app.analytics.engine import AnalyticsEngine
from app.analytics.versioning import fingerprint,canonical
from app.services.synthetic import ProfileDataset


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def connect_readonly(path):return sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)


def rows(path):
    c=connect_readonly(path)
    try:return {t:c.execute(f'SELECT * FROM "{t}"').fetchall() for t, in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:c.close()


def verify(c):
    expected={'analytics_results':541,'analytics_runs':543,'analytics_approval_ledger':15,'analytics_component_approvals':1580}
    actual={t:c.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in expected}
    assert actual==expected,actual
    assert c.execute('PRAGMA user_version').fetchone()[0]==2
    assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert c.execute('PRAGMA foreign_key_check').fetchall()==[]
    invalid=c.execute('''SELECT count(*) FROM analytics_component_approvals ca
        LEFT JOIN analytics_components comp ON comp.calculation_id=ca.calculation_id AND comp.name=ca.component
        LEFT JOIN analytics_approval_ledger a ON a.approval_id=ca.approval_id
        WHERE comp.calculation_id IS NULL OR a.approval_id IS NULL OR comp.anchor_id IS NULL OR comp.anchor_id!=a.anchor_id''').fetchone()[0]
    missing=c.execute('''SELECT count(*) FROM analytics_components comp LEFT JOIN analytics_component_approvals ca
        ON comp.calculation_id=ca.calculation_id AND comp.name=ca.component
        WHERE comp.anchor_id IS NOT NULL AND ca.approval_id IS NULL''').fetchone()[0]
    assert invalid==missing==0
    return {'counts':actual,'invalid_component_approvals':invalid,'missing_component_approvals':missing,'integrity':'ok','foreign_key_check':[]}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--project',type=Path,required=True);args=parser.parse_args()
    root=args.project.resolve();original=root/'local-data/task004-verified/analytics.sqlite'
    disposable=root/'documentation/task0051-remediation/evidence-run1/migrated-original.sqlite'
    backup=root/'local-data/historical-backups/task0052/analytics-legacy.sqlite'
    working=root/'local-data/development/analytics.sqlite'
    out=root/'documentation/task0052-readiness'
    assert sha(original)=='4b730f50872571abedb2748e7cfc4f6acfb30318a81b1c5b95977867b515d67a'
    for path in (backup,working,out):
        if path.exists():raise FileExistsError(f'Refusing to overwrite {path}')
    out.mkdir(parents=True);backup.parent.mkdir(parents=True,exist_ok=True);working.parent.mkdir(parents=True,exist_ok=True)
    before=sha(original);prior_disposable=sha(disposable)
    # Byte content remains unchanged; the DOS read-only attribute is intentional protection.
    original.chmod(stat.S_IREAD)
    shutil.copyfile(original,backup);backup.chmod(stat.S_IREAD)
    shutil.copyfile(original,working)
    assert sha(backup)==sha(working)==before
    for target in (original,working):
        previous=sha(target)
        try:AnalyticsStore(target)
        except MigrationRequiredError as exc:error=str(exc)
        else:raise AssertionError('Unmigrated database opened automatically')
        assert sha(target)==previous
    legacy=rows(original)
    review=connect_readonly(disposable)
    try:disposable_verification=verify(review)
    finally:review.close()
    start=perf_counter();store=AnalyticsStore(working,migrate=True)
    try:
        working_initial=verify(store.connection)
        migrated=rows(working);old_migrated=rows(disposable)
        assert all(migrated[t]==legacy[t] for t in legacy)
        assert all(sorted(migrated[t],key=canonical)==sorted(old_migrated[t],key=canonical)
                   for t in old_migrated if t!='analytics_schema_migrations')
        initial_hash=sha(working)
        keys=[r[0] for r in store.connection.execute('SELECT calculation_id FROM analytics_results ORDER BY calculation_id')]
        replayed=[]
        for index,key in enumerate(keys,1):
            store.replay(key);replayed.append(key)
            if index%50==0:print(f'Historical replay {index}/{len(keys)}',flush=True)
        # A real new-version save and retry, only on the development copy.
        selected=store.connection.execute('SELECT calculation_id,context,snapshot_id FROM analytics_results WHERE value IS NOT NULL ORDER BY target_date LIMIT 1').fetchone()
        old_key,context,snapshot_id=selected;context=json.loads(context)
        payload=json.loads(store.connection.execute('SELECT payload FROM analytics_snapshots WHERE snapshot_id=?',(snapshot_id,)).fetchone()[0])
        mapping={'UserProfile':'user','HealthMetric':'health_metrics','SleepSession':'sleep_sessions','WorkoutSession':'workouts','DailySummary':'daily_summaries','LifestyleLog':'lifestyle_logs'}
        data={k:[] for k in mapping.values()}
        for member in payload['members']:
            key=mapping[member['entity_type']]
            if key=='user':data[key]=member['content']
            else:data[key].append(member['content'])
        engine=AnalyticsEngine(ProfileDataset.model_validate(data),as_of=datetime.fromisoformat(context['as_of']),
                               book=restore_book(context['book']),streams=context['streams'],epoch=context['epoch'])
        score=next(s for s in engine.calculate(date.fromisoformat(context['day'])) if s.kind==context['kind'])
        new_key=store.save(engine,score,supersedes=old_key)
        assert canonical(store.replay(new_key))==canonical(score)
        assert store.save(engine,score,supersedes=old_key)==new_key
        store.replay(old_key)
        counts={t:store.connection.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in working_initial['counts']}
        assert counts=={'analytics_results':542,'analytics_runs':545,'analytics_approval_ledger':15,'analytics_component_approvals':1585},counts
        assert store.connection.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert store.connection.execute('PRAGMA foreign_key_check').fetchall()==[]
        settings={p:store.connection.execute('PRAGMA '+p).fetchone()[0] for p in ('user_version','foreign_keys','recursive_triggers','busy_timeout','journal_mode','synchronous')}
    finally:store.close()
    after=rows(working)
    # Verify all prior rows survive even when their tables have appended new rows.
    assert all(set(map(canonical,values)).issubset(set(map(canonical,after[t]))) for t,values in old_migrated.items() if t!='analytics_schema_migrations')
    assert sha(original)==sha(backup)==before and sha(disposable)==prior_disposable
    result={'original':{'path':str(original),'sha256':sha(original),'read_only':bool(original.stat().st_file_attributes&stat.FILE_ATTRIBUTE_READONLY)},
            'backup':{'path':str(backup),'sha256':sha(backup),'read_only':bool(backup.stat().st_file_attributes&stat.FILE_ATTRIBUTE_READONLY)},
            'disposable':{'path':str(disposable),'sha256':sha(disposable),'verification':disposable_verification},
            'working':{'path':str(working),'sha256_after_migration':initial_hash,'sha256_after_persistence':sha(working),'initial':working_initial,'final_counts':counts,'connection':settings},
            'historical_replayed':len(replayed),'replayed_ids':replayed,'legacy_open_error':error,
            'persistence':{'new_calculation_id':new_key,'supersedes':old_key,'retry_idempotent':True,'new_and_old_replay':'PASS'},
            'all_previous_rows_preserved':True,'elapsed_seconds':perf_counter()-start}
    (out/'verification.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='replayed_ids'},indent=2),flush=True)


if __name__=='__main__':main()
