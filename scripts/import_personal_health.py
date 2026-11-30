"""Controlled local import into a new purpose-bound personal database.

No VITALIS app/analytics imports, network calls, profile activation or scoring.
Personal values are never logged. Existing non-personal databases are refused.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import xml.etree.ElementTree as ET
import zipfile

from preview_apple_health import canonical, fingerprint, digest, node, safe_archive, scan_xml, inspect_flags, utc, source_family

APPLICATION_ID = 0x56504831  # VPH1, intentionally distinct from analytics schema.
SCHEMA_VERSION = 1
CONTRACT = 'vitalis-personal-raw-import-v1'
ARTIFACTS = ('manifest.json','summary.json','validation.json','raw-records.ndjson','preview-index.sqlite')

SCHEMA = '''
CREATE TABLE database_identity(singleton INTEGER PRIMARY KEY CHECK(singleton=1),purpose TEXT NOT NULL,expected_batch TEXT NOT NULL,created_at TEXT NOT NULL);
CREATE TABLE import_batches(batch_id TEXT PRIMARY KEY,contract TEXT NOT NULL,archive_sha256 TEXT NOT NULL,xml_sha256 TEXT NOT NULL,raw_sha256 TEXT NOT NULL,artifact_manifest TEXT NOT NULL,imported_at TEXT NOT NULL,record_count INTEGER NOT NULL);
CREATE TABLE personal_streams(stream_id TEXT PRIMARY KEY,kind TEXT NOT NULL,metric_type TEXT NOT NULL,source_name TEXT NOT NULL,source_version TEXT NOT NULL,device_original TEXT NOT NULL,unit_original TEXT NOT NULL,family_label TEXT NOT NULL,context_json TEXT NOT NULL);
CREATE TABLE duplicate_groups(group_id TEXT PRIMARY KEY,batch_id TEXT NOT NULL REFERENCES import_batches(batch_id),exact_hash TEXT NOT NULL,occurrence_count INTEGER NOT NULL CHECK(occurrence_count>1),UNIQUE(batch_id,exact_hash),UNIQUE(batch_id,exact_hash,group_id));
CREATE TABLE personal_records(
 record_id TEXT PRIMARY KEY,batch_id TEXT NOT NULL REFERENCES import_batches(batch_id),ordinal INTEGER NOT NULL,
 stream_id TEXT NOT NULL REFERENCES personal_streams(stream_id),kind TEXT NOT NULL,metric_type TEXT NOT NULL,
 value_original TEXT,unit_original TEXT,start_original TEXT,end_original TEXT,creation_original TEXT,
 duration_original TEXT,duration_unit_original TEXT,summary_date_original TEXT,
 start_utc TEXT,end_utc TEXT,start_local_date TEXT,end_local_date TEXT,start_offset TEXT,end_offset TEXT,
 exact_hash TEXT NOT NULL,candidate_hash TEXT NOT NULL,occurrence_number INTEGER NOT NULL CHECK(occurrence_number>0),
 duplicate_group_id TEXT,identity_method TEXT NOT NULL,quality_flags_json TEXT NOT NULL,raw_payload_json TEXT NOT NULL,
 UNIQUE(batch_id,ordinal),UNIQUE(batch_id,exact_hash,occurrence_number),
 FOREIGN KEY(batch_id,exact_hash,duplicate_group_id) REFERENCES duplicate_groups(batch_id,exact_hash,group_id)
);
CREATE TABLE source_record_identifiers(record_id TEXT NOT NULL REFERENCES personal_records(record_id),position INTEGER NOT NULL,key_original TEXT NOT NULL,value_original TEXT NOT NULL,location_original TEXT NOT NULL,PRIMARY KEY(record_id,position));
CREATE INDEX personal_records_stream_date ON personal_records(stream_id,start_local_date);
CREATE INDEX personal_records_metric_date ON personal_records(metric_type,start_local_date);
CREATE INDEX personal_records_batch ON personal_records(batch_id);
CREATE INDEX personal_records_exact ON personal_records(exact_hash);
CREATE INDEX personal_records_candidate ON personal_records(candidate_hash);
CREATE INDEX personal_records_duplicate ON personal_records(duplicate_group_id);
CREATE INDEX personal_streams_source ON personal_streams(source_name,source_version);
CREATE INDEX source_record_identity_lookup ON source_record_identifiers(key_original,value_original);
'''

def require(condition, code):
    if not condition: raise ValueError(code)

def private_destination(path):
    require(not any(part.casefold().startswith('onedrive') for part in path.resolve().parts),'output_inside_cloud_sync_folder')

def read_only(path):
    c=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA query_only=ON')
    return c

def artifact_hashes(staging): return {name:digest(staging/name) for name in ARTIFACTS}

def verify_staging(staging):
    """Reconcile every original XML payload against raw JSON and the readonly index."""
    staging=staging.resolve()
    for name in ARTIFACTS: require((staging/name).is_file(),'missing_staging_artifact')
    before=artifact_hashes(staging)
    manifest=json.loads((staging/'manifest.json').read_text(encoding='utf-8'))
    summary=json.loads((staging/'summary.json').read_text(encoding='utf-8'))
    validation=json.loads((staging/'validation.json').read_text(encoding='utf-8'))
    require(validation.get('status')=='PASS' and validation.get('original_attribute_rows_checked')==summary['staged_objects'],'preview_not_validated')
    archive_path=Path(manifest['archive_path'])
    require(digest(archive_path)==manifest['archive_sha256'],'archive_hash_mismatch')
    protected=manifest['protected_database_hashes']
    require(all(digest(Path(path))==expected for path,expected in protected.items()),'protected_database_changed')
    c=read_only(staging/'preview-index.sqlite')
    try:
        require(c.execute('PRAGMA integrity_check').fetchone()[0]=='ok','staging_integrity_failed')
        require(not c.execute('PRAGMA foreign_key_check').fetchall(),'staging_foreign_keys_failed')
        cursor=c.execute('SELECT * FROM observations ORDER BY ordinal')
        stream_rows={row['id']:dict(row) for row in c.execute('SELECT * FROM streams')}
        seen_streams=set();counts=Counter();ordinal=0;export_time=None
        with zipfile.ZipFile(archive_path) as archive:
            _,info=safe_archive(archive)
            require(info.filename==manifest['xml_member'] and scan_xml(archive,info)==manifest['xml_sha256'],'xml_hash_mismatch')
            with archive.open(info) as xml_source,(staging/'raw-records.ndjson').open('rb') as raw_source:
                depth=0;root=None
                for event,element in ET.iterparse(xml_source,events=('start','end')):
                    if event=='start':
                        depth+=1
                        if root is None: root=element;require(root.tag=='HealthData','unexpected_xml_root')
                        continue
                    if depth==2:
                        counts[element.tag]+=1
                        if element.tag=='ExportDate':
                            from preview_apple_health import timestamp
                            export_time=timestamp(element.attrib.get('value'))
                        elif element.tag!='Me':
                            ordinal+=1;offset=raw_source.tell();line=raw_source.readline();require(bool(line),'missing_raw_object')
                            raw=json.loads(line);row=next(cursor,None);require(row is not None,'missing_index_object')
                            original=node(element);attrs=original['attributes'];kind=element.tag
                            require(raw['raw']==original,'raw_payload_differs_from_original_xml')
                            metric=attrs.get('type') or attrs.get('workoutActivityType') or kind
                            context={child.attrib.get('key',''):child.attrib.get('value','') for child in element if child.tag=='MetadataEntry' and any(word in child.attrib.get('key','').casefold() for word in ('method','algorithm','timezone','sampling'))}
                            fields=[kind,metric,attrs.get('sourceName',''),attrs.get('sourceVersion',''),attrs.get('device',''),attrs.get('unit','') or attrs.get('durationUnit',''),context]
                            stream=fingerprint(fields);exact=fingerprint(original)
                            candidate=fingerprint([stream,attrs.get('startDate'),attrs.get('endDate'),attrs.get('value'),attrs.get('duration'),attrs.get('totalDistance'),attrs.get('totalEnergyBurned'),attrs.get('dateComponents')])
                            flags,start,end,value,duration=inspect_flags(kind,attrs,export_time)
                            summary_day=attrs.get('dateComponents') if kind=='ActivitySummary' and not flags else None
                            expected=[ordinal,kind,metric,stream,attrs.get('startDate'),attrs.get('endDate'),attrs.get('creationDate'),utc(start),utc(end),start.date().isoformat() if start else summary_day,end.date().isoformat() if end else summary_day,str(start.utcoffset()) if start and start.utcoffset() is not None else None,str(end.utcoffset()) if end and end.utcoffset() is not None else None,attrs.get('value'),value,duration,exact,candidate,offset]
                            require(list(row)==expected,'staging_index_attribute_mismatch')
                            require([raw['ordinal'],raw['stream_id'],raw['exact_hash'],raw['candidate_hash'],raw['quality_flags']]==[ordinal,stream,exact,candidate,flags],'raw_identity_or_quality_mismatch')
                            expected_stream=[stream,*fields[:6],source_family(attrs.get('sourceName',''),attrs.get('device','')),canonical(context)]
                            require(stream in stream_rows and list(stream_rows[stream].values())==expected_stream,'staging_stream_mismatch')
                            seen_streams.add(stream)
                        root.remove(element);element.clear()
                    depth-=1
                require(not raw_source.read(1),'extra_raw_object')
        require(next(cursor,None) is None and ordinal==summary['staged_objects'],'staging_object_count_mismatch')
        require(dict(counts)==summary['top_level_elements'] and len(seen_streams)==len(stream_rows),'staging_inventory_mismatch')
    finally:c.close()
    require(artifact_hashes(staging)==before,'staging_changed_during_validation')
    batch=fingerprint([CONTRACT,manifest['archive_sha256'],manifest['xml_sha256'],before['raw-records.ndjson']])
    return {'staging':staging,'manifest':manifest,'summary':summary,'artifact_hashes':before,'batch_id':batch,'verified_objects':ordinal}

def native_identifiers(raw):
    found=[]
    def visit(item,path):
        attrs=item.get('attributes',{})
        for key,value in attrs.items():
            if key.casefold() in ('uuid','id','identifier','syncidentifier','externaluuid'):
                found.append((key,value,path+'.attributes.'+key))
        if item.get('tag')=='MetadataEntry':
            key=attrs.get('key','')
            if any(word in key.casefold() for word in ('uuid','identifier')) and 'value' in attrs:
                found.append((key,attrs['value'],path+'.attributes.value'))
        for index,child in enumerate(item.get('children',[])):visit(child,f'{path}.children[{index}]')
    visit(raw,'raw')
    return found

def record_identity(batch,exact_hash,occurrence):
    return fingerprint(['personal-record-v1',batch,exact_hash,occurrence])

def create_database(path,batch):
    private_destination(path);path.parent.mkdir(parents=True,exist_ok=True)
    # Exclusive creation never truncates/replaces an unrelated existing file.
    descriptor=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(descriptor)
    c=sqlite3.connect(path,isolation_level=None)
    try:
        c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA synchronous=FULL');c.execute('PRAGMA journal_mode=DELETE')
        c.executescript('BEGIN IMMEDIATE;'+SCHEMA)
        c.execute('INSERT INTO database_identity VALUES(1,?,?,?)',(CONTRACT,batch,datetime.now(timezone.utc).isoformat()))
        c.execute(f'PRAGMA application_id={APPLICATION_ID}');c.execute(f'PRAGMA user_version={SCHEMA_VERSION}')
        c.commit()
    except BaseException:c.rollback();raise
    finally:c.close()

def assert_owned_header(path):
    with path.open('rb') as file: header=file.read(100)
    require(header[:16]==b'SQLite format 3\x00' and len(header)>=72 and int.from_bytes(header[68:72],'big')==APPLICATION_ID,'not_an_owned_personal_database')

def database_counts(c,batch):
    total=c.execute('SELECT COUNT(*) FROM personal_records WHERE batch_id=?',(batch,)).fetchone()[0]
    metrics=[tuple(row) for row in c.execute('SELECT kind,metric_type,COUNT(*) FROM personal_records WHERE batch_id=? GROUP BY kind,metric_type ORDER BY kind,metric_type',(batch,))]
    sources=[tuple(row) for row in c.execute('SELECT s.family_label,s.source_name,COUNT(*) FROM personal_records r JOIN personal_streams s ON s.stream_id=r.stream_id WHERE r.batch_id=? GROUP BY s.family_label,s.source_name ORDER BY s.family_label,s.source_name',(batch,))]
    coverage=tuple(c.execute('SELECT MIN(start_utc),MAX(end_utc),MIN(start_local_date),MAX(end_local_date),COUNT(DISTINCT start_local_date) FROM personal_records WHERE batch_id=?',(batch,)).fetchone())
    duplicates=tuple(c.execute('SELECT COUNT(*),COALESCE(SUM(occurrence_count),0),COALESCE(SUM(occurrence_count-1),0) FROM duplicate_groups WHERE batch_id=?',(batch,)).fetchone())
    return {'total':total,'metrics':metrics,'sources':sources,'coverage':coverage,'duplicates':duplicates}

def verify_import(c,verified):
    batch=verified['batch_id'];summary=verified['summary'];staging=verified['staging']
    c.row_factory=sqlite3.Row
    identity=c.execute('SELECT * FROM database_identity').fetchone()
    require(identity is not None and identity['purpose']==CONTRACT and identity['expected_batch']==batch,'database_batch_not_authorized')
    require(c.execute('PRAGMA application_id').fetchone()[0]==APPLICATION_ID and c.execute('PRAGMA user_version').fetchone()[0]==SCHEMA_VERSION,'personal_schema_mismatch')
    require(c.execute('PRAGMA foreign_keys').fetchone()[0]==1,'foreign_keys_disabled')
    receipt=c.execute('SELECT * FROM import_batches WHERE batch_id=?',(batch,)).fetchone()
    require(receipt is not None and receipt['contract']==CONTRACT and receipt['archive_sha256']==verified['manifest']['archive_sha256'] and receipt['xml_sha256']==verified['manifest']['xml_sha256'] and receipt['raw_sha256']==verified['artifact_hashes']['raw-records.ndjson'] and json.loads(receipt['artifact_manifest'])==verified['artifact_hashes'],'import_receipt_mismatch')
    actual=database_counts(c,batch)
    require(actual['total']==summary['staged_objects'] and receipt['record_count']==actual['total'],'import_count_mismatch')
    require(actual['metrics']==sorted((row['kind'],row['metric'],row['records']) for row in summary['metric_counts']),'import_metric_counts_mismatch')
    require(actual['sources']==sorted((row['family'],row['source'],row['records']) for row in summary['source_counts']),'import_source_counts_mismatch')
    require(actual['coverage']==tuple(summary['coverage'][key] for key in ('first_start_utc','last_end_utc','first_local_start','last_local_end','distinct_local_start_dates')),'import_coverage_mismatch')
    require(actual['duplicates']==tuple(summary['exact_duplicates'][key] for key in ('groups','affected_rows','extra_rows')),'duplicate_groups_mismatch')
    source=read_only(staging/'preview-index.sqlite')
    try:
        expected_streams=[tuple(row) for row in source.execute('SELECT * FROM streams ORDER BY id')]
        require([tuple(row) for row in c.execute('SELECT * FROM personal_streams ORDER BY stream_id')]==expected_streams,'import_streams_mismatch')
        index=source.execute('SELECT * FROM observations ORDER BY ordinal');records=c.execute('SELECT * FROM personal_records ORDER BY ordinal')
        occurrences=Counter();logical=hashlib.sha256();native_count=0
        duplicate_expected={row['exact_hash']:row['occurrence_count'] for row in c.execute('SELECT * FROM duplicate_groups')}
        with (staging/'raw-records.ndjson').open('rb') as file:
            for line in file:
                raw=json.loads(line);row=next(records,None);obs=next(index,None);require(row is not None and obs is not None,'missing_imported_row')
                attrs=raw['raw']['attributes'];exact=raw['exact_hash'];occurrences[exact]+=1
                record_id=record_identity(batch,exact,occurrences[exact])
                duplicate_id=fingerprint(['duplicate-group-v1',batch,exact]) if exact in duplicate_expected else None
                expected=[record_id,batch,raw['ordinal'],raw['stream_id'],obs['kind'],obs['metric'],attrs.get('value'),attrs.get('unit'),attrs.get('startDate'),attrs.get('endDate'),attrs.get('creationDate'),attrs.get('duration'),attrs.get('durationUnit'),attrs.get('dateComponents'),obs['start_utc'],obs['end_utc'],obs['start_day'],obs['end_day'],obs['start_offset'],obs['end_offset'],exact,raw['candidate_hash'],occurrences[exact],duplicate_id,'batch_content_hash_occurrence_v1',canonical(raw['quality_flags']),canonical(raw['raw'])]
                require(list(row)==expected,'imported_row_content_mismatch')
                natives=native_identifiers(raw['raw'])
                saved=[tuple(item) for item in c.execute('SELECT key_original,value_original,location_original FROM source_record_identifiers WHERE record_id=? ORDER BY position',(record_id,))]
                require(saved==natives,'native_identity_mismatch');native_count+=len(natives)
                logical.update(canonical(expected).encode());logical.update(b'\n')
        require(next(records,None) is None and next(index,None) is None,'extra_imported_row')
        require(c.execute('SELECT COUNT(*) FROM import_batches').fetchone()[0]==1,'unexpected_extra_batch')
        require(c.execute('SELECT COUNT(*) FROM source_record_identifiers').fetchone()[0]==native_count,'extra_native_identity')
        require(all(occurrences[key]==count for key,count in duplicate_expected.items()),'duplicate_occurrence_mismatch')
    finally:source.close()
    require(c.execute('PRAGMA integrity_check').fetchone()[0]=='ok' and not c.execute('PRAGMA foreign_key_check').fetchall(),'personal_integrity_failed')
    return {**actual,'native_identifier_rows':native_count,'logical_record_sha256':logical.hexdigest(),'integrity':'ok','foreign_key_violations':0,'foreign_keys':1}

def import_verified(verified,destination,interrupt_after=None):
    """Fault hook is for an isolated child-process test; never silently retried."""
    destination=destination.resolve();private_destination(destination)
    require(destination not in [Path(path).resolve() for path in verified['manifest']['protected_database_hashes']],'protected_target_refused')
    require(destination!= (verified['staging']/'preview-index.sqlite').resolve(),'staging_target_refused')
    batch=verified['batch_id']
    if not destination.exists():create_database(destination,batch)
    assert_owned_header(destination)
    # Opening our recognized file read/write permits SQLite hot-journal rollback.
    # No other schema/database is opened for writing; a completed retry is read-only.
    journal=Path(str(destination)+'-journal')
    if not journal.exists():
        readonly=read_only(destination)
        try:
            identity=readonly.execute('SELECT * FROM database_identity').fetchone()
            require(identity is not None and identity['purpose']==CONTRACT and identity['expected_batch']==batch,'database_batch_not_authorized')
            if readonly.execute('SELECT 1 FROM import_batches WHERE batch_id=?',(batch,)).fetchone():
                result=verify_import(readonly,verified)
                return {'action':'verified_noop',**result}
        finally:readonly.close()
    c=sqlite3.connect(destination,isolation_level=None)
    c.row_factory=sqlite3.Row
    try:
        c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA synchronous=FULL');c.execute('PRAGMA busy_timeout=5000')
        c.execute('BEGIN IMMEDIATE')
        identity=c.execute('SELECT * FROM database_identity').fetchone()
        require(identity is not None and identity['purpose']==CONTRACT and identity['expected_batch']==batch,'database_batch_not_authorized')
        require(c.execute('SELECT COUNT(*) FROM import_batches').fetchone()[0]==0,'concurrent_or_inconsistent_batch')
        require(c.execute('SELECT COUNT(*) FROM personal_records').fetchone()[0]==0,'partial_rows_without_batch')
        c.execute('INSERT INTO import_batches VALUES(?,?,?,?,?,?,?,?)',(batch,CONTRACT,verified['manifest']['archive_sha256'],verified['manifest']['xml_sha256'],verified['artifact_hashes']['raw-records.ndjson'],canonical(verified['artifact_hashes']),datetime.now(timezone.utc).isoformat(),verified['summary']['staged_objects']))
        source=read_only(verified['staging']/'preview-index.sqlite')
        try:
            c.executemany('INSERT INTO personal_streams VALUES(?,?,?,?,?,?,?,?,?)',[tuple(row) for row in source.execute('SELECT * FROM streams')])
            groups={row[0]:row[1] for row in source.execute('SELECT exact_hash,COUNT(*) FROM observations GROUP BY exact_hash HAVING COUNT(*)>1')}
            c.executemany('INSERT INTO duplicate_groups VALUES(?,?,?,?)',[(fingerprint(['duplicate-group-v1',batch,key]),batch,key,count) for key,count in groups.items()])
            observations=source.execute('SELECT * FROM observations ORDER BY ordinal');occurrences=Counter()
            with (verified['staging']/'raw-records.ndjson').open('rb') as file:
                for line in file:
                    raw=json.loads(line);obs=next(observations);attrs=raw['raw']['attributes'];exact=raw['exact_hash'];occurrences[exact]+=1
                    record_id=record_identity(batch,exact,occurrences[exact]);duplicate_id=fingerprint(['duplicate-group-v1',batch,exact]) if exact in groups else None
                    values=(record_id,batch,raw['ordinal'],raw['stream_id'],obs['kind'],obs['metric'],attrs.get('value'),attrs.get('unit'),attrs.get('startDate'),attrs.get('endDate'),attrs.get('creationDate'),attrs.get('duration'),attrs.get('durationUnit'),attrs.get('dateComponents'),obs['start_utc'],obs['end_utc'],obs['start_day'],obs['end_day'],obs['start_offset'],obs['end_offset'],exact,raw['candidate_hash'],occurrences[exact],duplicate_id,'batch_content_hash_occurrence_v1',canonical(raw['quality_flags']),canonical(raw['raw']))
                    c.execute('INSERT INTO personal_records VALUES('+','.join('?' for _ in values)+')',values)
                    c.executemany('INSERT INTO source_record_identifiers VALUES(?,?,?,?,?)',[(record_id,position,*identifier) for position,identifier in enumerate(native_identifiers(raw['raw']))])
                    if interrupt_after is not None and raw['ordinal']==interrupt_after:os._exit(73)
        finally:source.close()
        require(artifact_hashes(verified['staging'])==verified['artifact_hashes'],'staging_changed_during_import')
        result=verify_import(c,verified)
        c.commit()
        return {'action':'imported',**result}
    except BaseException:c.rollback();raise
    finally:c.close()

def run(staging,destination):
    verified=verify_staging(staging);result=import_verified(verified,destination)
    require(all(digest(Path(path))==expected for path,expected in verified['manifest']['protected_database_hashes'].items()),'protected_database_changed_after_import')
    return verified,result

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--staging',type=Path,required=True);parser.add_argument('--database',type=Path,required=True);args=parser.parse_args()
    _,result=run(args.staging,args.database)
    print('PASS: '+result['action']+'; all original occurrences preserved. No personal values printed.')

if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Controlled import failed safely ('+type(error).__name__+'); no personal values printed.',file=sys.stderr)
        raise SystemExit(1)
