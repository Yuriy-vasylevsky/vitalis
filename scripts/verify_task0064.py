"""Read-only preservation checks for the frontend redesign."""
import json
from pathlib import Path
import sqlite3
from verify_task0062_preservation import ROOT, EXPECTED, digest

if __name__ == '__main__':
    actual = {name: digest(ROOT / name) for name in EXPECTED}
    assert actual == EXPECTED
    c = sqlite3.connect((ROOT / 'local-data/development/analytics.sqlite').as_uri() + '?mode=ro', uri=True)
    try:
        counts = {table: c.execute('SELECT count(*) FROM ' + table).fetchone()[0] for table in ('analytics_results','analytics_runs','analytics_approval_ledger','analytics_component_approvals')}
        assert list(counts.values()) == [542, 545, 15, 1585]
        assert c.execute('PRAGMA user_version').fetchone()[0] == 2
        assert c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        assert c.execute('PRAGMA foreign_key_check').fetchall() == []
    finally: c.close()
    protected = json.loads((ROOT / 'documentation/task0051-remediation/final-checks/summary.json').read_text())['production_file_hashes']
    assert all(digest(ROOT / name) == value for name, value in protected.items())
    ide = Path(__file__).resolve().parents[1]
    backend = {str(file.relative_to(ide)): digest(file) for file in (ide / 'backend/app').rglob('*.py')}
    assert all(digest(ROOT / name) == value for name, value in backend.items())
    for name in ('backend/requirements.txt', 'frontend/package-lock.json'):
        assert digest(ROOT / name) == digest(ide / name)
    result = {'database_hashes':actual,'counts':counts,'schema':2,'integrity':'ok','foreign_key_check':[],'approved_analytics_hashes_match':len(protected),'backend_source_hashes':backend,'package_lock_sha256':digest(ROOT / 'frontend/package-lock.json')}
    (ROOT / 'documentation/task0064-redesign/preservation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS: four database hashes, schema/counts/integrity, 21 approved analytics hashes and source/lock agreement')
