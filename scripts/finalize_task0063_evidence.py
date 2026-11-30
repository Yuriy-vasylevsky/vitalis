"""Summarize measured runs and independently check protected files read-only."""
from collections import Counter
import json
from pathlib import Path
import sqlite3
from verify_task0062_preservation import ROOT, EXPECTED, digest

if __name__ == '__main__':
    source = Path(__file__).resolve().parents[1]
    evidence = source / 'documentation/task0063-validation'
    runs = {}
    for directory in evidence.iterdir():
        if not (directory / 'results.json').is_file(): continue
        raw = json.loads((directory / 'results.json').read_text())
        cases = []
        for case in raw['cases']:
            failures = [row for row in case['rows'] if not row['ok']]
            cases.append({key: case[key] for key in ('workload', 'clients', 'seconds', 'requests', 'failures')})
            cases[-1]['failure_types'] = dict(Counter(row['error'] for row in failures))
            cases[-1]['failed_routes'] = dict(Counter(row['path'].rsplit('/', 1)[-1] for row in failures))
        runs[directory.name] = cases
    actual = {name: digest(ROOT / name) for name in EXPECTED}
    assert actual == EXPECTED
    c = sqlite3.connect((ROOT / 'local-data/development/analytics.sqlite').as_uri() + '?mode=ro', uri=True)
    try:
        counts = {table: c.execute('SELECT count(*) FROM ' + table).fetchone()[0] for table in ('analytics_results', 'analytics_runs', 'analytics_approval_ledger', 'analytics_component_approvals')}
        assert list(counts.values()) == [542, 545, 15, 1585]
        assert c.execute('PRAGMA user_version').fetchone()[0] == 2
        assert c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert c.execute('PRAGMA foreign_key_check').fetchall() == []
    finally: c.close()
    protected = json.loads((ROOT / 'documentation/task0051-remediation/final-checks/summary.json').read_text())['production_file_hashes']
    assert all(digest(ROOT / name) == value for name, value in protected.items())
    for name in ('backend/app/main.py', 'backend/app/api/contracts.py', 'backend/app/services/analytics_read.py'):
        assert digest(source / name) == digest(ROOT / name)
    result = {'runs': runs, 'database_hashes': actual, 'counts': counts, 'schema': 2, 'integrity': 'ok', 'foreign_key_check': [], 'unchanged_analytics_modules': len(protected), 'physical_iphone_tested': False}
    (evidence / 'summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'counts': counts, 'unchanged_databases': len(actual), 'unchanged_analytics_modules': len(protected), 'measured_runs': len(runs)}, indent=2))
