"""Local execution and derived-artifact persistence. Never writes the input DB."""
import argparse
from collections import Counter,defaultdict
from datetime import date,datetime,timezone
import json
from pathlib import Path
import sqlite3
import sys
from .engine import canonical,digest,identity,readonly,source_evidence,evaluate,find_groups,source_decisions
from .policies import VERSION,USE,POLICIES,SLEEP,REFERENCES
from .reporting import write_report

def run(database,output,report,end_date=None,windows=(7,28,90),selections=None,receipt=None):
    database=database.resolve();output=output.resolve();report=report.resolve()
    if output.exists() or report.exists():raise ValueError('Refusing to overwrite quality artifacts')
    for path in (output,report):
        if any(part.casefold().startswith('onedrive') for part in path.parts):raise ValueError('Personal outputs must be outside OneDrive')
    if output==database.parent or database.is_relative_to(output):raise ValueError('Derived output must not contain source database')
    if not windows or len(set(windows))!=len(windows) or any(day<1 or day>366 for day in windows):raise ValueError('Invalid analytical windows')
    before=digest(database)
    protected={}
    if receipt:
        accepted=json.loads(receipt.read_text(encoding='utf-8'))
        if accepted['personal_database_sha256']!=before:raise ValueError('Accepted personal snapshot hash differs')
        protected=accepted.get('protected_database_hashes',{})
    if any(digest(Path(path))!=expected for path,expected in protected.items()):raise ValueError('Protected database hash differs')
    policy={'version':VERSION,'use':USE,'metric_policies':POLICIES,'sleep_values':SLEEP,'references':REFERENCES,'support_formula':'calendar_coverage * usable_distinct_payload_fraction','source_ranking':['usable_local_dates','A_local_dates','usable_payload_fraction','stable_stream_id'],'review_bands_are_not_clinical_cutoffs':True}
    output.mkdir(parents=True)
    with readonly(database) as source:
        if source.execute('PRAGMA application_id').fetchone()[0]!=0x56504831 or source.execute('PRAGMA user_version').fetchone()[0]!=1:raise ValueError('Unsupported personal schema')
        if source.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or source.execute('PRAGMA foreign_key_check').fetchall():raise ValueError('Personal source integrity failed')
        streams={row['stream_id']:dict(row) for row in source.execute('SELECT * FROM personal_streams')}
        evidence={key:source_evidence(stream) for key,stream in streams.items()}
        records=[];aggregates=[];metric_unit_inventory=defaultdict(Counter)
        for row in source.execute('SELECT * FROM personal_records ORDER BY ordinal'):
            raw=dict(row);stream=streams[raw['stream_id']]
            record=evaluate(raw,stream,evidence[raw['stream_id']]);records.append(record)
            metric_unit_inventory[raw['metric_type']][raw['unit_original'] or '<not recorded>']+=1
            if raw['kind']=='ActivitySummary':aggregates.append({'record_id':raw['record_id'],'day':raw['summary_date_original']})
        native=[dict(row) for row in source.execute('SELECT n.*,r.stream_id,s.source_name FROM source_record_identifiers n JOIN personal_records r ON r.record_id=n.record_id JOIN personal_streams s ON s.stream_id=r.stream_id')]
        for stream_id,claims in evidence.items():
            identifiers=[row for row in native if row['stream_id']==stream_id]
            claims['native_identifier_rows']=len(identifiers)
            claims['records_with_native_identifiers']=len({row['record_id'] for row in identifiers})
            claims['native_identifier_keys']=dict(Counter(row['key_original'] for row in identifiers))
        groups=find_groups(records,aggregates,native)
        original_exact=source.execute('SELECT COUNT(*),COALESCE(SUM(occurrence_count),0),COALESCE(SUM(occurrence_count-1),0) FROM duplicate_groups').fetchone()
        detected=[group for group in groups if group['kind']=='exact_duplicate']
        if [len(detected),sum(len(g['record_ids']) for g in detected),sum(len(g['record_ids'])-1 for g in detected)]!=list(original_exact):raise ValueError('Exact duplicate detection does not reconcile')
        if not end_date:end_date=max(r['day'] for r in records if r['day'])
        date.fromisoformat(end_date)
        decisions=source_decisions(records,streams,end_date,windows,selections)
    if digest(database)!=before:raise ValueError('Source changed during analysis')
    metrics={}
    for metric in POLICIES:
        members=[r for r in records if r['metric']==metric];days={r['day'] for r in members if r['day']}
        metrics[metric]={'rows':len(members),'categories':dict(Counter(r['category'] for r in members)),'dates':len(days),'first':min(days) if days else None,'last':max(days) if days else None,'units':sorted({r['unit'] or '<no quantity unit>' for r in members})}
    reasons=Counter((issue['code'],issue['level']) for r in records if r['category'] is not None for issue in r['issues'])
    group_summary=defaultdict(lambda:{'groups':0,'memberships':0})
    for group in groups:group_summary[group['kind']]['groups']+=1;group_summary[group['kind']]['memberships']+=len(group['record_ids'])
    inventory=[];by_source=defaultdict(list)
    for stream in streams.values():by_source[stream['source_name']].append(stream)
    for name,items in sorted(by_source.items()):inventory.append({'source':name,'streams':len(items),'versions':len({s['source_version'] for s in items}),'descriptors':len({s['device_original'] for s in items if s['device_original']}),'types':len({s['metric_type'] for s in items}),'units':len({s['unit_original'] for s in items})})
    sources=[{'stream':streams[key],'evidence':value} for key,value in sorted(evidence.items())]
    summary={'version':VERSION,'use':USE,'database':str(database),'input_sha256':before,'policy_sha256':identity(policy),'record_count':len(records),'targeted_count':sum(r['category'] is not None for r in records),'outside_scope_count':sum(r['category'] is None for r in records),'metrics':metrics,'sources':sources,'source_inventory':inventory,'source_claim_contradictions':sum(bool(e['contradictions']) for e in evidence.values()),'streams_without_device':sum(not e['descriptor_present'] for e in evidence.values()),'original_metric_unit_inventory':{key:dict(value) for key,value in metric_unit_inventory.items()},'groups':dict(group_summary),'exact_duplicates':dict(zip(('groups','affected_rows','extra_rows'),original_exact)),'issues':[{'code':key[0],'level':key[1],'count':value} for key,value in sorted(reasons.items())],'window_end':end_date,'windows':list(windows),'decisions':decisions,'personal_profile_activated':False,'recovery_or_vital_calculated':False,'selections_supplied':bool(selections)}
    summary['native_identifiers']={'rows':len(native),'records':len({row['record_id'] for row in native}),'keys':dict(Counter(row['key_original'] for row in native)),'not_device_authentication':True,'absence_not_technical_error':True}
    derived=output/'data_quality.sqlite';c=sqlite3.connect(derived)
    try:
        c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA synchronous=FULL')
        c.executescript('''BEGIN IMMEDIATE;
CREATE TABLE analysis(id TEXT PRIMARY KEY,version TEXT NOT NULL,input_sha256 TEXT NOT NULL,policy_sha256 TEXT NOT NULL,analytical_use TEXT NOT NULL);
CREATE TABLE sources(stream_id TEXT PRIMARY KEY,original_metadata_json TEXT NOT NULL,evidence_json TEXT NOT NULL);
CREATE TABLE record_quality(record_id TEXT PRIMARY KEY,stream_id TEXT NOT NULL REFERENCES sources(stream_id),metric TEXT,category TEXT CHECK(category IS NULL OR category IN ('A','B','C')),local_anchor_date TEXT,reasons_json TEXT NOT NULL);
CREATE TABLE finding_groups(group_id TEXT PRIMARY KEY,kind TEXT NOT NULL,detail_json TEXT NOT NULL);
CREATE TABLE finding_members(group_id TEXT NOT NULL REFERENCES finding_groups(group_id),record_id TEXT NOT NULL REFERENCES record_quality(record_id),PRIMARY KEY(group_id,record_id));
CREATE TABLE windows(metric TEXT NOT NULL,start_date TEXT NOT NULL,end_date TEXT NOT NULL,days INTEGER NOT NULL,decision_json TEXT NOT NULL,PRIMARY KEY(metric,start_date,end_date));
CREATE INDEX quality_stream_date ON record_quality(stream_id,local_anchor_date);
CREATE INDEX quality_metric_category ON record_quality(metric,category);
CREATE INDEX finding_record ON finding_members(record_id);
''')
        c.execute('INSERT INTO analysis VALUES(?,?,?,?,?)',(identity([before,summary['policy_sha256'],end_date,list(windows),selections or {}]),VERSION,before,summary['policy_sha256'],USE))
        c.executemany('INSERT INTO sources VALUES(?,?,?)',[(key,canonical(streams[key]),canonical(evidence[key])) for key in streams])
        c.executemany('INSERT INTO record_quality VALUES(?,?,?,?,?,?)',[(r['record_id'],r['stream_id'],r['metric'],r['category'],r['day'],canonical(r['issues'])) for r in records])
        for group in groups:
            c.execute('INSERT INTO finding_groups VALUES(?,?,?)',(group['id'],group['kind'],canonical(group['detail'])))
            c.executemany('INSERT INTO finding_members VALUES(?,?)',[(group['id'],record_id) for record_id in group['record_ids']])
        c.executemany('INSERT INTO windows VALUES(?,?,?,?,?)',[(d['metric'],d['start'],d['end'],d['window_days'],canonical(d)) for d in decisions])
        c.execute('PRAGMA application_id=1448104241');c.execute('PRAGMA user_version=1');c.commit()
        if c.execute('PRAGMA integrity_check').fetchone()[0]!='ok' or c.execute('PRAGMA foreign_key_check').fetchall():raise ValueError('Derived integrity failed')
    except BaseException:c.rollback();raise
    finally:c.close()
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    (output/'policies.json').write_text(json.dumps(policy,ensure_ascii=False,indent=2),encoding='utf-8')
    if digest(database)!=before or any(digest(Path(path))!=expected for path,expected in protected.items()):raise ValueError('Preservation check failed')
    write_report(summary,output,report)
    manifest={'version':VERSION,'input_sha256':before,'input_unchanged':True,'protected_database_hashes':protected,'existing_databases_unchanged':True,'derived_artifact_hashes':{name:digest(output/name) for name in ('data_quality.sqlite','summary.json','policies.json')},'report_sha256':digest(report),'record_annotations':len(records),'original_records_modified':0,'profile_activated':False,'scores_calculated':False,'network_operations':0,'completed_at':datetime.now(timezone.utc).isoformat()}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return summary

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--database',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);parser.add_argument('--report',type=Path,required=True);parser.add_argument('--end');parser.add_argument('--windows',default='7,28,90');parser.add_argument('--selections',type=Path);parser.add_argument('--accepted-receipt',type=Path)
    args=parser.parse_args();selections=json.loads(args.selections.read_text(encoding='utf-8')) if args.selections else None
    run(args.database,args.output,args.report,args.end,tuple(map(int,args.windows.split(','))),selections,args.accepted_receipt)
    print('PASS: independent local quality analysis complete; personal values remain in private artifacts.')

if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Quality analysis stopped safely ('+type(error).__name__+'); no personal values printed.',file=sys.stderr);raise SystemExit(1)
