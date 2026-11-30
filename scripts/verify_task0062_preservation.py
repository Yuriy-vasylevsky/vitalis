"""Read-only final database and archived-code checks; no HTTP or calculations."""
import hashlib
import json
from pathlib import Path
import sqlite3

ROOT = Path('C:/Projects/VITALIS')
EXPECTED = {
    'local-data/development/analytics.sqlite': '16e93f8394182e8682a624636e1fe52c473b37dab9fc2c2d006de0f33fb492fe',
    'local-data/task004-verified/analytics.sqlite': '4b730f50872571abedb2748e7cfc4f6acfb30318a81b1c5b95977867b515d67a',
    'local-data/historical-backups/task0052/analytics-legacy.sqlite': '4b730f50872571abedb2748e7cfc4f6acfb30318a81b1c5b95977867b515d67a',
    'documentation/task0051-remediation/evidence-run1/migrated-original.sqlite': '7c65ea5d230597d0eb2b065cf1a0ce3010bc5604efcc677916da829c8060f8c3',
}

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

if __name__ == '__main__':
    actual = {name: digest(ROOT / name) for name in EXPECTED}
    assert actual == EXPECTED
    database = ROOT / 'local-data/development/analytics.sqlite'
    connection = sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)
    try:
        counts = {table: connection.execute('SELECT count(*) FROM ' + table).fetchone()[0] for table in ('analytics_results', 'analytics_runs', 'analytics_approval_ledger', 'analytics_component_approvals')}
        assert list(counts.values()) == [542, 545, 15, 1585]
        assert connection.execute('PRAGMA user_version').fetchone()[0] == 2
        assert connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert connection.execute('PRAGMA foreign_key_check').fetchall() == []
    finally:
        connection.close()
    protected = json.loads((ROOT / 'documentation/task0051-remediation/final-checks/summary.json').read_text())['production_file_hashes']
    assert all(digest(ROOT / name) == value for name, value in protected.items())
    result = {'database_hashes': actual, 'counts': counts, 'schema': 2, 'integrity': 'ok', 'foreign_key_violations': [], 'unchanged_analytics_modules': len(protected)}
    (ROOT / 'documentation/task0062-dashboard/final-preservation.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
