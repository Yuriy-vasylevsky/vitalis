"""Local-only Apple Health preview. No application/analytics imports or networking.

Raw values, names and timestamps go exclusively to ignored local artifacts.
No source record is removed, converted, repaired or promoted.
"""
import argparse
from collections import Counter
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
import sqlite3
import statistics
import sys
from time import perf_counter
import xml.etree.ElementTree as ET
import zipfile
from apple_preview_report import report


POSITIVE = {'HKQuantityTypeIdentifierHeartRateVariabilitySDNN', 'HKQuantityTypeIdentifierHeartRate', 'HKQuantityTypeIdentifierRestingHeartRate', 'HKQuantityTypeIdentifierRespiratoryRate'}
NONNEGATIVE = {'HKQuantityTypeIdentifierStepCount', 'HKQuantityTypeIdentifierActiveEnergyBurned'}
FAMILIES = ('Apple Watch', 'iPhone', 'Zepp Life', 'Pillow', 'Other')

def canonical(value): return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
def fingerprint(value): return hashlib.sha256(canonical(value).encode()).hexdigest()
def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''): result.update(block)
    return result.hexdigest()

def timestamp(value):
    if not value: return None
    try: return datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (ValueError, TypeError): return None

def utc(value):
    return value.astimezone(timezone.utc).isoformat(timespec='microseconds') if value is not None and value.utcoffset() is not None else None

def node(element):
    data = {'tag': element.tag, 'attributes': dict(element.attrib)}
    if element.text and element.text.strip(): data['text'] = element.text
    if len(element): data['children'] = [node(child) for child in element]
    return data

def source_family(source, device):
    text = source.casefold(); hardware = device.casefold()
    if 'zepp' in text or 'mi fit' in text: return 'Zepp Life'
    if 'pillow' in text: return 'Pillow'
    if 'watch' in hardware or 'apple watch' in text: return 'Apple Watch'
    if 'iphone' in hardware or 'iphone' in text: return 'iPhone'
    return 'Other'

def safe_archive(archive):
    infos = archive.infolist()
    if len(infos) > 100000 or sum(info.file_size for info in infos) > 8 * 1024**3:
        raise ValueError('Archive exceeds explicit local preview resource limits')
    names = [info.filename for info in infos]
    if len(set(names)) != len(names): raise ValueError('Ambiguous duplicate archive paths')
    for info in infos:
        path = PurePosixPath(info.filename.replace('\\', '/'))
        if path.is_absolute() or '..' in path.parts or re.match(r'^[A-Za-z]:', info.filename): raise ValueError('Unsafe archive path')
        if (info.external_attr >> 16) & 0o170000 == 0o120000: raise ValueError('Symlink member refused')
        if info.flag_bits & 1: raise ValueError('Encrypted member refused')
    matches = [info for info in infos if PurePosixPath(info.filename).name.lower() == 'export.xml']
    if len(matches) != 1: raise ValueError('Exactly one export.xml required')
    if archive.testzip() is not None: raise ValueError('Archive CRC failed')
    return infos, matches[0]

def scan_xml(archive, info):
    checksum = hashlib.sha256(); tail = b''; prolog = b''
    with archive.open(info) as source:
        for chunk in iter(lambda: source.read(65536), b''):
            checksum.update(chunk)
            block = tail + chunk
            if re.search(br'<!ENTITY\b', block, re.I): raise ValueError('Entity declarations refused')
            tail = block[-32:]
            if len(prolog) < 65536: prolog += chunk[:65536 - len(prolog)]
    if re.search(br'<!DOCTYPE\s+[^\[>]+\b(?:SYSTEM|PUBLIC)\b', prolog, re.I): raise ValueError('External DTD refused')
    # No extraction or external-entity resolver is used. Apple internal element DTDs are allowed.
    return checksum.hexdigest()

