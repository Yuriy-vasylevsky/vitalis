"""Final-source recheck of original probes, oracle, replay and preservation."""
from pathlib import Path
from contextlib import redirect_stdout
import hashlib
import io
import json
import sqlite3
import sys

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'backend'));sys.path.insert(0,str(ROOT/'scripts'))
from validate_task0051 import load,digest
from app.analytics.persistence import AnalyticsStore
from app.analytics.versioning import PARAMETERS,plain


def main():
    out=Path(__file__).parent/'final-checks';out.mkdir(exist_ok=False)
    audit=ROOT/'documentation/task005-audit'
    import shutil
    for name in ('agent_math','agent_storage'):shutil.copy2(audit/f'{name}.py',out/f'{name}.py')
    math=load('final_math',out/'agent_math.py');storage=load('final_storage',out/'agent_storage.py')
    probes={'episode_math':math.recurring_review(),'episode_storage':storage.repeated_episode(),
            'source':math.cross_source_quarantine(),'conflict':storage.concurrent_activation_conflict(),
            'replace':storage.replace_and_replay_blind_spot(),'interruption':storage.interrupted_transaction()}
    try:math.scheduled_rollback()
    except ValueError:probes['backwards_schedule_rejected']=True
    else:raise AssertionError('Schedule accepted')
    assert probes['episode_math']['new_unresolved_events']==1 and not probes['episode_math']['replacement_approved_without_ack']
    assert probes['episode_storage']['new_pending_events']>=1 and not probes['episode_storage']['replacement_without_new_ack_accepted']
    assert not probes['conflict']['second_result_saved'] and probes['conflict']['second_activation_conflict_rejected']
    assert probes['replace']['replace_rejected'] and probes['replace']['original_value']==probes['replace']['persisted_value_after_replace']==probes['replace']['replay_returned_value']
    assert any(o['value']==probes['source']['valid_selected_source_value'] for o in probes['source']['observed'])
    crash=probes['interruption'];assert crash['worker_exit']==73 and crash['results_after_recovery']==crash['runs_after_recovery']==1
    assert crash['integrity']=='ok' and crash['foreign_key_check']==[]
    with redirect_stdout(io.StringIO()):
        oracle=load('final_oracle',audit/'audit_driver.py');oracle.OUT=out;oracle.availability_audit()
        source=(audit/'golden_checks.py').read_text(encoding='utf-8').replace('OUT=Path(__file__).parent',f'OUT=Path({str(out)!r})')
        exec(compile(source,str(audit/'golden_checks.py'),'exec'),{'__file__':str(audit/'golden_checks.py'),'__name__':'final_golden'})
    expected=json.loads((out/'independent_oracle.json').read_text());assert expected['rows_checked']==540 and expected['mismatches']==[]
    golden=json.loads((out/'golden_results.json').read_text());assert golden['passed']==34 and golden['failed']==0
    copied=Path(__file__).parent/'evidence-run1/migrated-original.sqlite'
    store=AnalyticsStore(copied)
    try:
        keys=[]
        for user, in store.connection.execute('SELECT DISTINCT user_id FROM analytics_results ORDER BY user_id'):
            for kind in ('recovery','vital'):
                keys.append(store.connection.execute('SELECT calculation_id FROM analytics_results WHERE user_id=? AND kind=? AND value IS NOT NULL ORDER BY target_date LIMIT 1',(user,kind)).fetchone()[0])
            keys.append(store.connection.execute('SELECT calculation_id FROM analytics_results WHERE user_id=? AND value IS NULL ORDER BY target_date LIMIT 1',(user,)).fetchone()[0])
        for key in keys:store.replay(key)
        manifest=json.loads(store.connection.execute('SELECT manifest FROM analytics_algorithms LIMIT 1').fetchone()[0])
        assert manifest['parameters']==plain(PARAMETERS)
        assert store.connection.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert store.connection.execute('PRAGMA foreign_key_check').fetchall()==[]
    finally:store.close()
    baseline=json.loads((Path(__file__).parent/'original_hashes.json').read_text())
    canonical=Path('C:/Projects/VITALIS')
    allowed={'backend/app/analytics/'+f for f in ('aggregation.py','baseline_engine.py','data_quality.py','engine.py','persistence.py','versioning.py')}
    allowed.update(('README.md','CHANGELOG.md'))
    changed=[name for name,old in baseline.items() if digest(canonical/name)!=old]
    assert not set(changed)-allowed,changed
    production={}
    for path in (ROOT/'backend/app/analytics').glob('*.py'):
        relative=path.relative_to(ROOT)
        assert digest(path)==digest(canonical/relative),str(relative)
        production[str(relative)]=digest(path)
    result={'original_probes':probes,'oracle_rows':540,'oracle_discrepancies':0,'golden_passed':34,
            'final_source_sampled_replays':keys,'protected_original_files_checked':len(baseline),
            'only_authorized_original_files_changed':changed,'production_file_hashes':production,
            'integrity':'ok','foreign_key_check':[]}
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'final_source_checks':'PASS','oracle_rows':540,'golden_passed':34,'sampled_replays':len(keys),'preserved_files_checked':len(baseline)},indent=2))


if __name__=='__main__':main()
