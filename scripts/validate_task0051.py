"""Synthetic-only remediation evidence. Never migrate the original history in place.

Run from either checkout using its existing backend venv. Creates a fresh output
directory (or refuses to overwrite one), copies original audit probes unchanged,
and explicitly migrates only a disposable copy of TASK004's database.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.util
import json
import shutil
import sqlite3
import sys
from time import perf_counter

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'))
from app.analytics.persistence import AnalyticsStore
from app.analytics.storage_integrity import MigrationRequiredError
from app.analytics.versioning import canonical,fingerprint,PARAMETERS


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def logical_tables(path):
    c=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    try:
        return {table:fingerprint(sorted(c.execute(f'SELECT * FROM "{table}"').fetchall(),key=canonical))
                for table, in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:c.close()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    audit=ROOT/'documentation/task005-audit'
    result={'synthetic_only':True,'parameters_hash':fingerprint(PARAMETERS)}
    # Exact original functions; scratch worker's __file__ now points into new evidence.
    for name in ('agent_math','agent_storage'):
        shutil.copy2(audit/f'{name}.py',out/f'{name}.py')
    math=load('task0051_math',out/'agent_math.py');storage=load('task0051_storage',out/'agent_storage.py')
    probes={
        'recurring_math':math.recurring_review(),
        'recurring_storage':storage.repeated_episode(),
        'source_quarantine':math.cross_source_quarantine(),
        'activation_conflict':storage.concurrent_activation_conflict(),
        'replace_protection':storage.replace_and_replay_blind_spot(),
        'interruption':storage.interrupted_transaction(),
    }
    try:math.scheduled_rollback()
    except ValueError as exc:probes['schedule']={'rejected':True,'reason':str(exc)}
    else:raise AssertionError('Backwards schedule accepted')
    assert probes['recurring_math']['new_unresolved_events']>0 and not probes['recurring_math']['replacement_approved_without_ack']
    assert probes['recurring_storage']['new_pending_events']>0 and not probes['recurring_storage']['replacement_without_new_ack_accepted']
    source=probes['source_quarantine'];assert any(o['value']==source['valid_selected_source_value'] for o in source['observed'])
    assert probes['activation_conflict']['second_activation_conflict_rejected'] and not probes['activation_conflict']['second_result_saved']
    replace=probes['replace_protection'];assert replace['replace_rejected'] and replace['persisted_value_after_replace']==replace['original_value']==replace['replay_returned_value']
    crash=probes['interruption'];assert crash['worker_exit']==73 and crash['results_after_recovery']==1 and crash['runs_after_recovery']==1
    assert crash['integrity']=='ok' and crash['foreign_key_check']==[]
    (out/'original_probes.json').write_text(json.dumps(probes,indent=2)+'\n',encoding='utf-8')
    print('Original adversarial probes: PASS',flush=True)
    # Original golden calculations untouched; redirect output assignment only.
    source=(audit/'golden_checks.py').read_text(encoding='utf-8')
    source=source.replace('OUT=Path(__file__).parent',f'OUT=Path({str(out)!r})')
    exec(compile(source,str(audit/'golden_checks.py'),'exec'),{'__file__':str(audit/'golden_checks.py'),'__name__':'task0051_golden'})
    golden=json.loads((out/'golden_results.json').read_text());assert golden['failed']==0
    oracle=load('task0051_oracle',audit/'audit_driver.py');oracle.OUT=out
    oracle.availability_audit()
    independent=json.loads((out/'independent_oracle.json').read_text());assert independent['rows_checked']==540 and independent['mismatches']==[]
    original=Path('C:/Projects/VITALIS/local-data/task004-verified/analytics.sqlite')
    before=digest(original);tables=logical_tables(original)
    copied=out/'migrated-original.sqlite';shutil.copy2(original,copied)
    try:AnalyticsStore(copied)
    except MigrationRequiredError:pass
    else:raise AssertionError('Legacy migration was not explicit')
    assert digest(copied)==before
    started=perf_counter();store=AnalyticsStore(copied,migrate=True)
    try:
        assert all(logical_tables(copied)[table]==value for table,value in tables.items())
        keys=[r[0] for r in store.connection.execute('SELECT calculation_id FROM analytics_results ORDER BY calculation_id')]
        for index,key in enumerate(keys,1):
            store.replay(key)
            if index%50==0:print(f'Historical replay: {index}/{len(keys)}',flush=True)
        historical={'results_replayed':len(keys),'original_sha256_before':before,'original_sha256_after':digest(original),
                    'legacy_tables_unchanged':list(tables),'schema_version':store.connection.execute('PRAGMA user_version').fetchone()[0],
                    'integrity':store.connection.execute('PRAGMA integrity_check').fetchone()[0],
                    'foreign_key_check':store.connection.execute('PRAGMA foreign_key_check').fetchall(),
                    'migration_and_replay_seconds':perf_counter()-started,'migrated_copy':str(copied)}
        assert historical['integrity']=='ok' and historical['foreign_key_check']==[] and before==historical['original_sha256_after']
    finally:store.close()
    result.update({'original_probes':'PASS','golden_checks_passed':golden['passed'],
                   'oracle_rows':540,'oracle_mismatches':0,'historical':historical})
    (out/'summary.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2),flush=True)


if __name__=='__main__':main()