def inspect_flags(kind, attributes, export_time):
    flags = []
    if kind == 'ActivitySummary':
        try: date.fromisoformat(attributes.get('dateComponents', ''))
        except ValueError: flags.append('malformed_or_missing_summary_date')
        return flags, None, None, None, None
    start, end = timestamp(attributes.get('startDate')), timestamp(attributes.get('endDate'))
    if not attributes.get('sourceName'): flags.append('missing_source_name')
    if not attributes.get('device'): flags.append('device_not_recorded')
    if not attributes.get('sourceVersion'): flags.append('source_version_not_recorded')
    for key, value in (('startDate', start), ('endDate', end)):
        if not attributes.get(key): flags.append('missing_' + key)
        elif value is None: flags.append('malformed_' + key)
        elif value.utcoffset() is None: flags.append('timezone_missing_' + key)
    if attributes.get('creationDate') and timestamp(attributes['creationDate']) is None: flags.append('malformed_creationDate')
    duration = None
    if utc(start) and utc(end):
        duration = (end - start).total_seconds()
        if duration < 0: flags.append('end_before_start'); duration = None
        if start.utcoffset() != end.utcoffset(): flags.append('offset_transition_within_interval')
        if export_time and utc(export_time) and end > export_time: flags.append('after_export_timestamp')
    value = None
    if kind == 'Record':
        metric = attributes.get('type', '')
        if not metric: flags.append('missing_record_type')
        if not attributes.get('value'): flags.append('missing_value')
        if metric.startswith('HKQuantityType'):
            if not attributes.get('unit'): flags.append('quantity_unit_missing')
            try:
                numeric = Decimal(attributes.get('value', ''))
                if not numeric.is_finite(): raise InvalidOperation
                value = float(numeric)
                if not math.isfinite(value): raise InvalidOperation
                if metric in POSITIVE and numeric <= 0: flags.append('nonpositive_positive_quantity')
                if metric in NONNEGATIVE and numeric < 0: flags.append('negative_nonnegative_quantity')
            except (InvalidOperation, ValueError, OverflowError): flags.append('invalid_quantity_number'); value = None
    if kind == 'Workout':
        try:
            number = Decimal(attributes.get('duration', ''))
            if not number.is_finite() or number < 0: raise InvalidOperation
            value = float(number)
            if not math.isfinite(value): raise InvalidOperation
        except InvalidOperation: flags.append('invalid_or_missing_workout_duration')
        if not attributes.get('durationUnit'): flags.append('workout_duration_unit_missing')
    return flags, start, end, value, duration

def initialize(connection):
    connection.executescript('''
      CREATE TABLE streams(id TEXT PRIMARY KEY, kind TEXT, metric TEXT, source TEXT, version TEXT, device TEXT, unit TEXT, family TEXT, context TEXT);
      CREATE TABLE observations(ordinal INTEGER PRIMARY KEY, kind TEXT, metric TEXT, stream TEXT REFERENCES streams(id), start_raw TEXT, end_raw TEXT, creation_raw TEXT, start_utc TEXT, end_utc TEXT, start_day TEXT, end_day TEXT, start_offset TEXT, end_offset TEXT, value_raw TEXT, numeric_value REAL, duration_seconds REAL, exact_hash TEXT, candidate_hash TEXT, raw_offset INTEGER);
      CREATE TABLE issues(ordinal INTEGER REFERENCES observations(ordinal), code TEXT);
    ''')

