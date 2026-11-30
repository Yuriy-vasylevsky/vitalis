"""Controlled import regression tests using invented, local-only fixtures."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from preview_apple_health import parse,summarize,digest,scan_xml,safe_archive
from import_personal_health import verify_staging,import_verified,read_only

def fixture(root):
    stage=root/'stage';stage.mkdir();archive_path=root/'fictional.zip'
    record='<Record type="HKQuantityTypeIdentifierHeartRateVariabilitySDNN" sourceName="Apple Watch" sourceVersion="1" device="Watch" unit="ms" value="35" startDate="2024-01-01 01:00:00 +0200" endDate="2024-01-01 01:00:00 +0200"><MetadataEntry key="HKExternalUUID" value="fictional-native-id"/></Record>'
    xml='<HealthData><ExportDate value="2024-01-03 00:00:00 +0200"/>'+record+record+record.replace('sourceName="Apple Watch"','sourceName="Zepp Life"')+record.replace('HeartRateVariabilitySDNN','customRMSSD')+'<ActivitySummary dateComponents="2024-01-01"/></HealthData>'
    with zipfile.ZipFile(archive_path,'w') as archive:archive.writestr('export.xml',xml)
    with zipfile.ZipFile(archive_path) as archive:
        _,info=safe_archive(archive);xml_hash=scan_xml(archive,info);connection,meta=parse(archive,info,stage)
    summary=summarize(connection,meta);connection.close()
    (stage/'summary.json').write_text(json.dumps(summary))
    (stage/'manifest.json').write_text(json.dumps({'archive_path':str(archive_path),'archive_sha256':digest(archive_path),'xml_member':'export.xml','xml_sha256':xml_hash,'protected_database_hashes':{}}))
    (stage/'validation.json').write_text(json.dumps({'status':'PASS','original_attribute_rows_checked':summary['staged_objects']}))
    return stage

class ImportTests(unittest.TestCase):
    def test_first_repeat_duplicates_native_identity_and_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);verified=verify_staging(fixture(root));db=root/'personal.sqlite'
            first=import_verified(verified,db);before=digest(db);repeat=import_verified(verified,db)
            self.assertEqual(first['action'],'imported');self.assertEqual(repeat['action'],'verified_noop')
            self.assertEqual(first['total'],5);self.assertEqual(first['duplicates'],(1,2,1))
            self.assertEqual(first['logical_record_sha256'],repeat['logical_record_sha256']);self.assertEqual(digest(db),before)
            c=read_only(db)
            try:
                self.assertEqual(c.execute('SELECT COUNT(DISTINCT record_id) FROM personal_records').fetchone()[0],5)
                self.assertEqual(c.execute('SELECT COUNT(*) FROM personal_streams').fetchone()[0],4)
                self.assertEqual(c.execute('SELECT COUNT(*) FROM source_record_identifiers').fetchone()[0],4)
                self.assertEqual(c.execute('SELECT COUNT(*) FROM personal_records WHERE duplicate_group_id IS NOT NULL').fetchone()[0],2)
                self.assertEqual(c.execute('PRAGMA foreign_key_check').fetchall(),[])
            finally:c.close()

    def test_interruption_rolls_back_and_same_input_recovers(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);stage=fixture(root);db=root/'interrupted.sqlite'
            code='from pathlib import Path;from import_personal_health import verify_staging,import_verified;import_verified(verify_staging(Path(__import__("sys").argv[1])),Path(__import__("sys").argv[2]),interrupt_after=2)'
            child=subprocess.run([sys.executable,'-c',code,str(stage),str(db)],cwd=Path(__file__).parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            self.assertEqual(child.returncode,73)
            c=sqlite3.connect(db)
            try:
                self.assertEqual(c.execute('SELECT COUNT(*) FROM personal_records').fetchone()[0],0)
                self.assertEqual(c.execute('SELECT COUNT(*) FROM import_batches').fetchone()[0],0)
            finally:c.close()
            result=import_verified(verify_staging(stage),db)
            self.assertEqual(result['total'],5)
            self.assertEqual(result['duplicates'],(1,2,1))

    def test_unrelated_database_is_not_modified(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);verified=verify_staging(fixture(root));db=root/'unrelated.sqlite'
            c=sqlite3.connect(db);c.execute('CREATE TABLE user_data(value TEXT)');c.commit();c.close();before=digest(db)
            with self.assertRaises(ValueError):import_verified(verified,db)
            self.assertEqual(digest(db),before)

    def test_changed_input_is_refused_not_appended(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);verified=verify_staging(fixture(root));db=root/'personal.sqlite';import_verified(verified,db);before=digest(db)
            modified=dict(verified);modified['batch_id']='0'*64
            with self.assertRaises(ValueError):import_verified(modified,db)
            self.assertEqual(digest(db),before)

    def test_tampered_staging_raw_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);stage=fixture(root)
            data=(stage/'raw-records.ndjson').read_text();(stage/'raw-records.ndjson').write_text(data.replace('"35"','"36"',1))
            with self.assertRaises(ValueError):verify_staging(stage)

    def test_tampered_committed_payload_is_not_a_successful_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);verified=verify_staging(fixture(root));db=root/'personal.sqlite';import_verified(verified,db)
            c=sqlite3.connect(db);c.execute("UPDATE personal_records SET value_original='999' WHERE ordinal=1");c.commit();c.close()
            before=digest(db)
            with self.assertRaises(ValueError):import_verified(verified,db)
            self.assertEqual(digest(db),before)

    def test_cloud_output_is_refused(self):
        from import_personal_health import private_destination
        with self.assertRaises(ValueError):private_destination(Path('C:/Users/fictional/OneDrive/personal.sqlite'))

if __name__=='__main__':unittest.main()
