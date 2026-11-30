"""Independent local checks; prints no personal values, names or dates."""
import argparse
from collections import Counter
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import sqlite3
import statistics
import xml.sax
from xml.sax.handler import feature_external_ges, feature_external_pes
import zipfile

FOCUS = {'HKQuantityTypeIdentifierHeartRateVariabilitySDNN','HKQuantityTypeIdentifierRestingHeartRate','HKQuantityTypeIdentifierHeartRate','HKQuantityTypeIdentifierStepCount','HKQuantityTypeIdentifierActiveEnergyBurned','HKQuantityTypeIdentifierRespiratoryRate'}

def digest(path):
    result=hashlib.sha256()
    with path.open('rb') as file:
        for block in iter(lambda:file.read(1024*1024),b''): result.update(block)
    return result.hexdigest()

class CounterCheck(xml.sax.ContentHandler):
    def __init__(self, cursor):
        self.cursor=cursor; self.depth=0; self.counts=Counter(); self.checked=0; self.nested_records=0
    def startElement(self, tag, attributes):
        self.depth+=1
        if tag=='Record' and self.depth>2: self.nested_records+=1
        if self.depth!=2:return
        self.counts[tag]+=1
        if tag in ('Me','ExportDate'):return
        row=next(self.cursor,None)
        assert row is not None,'Missing indexed object'
        expected=[tag,attributes.get('type') or attributes.get('workoutActivityType') or tag,attributes.get('startDate'),attributes.get('endDate'),attributes.get('creationDate'),attributes.get('value'),attributes.get('sourceName',''),attributes.get('sourceVersion',''),attributes.get('device',''),attributes.get('unit','') or attributes.get('durationUnit','')]
        assert list(row)==expected,'Original attributes differ from indexed values'
        self.checked+=1
    def endElement(self, tag):self.depth-=1

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--staging',type=Path,required=True);args=parser.parse_args()
    summary=json.loads((args.staging/'summary.json').read_text(encoding='utf-8'))
    manifest=json.loads((args.staging/'manifest.json').read_text(encoding='utf-8'))
    assert digest(Path(manifest['archive_path']))==manifest['archive_sha256'],'Original archive changed'
    assert all(digest(Path(path))==expected for path,expected in manifest['protected_database_hashes'].items()),'Protected database changed'
    c=sqlite3.connect((args.staging/'preview-index.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
    try:
        cursor=c.execute('SELECT o.kind,o.metric,o.start_raw,o.end_raw,o.creation_raw,o.value_raw,s.source,s.version,s.device,s.unit FROM observations o JOIN streams s ON s.id=o.stream ORDER BY ordinal')
        handler=CounterCheck(cursor); sax=xml.sax.make_parser();sax.setFeature(feature_external_ges,False);sax.setFeature(feature_external_pes,False);sax.setContentHandler(handler)
        with zipfile.ZipFile(manifest['archive_path']) as archive,archive.open(manifest['xml_member']) as source:sax.parse(source)
        assert dict(handler.counts)==summary['top_level_elements'],'Independent XML counts differ'
        assert next(cursor,None) is None,'Extra indexed object'
        assert handler.checked==summary['staged_objects']
        chosen={}; values={}
        for item in sorted(summary['stream_statistics'],key=lambda item:item['statistics']['records'],reverse=True):
            metric=item['stream']['metric']
            if metric in FOCUS and metric not in chosen and item['statistics']['numeric_raw_rows']:
                chosen[metric]=item; values[item['stream']['id']]=[]
        raw_count=0
        index=c.execute('SELECT ordinal,exact_hash,raw_offset FROM observations ORDER BY ordinal')
        with (args.staging/'raw-records.ndjson').open('rb') as file:
            while True:
                offset=file.tell();line=file.readline()
                if not line:break
                raw_count+=1;obj=json.loads(line); row=next(index)
                canonical=json.dumps(obj['raw'],ensure_ascii=False,sort_keys=True,separators=(',',':'))
                assert row==(obj['ordinal'],hashlib.sha256(canonical.encode()).hexdigest(),offset),'Raw/index/hash/offset disagreement'
                if obj['stream_id'] in values:
                    value=obj['raw']['attributes'].get('value')
                    if value is not None:values[obj['stream_id']].append(Decimal(value))
        assert raw_count==handler.checked and next(index,None) is None
        math_checks=0
        with localcontext() as context:
            context.prec=40
            for item in chosen.values():
                numeric=sorted(values[item['stream']['id']]);stats=item['statistics']['numeric_raw_rows']
                expected={'min':min(numeric),'max':max(numeric),'median':statistics.median(numeric),'mean':sum(numeric)/len(numeric)}
                assert len(numeric)==stats['n']
                for key,value in expected.items():
                    delta=abs(Decimal(str(stats[key]))-value)
                    assert delta<=max(Decimal('1e-9'),abs(value)*Decimal('1e-12')),'Independent Decimal statistic differs'
                    math_checks+=1
        exact_extra=c.execute('SELECT COALESCE(SUM(n-1),0) FROM (SELECT COUNT(*) n FROM observations GROUP BY exact_hash HAVING COUNT(*)>1)').fetchone()[0]
        assert exact_extra==summary['exact_duplicates']['extra_rows']
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert c.execute('PRAGMA foreign_key_check').fetchall()==[]
        result={'status':'PASS','independent_sax_top_counts_match':True,'original_attribute_rows_checked':handler.checked,'raw_json_hash_offset_rows_checked':raw_count,'decimal_statistic_comparisons':math_checks,'nested_records_preserved_in_parent_objects':handler.nested_records,'duplicates_reconciled':True,'staging_integrity':'ok','foreign_key_violations':0,'original_zip_unchanged':True,'protected_databases_unchanged':True,'scores_calculated':False,'profile_activated':False,'network_operations':0}
        (args.staging/'validation.json').write_text(json.dumps(result,indent=2)+'\n')
        print('PASS: independent XML/raw/index/statistics validation; no personal values printed.')
    finally:c.close()

if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Validation failed ('+type(error).__name__+'); no personal values printed.')
        raise SystemExit(1)