def parse(archive, xml_info, output):
    connection = sqlite3.connect(output / 'preview-index.sqlite')
    connection.execute('PRAGMA foreign_keys=ON'); initialize(connection)
    top_counts = Counter(); child_counts = Counter(); export_time = None; ordinal = 0
    root = None; depth = 0
    with (output / 'raw-records.ndjson').open('wb') as raw_file, archive.open(xml_info) as xml_file:
        for event, element in ET.iterparse(xml_file, events=('start', 'end')):
            if event == 'start':
                depth += 1
                if root is None:
                    root = element
                    if element.tag != 'HealthData': raise ValueError('Unexpected XML root')
                continue
            if depth == 2:
                tag = element.tag; top_counts[tag] += 1
                if tag == 'ExportDate': export_time = timestamp(element.attrib.get('value'))
                elif tag not in ('Me',):
                    ordinal += 1; attributes = dict(element.attrib)
                    metric = attributes.get('type') or attributes.get('workoutActivityType') or tag
                    context = {child.attrib.get('key', ''): child.attrib.get('value', '') for child in element if child.tag == 'MetadataEntry' and any(word in child.attrib.get('key', '').casefold() for word in ('method', 'algorithm', 'timezone', 'sampling'))}
                    stream_fields = [tag, metric, attributes.get('sourceName', ''), attributes.get('sourceVersion', ''), attributes.get('device', ''), attributes.get('unit', '') or attributes.get('durationUnit', ''), context]
                    stream = fingerprint(stream_fields)
                    connection.execute('INSERT OR IGNORE INTO streams VALUES(?,?,?,?,?,?,?,?,?)', (stream, *stream_fields[:6], source_family(attributes.get('sourceName', ''), attributes.get('device', '')), canonical(context)))
                    flags, start, end, value, duration = inspect_flags(tag, attributes, export_time)
                    raw = node(element); exact = fingerprint(raw)
                    candidate = fingerprint([stream, attributes.get('startDate'), attributes.get('endDate'), attributes.get('value'), attributes.get('duration'), attributes.get('totalDistance'), attributes.get('totalEnergyBurned'), attributes.get('dateComponents')])
                    offset = raw_file.tell()
                    raw_file.write((canonical({'ordinal': ordinal, 'stream_id': stream, 'exact_hash': exact, 'candidate_hash': candidate, 'quality_flags': flags, 'raw': raw}) + '\n').encode())
                    summary_day = attributes.get('dateComponents') if tag == 'ActivitySummary' and not flags else None
                    connection.execute('INSERT INTO observations VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (ordinal, tag, metric, stream, attributes.get('startDate'), attributes.get('endDate'), attributes.get('creationDate'), utc(start), utc(end), start.date().isoformat() if start else summary_day, end.date().isoformat() if end else summary_day, str(start.utcoffset()) if start and start.utcoffset() is not None else None, str(end.utcoffset()) if end and end.utcoffset() is not None else None, attributes.get('value'), value, duration, exact, candidate, offset))
                    connection.executemany('INSERT INTO issues VALUES(?,?)', [(ordinal, code) for code in flags])
                    child_counts.update(child.tag for child in element.iter() if child is not element)
                    if ordinal % 10000 == 0: connection.commit()
                root.remove(element); element.clear()
            depth -= 1
    connection.executescript('CREATE INDEX obs_stream ON observations(stream); CREATE INDEX obs_exact ON observations(exact_hash); CREATE INDEX obs_candidate ON observations(candidate_hash); CREATE INDEX issue_code ON issues(code);')
    connection.commit()
    return connection, {'top_level_elements': dict(top_counts), 'nested_elements': dict(child_counts), 'staged_objects': ordinal, 'export_timestamp': export_time.isoformat() if export_time else None, 'me_elements_omitted_from_staging': top_counts['Me']}

def rows(connection, query, parameters=()):
    cursor = connection.execute(query, parameters)
    return [dict(zip([column[0] for column in cursor.description], row)) for row in cursor]

def duplicates(connection, key):
    return rows(connection, f'SELECT COUNT(*) AS groups,COALESCE(SUM(n),0) AS affected_rows,COALESCE(SUM(n-1),0) AS extra_rows FROM (SELECT COUNT(*) n FROM observations GROUP BY {key} HAVING COUNT(*)>1)')[0]

def interval_summary(connection, stream, category=None):
    query = 'SELECT start_utc,end_utc FROM observations WHERE stream=? AND start_utc IS NOT NULL AND end_utc>=start_utc'
    parameters = [stream]
    if category is not None: query += ' AND value_raw=?'; parameters.append(category)
    query += ' GROUP BY exact_hash ORDER BY start_utc,end_utc'
    blocks = 0; overlaps = 0; seconds = 0.; boundary = None
    for start_raw, end_raw in connection.execute(query, parameters):
        start, end = timestamp(start_raw), timestamp(end_raw)
        if boundary is None or start > boundary:
            blocks += 1; seconds += (end - start).total_seconds(); boundary = end
        else:
            if start < boundary: overlaps += 1
            if end > boundary: seconds += (end - boundary).total_seconds(); boundary = end
    return {'connected_interval_blocks': blocks, 'overlapping_intervals_after_exact_dedup': overlaps, 'union_seconds': seconds}

def summarize(connection, parse_info):
    result = dict(parse_info)
    result['metric_counts'] = rows(connection, 'SELECT kind,metric,COUNT(*) records,COUNT(DISTINCT stream) streams,COUNT(DISTINCT start_day) start_dates,MIN(start_day) first_local_start,MAX(end_day) last_local_end FROM observations GROUP BY kind,metric ORDER BY records DESC')
    result['source_counts'] = rows(connection, 'SELECT s.family,s.source,COUNT(*) records,COUNT(DISTINCT s.device) device_descriptors,COUNT(DISTINCT s.id) streams FROM observations o JOIN streams s ON s.id=o.stream GROUP BY s.family,s.source ORDER BY records DESC')
    result['families'] = {family: connection.execute('SELECT COUNT(*) FROM observations o JOIN streams s ON s.id=o.stream WHERE s.family=?',(family,)).fetchone()[0] for family in FAMILIES}
    result['stream_statistics'] = []
    for stream in rows(connection, 'SELECT * FROM streams ORDER BY family,metric,source'):
        identity = stream['id']
        stats = rows(connection, 'SELECT COUNT(*) records,COUNT(DISTINCT exact_hash) distinct_exact_payloads,COUNT(DISTINCT candidate_hash) distinct_observation_keys,COUNT(DISTINCT start_day) local_start_dates,COUNT(DISTINCT end_day) local_end_dates,MIN(start_utc) first_start_utc,MAX(end_utc) last_end_utc FROM observations WHERE stream=?',(identity,))[0]
        values = sorted(value for (value,) in connection.execute('SELECT numeric_value FROM observations WHERE stream=? AND numeric_value IS NOT NULL',(identity,)))
        stats['numeric_raw_rows'] = {'n':len(values),'min':values[0],'median':statistics.median(values),'mean':statistics.fmean(values),'max':values[-1]} if values else None
        if 'SleepAnalysis' in stream['metric'] or stream['kind'] == 'Workout':
            stats['intervals'] = interval_summary(connection, identity)
        if 'SleepAnalysis' in stream['metric']:
            stats['sleep_categories'] = []
            for category in rows(connection,'SELECT value_raw,COUNT(*) records,COUNT(DISTINCT end_day) end_dates,SUM(duration_seconds) raw_interval_seconds FROM observations WHERE stream=? GROUP BY value_raw',(identity,)):
                category.update(interval_summary(connection,identity,category['value_raw'])); stats['sleep_categories'].append(category)
        stats['quality_issues'] = rows(connection,'SELECT i.code,COUNT(*) records FROM issues i JOIN observations o ON o.ordinal=i.ordinal WHERE o.stream=? GROUP BY i.code',(identity,))
        stats['timestamp_offsets'] = rows(connection,'SELECT start_offset,end_offset,COUNT(*) records FROM observations WHERE stream=? GROUP BY start_offset,end_offset',(identity,))
        result['stream_statistics'].append({'stream':stream,'statistics':stats})
    result['exact_duplicates'] = duplicates(connection,'exact_hash')
    result['observation_key_candidates'] = duplicates(connection,'candidate_hash')
    result['quality_issues'] = rows(connection,'SELECT code,COUNT(*) records FROM issues GROUP BY code ORDER BY records DESC')
    result['coverage'] = rows(connection,'SELECT MIN(start_utc) first_start_utc,MAX(end_utc) last_end_utc,MIN(start_day) first_local_start,MAX(end_day) last_local_end,COUNT(DISTINCT start_day) distinct_local_start_dates FROM observations')[0]
    result['date_coverage_by_stream'] = rows(connection,'SELECT stream,start_day,COUNT(*) records FROM observations GROUP BY stream,start_day ORDER BY stream,start_day')
    result['workout_types'] = rows(connection,"SELECT metric,COUNT(*) records,COUNT(DISTINCT start_day) dates FROM observations WHERE kind='Workout' GROUP BY metric")
    result['devices'] = rows(connection,'SELECT DISTINCT family,source,device FROM streams ORDER BY family,source,device')
    result['cross_source_same_type_interval_candidates'] = connection.execute('SELECT COUNT(*) FROM (SELECT metric,start_utc,end_utc FROM observations WHERE start_utc IS NOT NULL AND end_utc IS NOT NULL GROUP BY metric,start_utc,end_utc HAVING COUNT(DISTINCT stream)>1)').fetchone()[0]
    assert sum(item['records'] for item in result['metric_counts']) == result['staged_objects']
    assert sum(item['records'] for item in result['source_counts']) == result['staged_objects']
    assert sum(result['families'].values()) == result['staged_objects']
    assert connection.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    assert connection.execute('PRAGMA foreign_key_check').fetchall() == []
    return result

def main():
    parser=argparse.ArgumentParser(); parser.add_argument('--archive',type=Path,required=True); parser.add_argument('--output',type=Path,required=True); parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args(); started=perf_counter()
    if args.output.exists() or args.report.exists(): raise ValueError('Refusing to overwrite existing staging/report')
    if not args.archive.is_file(): raise ValueError('Archive missing')
    for destination in (args.output, args.report):
        if any(part.casefold().startswith('onedrive') for part in destination.resolve().parts):
            raise ValueError('Personal output must be outside recognized OneDrive folders')
    args.output.mkdir(parents=True)
    before=digest(args.archive)
    # Existing databases are checked byte-for-byte, never opened by this preview.
    protected=[Path('C:/Projects/VITALIS')/name for name in ('local-data/development/analytics.sqlite','local-data/task004-verified/analytics.sqlite','local-data/historical-backups/task0052/analytics-legacy.sqlite','documentation/task0051-remediation/evidence-run1/migrated-original.sqlite')]
    protected += [path for path in Path(__file__).resolve().parents[1].glob('local-data/**/*.sqlite') if 'imports' not in path.parts]
    snapshots={str(path):digest(path) for path in protected if path.is_file()}
    connection=None
    try:
        with zipfile.ZipFile(args.archive) as archive:
            infos,xml_info=safe_archive(archive); xml_hash=scan_xml(archive,xml_info)
            connection,parse_info=parse(archive,xml_info,args.output)
        summary=summarize(connection,parse_info); connection.close(); connection=None
        assert before==digest(args.archive)
        assert all(digest(Path(path))==value for path,value in snapshots.items())
        manifest={'archive_path':str(args.archive.resolve()),'archive_sha256':before,'archive_unchanged':True,'xml_member':xml_info.filename,'xml_sha256':xml_hash,'crc_all_members':'passed','entries':len(infos),'uncompressed_bytes':sum(info.file_size for info in infos),'member_inventory':[{'name':info.filename,'size':info.file_size,'compressed_size':info.compress_size,'crc32':f'{info.CRC:08x}'} for info in infos],'protected_database_hashes':snapshots,'existing_databases_unchanged':True,'elapsed_seconds':perf_counter()-started,'network_operations':0,'personal_profile_activated':False,'scores_calculated':False}
        (args.output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
        (args.output/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
        report(summary,manifest,args.output,args.report)
        print('PASS: local preview complete; source ZIP and protected databases unchanged. Personal values are only in ignored local artifacts.')
    finally:
        if connection is not None: connection.close()

if __name__=='__main__':
    try: main()
    except Exception as error:
        print('Preview failed safely ('+type(error).__name__+'). No personal values printed.',file=sys.stderr)
        sys.exit(1)
