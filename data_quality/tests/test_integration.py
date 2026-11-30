import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from data_quality.cli import run
from data_quality.engine import digest

class IntegrationTests(unittest.TestCase):
    def test_whole_engine_writes_only_derived_artifacts_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);database=root/'personal.sqlite';c=sqlite3.connect(database)
            c.executescript('''PRAGMA application_id=1448101937; PRAGMA user_version=1;
CREATE TABLE personal_streams(stream_id TEXT PRIMARY KEY,kind TEXT,metric_type TEXT,source_name TEXT,source_version TEXT,device_original TEXT,unit_original TEXT,family_label TEXT,context_json TEXT);
CREATE TABLE personal_records(record_id TEXT PRIMARY KEY,stream_id TEXT,kind TEXT,metric_type TEXT,value_original TEXT,unit_original TEXT,start_original TEXT,end_original TEXT,start_utc TEXT,end_utc TEXT,start_local_date TEXT,end_local_date TEXT,exact_hash TEXT,candidate_hash TEXT,duplicate_group_id TEXT,ordinal INTEGER,raw_payload_json TEXT,summary_date_original TEXT);
CREATE TABLE source_record_identifiers(record_id TEXT,key_original TEXT,value_original TEXT);
CREATE TABLE duplicate_groups(occurrence_count INTEGER);
''')
            metric='HKQuantityTypeIdentifierHeartRate'
            c.execute('INSERT INTO personal_streams VALUES(?,?,?,?,?,?,?,?,?)',('s1','Record',metric,'Fictional','1','<HKDevice: model: Watch>','count/min','Fake verified label','{}'))
            c.execute('INSERT INTO personal_records VALUES('+','.join('?' for _ in range(18))+')',('r1','s1','Record',metric,'60','count/min','2024-01-01 00:00:00 +0000','2024-01-01 00:01:00 +0000','2024-01-01T00:00:00.000000+00:00','2024-01-01T00:01:00.000000+00:00','2024-01-01','2024-01-01','exact','candidate',None,1,'{"children":[]}',None))
            c.commit();c.close();before=digest(database)
            result=run(database,root/'derived',root/'report.md',windows=(7,))
            self.assertEqual(result['record_count'],1);self.assertEqual(result['metrics']['heart_rate']['categories'],{'A':1})
            self.assertEqual(digest(database),before)
            derived=sqlite3.connect(root/'derived/data_quality.sqlite')
            try:
                self.assertEqual(derived.execute('PRAGMA integrity_check').fetchone()[0],'ok')
                self.assertEqual(derived.execute('SELECT COUNT(*) FROM record_quality').fetchone()[0],1)
                self.assertEqual(derived.execute('SELECT COUNT(*) FROM windows').fetchone()[0],9)
                self.assertEqual(derived.execute('PRAGMA foreign_key_check').fetchall(),[])
            finally:derived.close()
            self.assertTrue(all(d['selected_stream_id'] is None for d in result['decisions']))
            with self.assertRaises(ValueError):run(database,root/'derived',root/'report.md',windows=(7,))
            self.assertEqual(digest(database),before)

if __name__=='__main__':unittest.main()
