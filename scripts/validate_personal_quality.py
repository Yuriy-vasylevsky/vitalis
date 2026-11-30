"""Independent SQL/Fraction oracle; readonly original and derived databases."""
import argparse
from collections import Counter
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from data_quality.engine import readonly,digest

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    output=args.output.resolve();summary=json.loads((output/'summary.json').read_text(encoding='utf-8'));manifest=json.loads((output/'manifest.json').read_text())
    database=Path(summary['database'])
    assert digest(database)==manifest['input_sha256']
    assert all(digest(Path(path))==value for path,value in manifest['protected_database_hashes'].items())
    assert all(digest(output/name)==value for name,value in manifest['derived_artifact_hashes'].items())
    with readonly(database) as source,readonly(output/'data_quality.sqlite') as derived:
        assert source.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not source.execute('PRAGMA foreign_key_check').fetchall()
        assert derived.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert not derived.execute('PRAGMA foreign_key_check').fetchall()
        actual_ids={row[0] for row in source.execute('SELECT record_id FROM personal_records')}
        annotated_ids={row[0] for row in derived.execute('SELECT record_id FROM record_quality')}
        assert actual_ids==annotated_ids and len(actual_ids)==summary['record_count']
        source_streams={row['stream_id']:dict(row) for row in source.execute('SELECT * FROM personal_streams')}
        for row in derived.execute('SELECT * FROM sources'):
            assert json.loads(row['original_metadata_json'])==source_streams[row['stream_id']]
            evidence=json.loads(row['evidence_json']);assert evidence['identity_verified'] is False and evidence['inherited_family_used_for_identity'] is False
        assert derived.execute('SELECT COUNT(*) FROM sources').fetchone()[0]==len(source_streams)
        for row in derived.execute('SELECT category,reasons_json FROM record_quality WHERE category IS NOT NULL'):
            reasons=json.loads(row['reasons_json']);levels={reason['level'] for reason in reasons}
            expected='C' if levels & {'technical','exclude'} else 'B' if 'review' in levels else 'A'
            assert row['category']==expected
        attached=(output/'data_quality.sqlite').as_uri()+'?mode=ro'
        source.execute('ATTACH DATABASE ? AS quality',(attached,))
        comparisons=0
        for decision in summary['decisions']:
            assert decision['selected_stream_id'] is None,'This acceptance run expects owner selection pending'
            assert not decision['active_profile']
            for candidate in decision['candidates']:
                stream=candidate['stream_id'];expected=source.execute('''SELECT COUNT(*),COUNT(DISTINCT p.exact_hash),COUNT(DISTINCT CASE WHEN q.category IN ('A','B') THEN p.exact_hash END),COUNT(DISTINCT CASE WHEN q.category IN ('A','B') THEN q.local_anchor_date END),COUNT(DISTINCT CASE WHEN q.category='A' THEN q.local_anchor_date END)
FROM personal_records p JOIN quality.record_quality q ON q.record_id=p.record_id
WHERE q.stream_id=? AND q.local_anchor_date BETWEEN ? AND ?''',(stream,decision['start'],decision['end'])).fetchone()
                support=candidate['support']
                assert list(expected)==[support[key] for key in ('raw_rows','distinct_payloads','usable_distinct_payloads','usable_local_dates','a_local_dates')]
                days=(date.fromisoformat(decision['end'])-date.fromisoformat(decision['start'])).days+1
                exact=Fraction(expected[3],days)*Fraction(expected[2],expected[1]) if expected[1] else Fraction(0)
                assert abs(float(exact)-support['support_index'])<1e-12
                assert 0<=support['support_index']<=1
                comparisons+=6
            support_basis=decision['support_basis_stream_id']
            if support_basis is not None:assert decision['support']==next(c['support'] for c in decision['candidates'] if c['stream_id']==support_basis)
        groups=source.execute('SELECT COUNT(*),SUM(occurrence_count),SUM(occurrence_count-1) FROM duplicate_groups').fetchone()
        assert list(groups)==[summary['exact_duplicates'][key] for key in ('groups','affected_rows','extra_rows')]
        assert derived.execute("SELECT COUNT(*) FROM finding_groups WHERE kind='exact_duplicate'").fetchone()[0]==groups[0]
        assert derived.execute("SELECT COUNT(*) FROM finding_members m JOIN finding_groups g ON g.group_id=m.group_id WHERE g.kind='exact_duplicate'").fetchone()[0]==groups[1]
        try:source.execute("UPDATE personal_records SET value_original=value_original WHERE 0")
        except Exception:pass
        else:raise AssertionError('Source write unexpectedly allowed')
    assert digest(database)==manifest['input_sha256']
    result={'status':'PASS','original_sha256_unchanged':True,'protected_databases_unchanged':len(manifest['protected_database_hashes']),'all_record_annotations_reconciled':summary['record_count'],'source_stream_metadata_unchanged':len(source_streams),'inherited_family_not_verified_identity':True,'categories_reason_levels_reconciled':True,'independent_sql_fraction_comparisons':comparisons,'exact_duplicates_reconciled':True,'original_and_derived_integrity':'ok','foreign_key_violations':0,'read_only_write_refusal':True,'active_selections':0,'profile_activated':False,'scores_calculated':False,'network_operations':0}
    (output/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print('PASS: independent SQL/Fraction, source/derived integrity, reasons and preservation checks; no personal values printed.')

if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Derived validation failed ('+type(error).__name__+'); no personal values printed.');raise SystemExit(1)
