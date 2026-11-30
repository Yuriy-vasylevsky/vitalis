"""Fictional XML tests only; never reads the owner's archive."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
import zipfile
from preview_apple_health import safe_archive, scan_xml, parse, summarize, timestamp, source_family, inspect_flags

class PreviewTests(unittest.TestCase):
    def test_offsets_and_source_separation(self):
        self.assertEqual(timestamp('2024-01-01 01:00:00 +0300').utcoffset().total_seconds(),10800)
        self.assertIsNone(timestamp('invalid'))
        self.assertEqual(source_family('Pillow','Apple Watch'),'Pillow')
        self.assertEqual(source_family('Zepp Life','Watch'),'Zepp Life')
        self.assertEqual(source_family('Unknown',''),'Other')

    def test_streaming_duplicates_nulls_and_sleep_overlap(self):
        record='<Record type="HKQuantityTypeIdentifierHeartRateVariabilitySDNN" sourceName="Apple Watch" sourceVersion="1" device="Watch" unit="ms" value="35" startDate="2024-01-01 10:00:00 +0200" endDate="2024-01-01 10:00:00 +0200"/>'
        sleep='<Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="Pillow" value="%s" startDate="2024-01-01 22:00:00 +0200" endDate="2024-01-02 06:00:00 +0200"/>'
        xml='<HealthData><ExportDate value="2024-01-03 00:00:00 +0200"/><Me HKCharacteristicTypeIdentifierDateOfBirth="1999-01-01"/>'+record+record+record.replace('sourceName="Apple Watch"','sourceName="Zepp Life"')+sleep%'HKCategoryValueSleepAnalysisInBed'+sleep%'HKCategoryValueSleepAnalysisAsleepCore'+'<Record type="HKQuantityTypeIdentifierStepCount" sourceName="iPhone" value="0" unit="count" startDate="bad" endDate="2024-01-02 00:00:00 +0200"/></HealthData>'
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); path=root/'test.zip'
            with zipfile.ZipFile(path,'w') as archive: archive.writestr('apple_health_export/export.xml',xml)
            with zipfile.ZipFile(path) as archive:
                _,info=safe_archive(archive); scan_xml(archive,info); connection,meta=parse(archive,info,root)
            result=summarize(connection,meta); connection.close()
            self.assertEqual(result['staged_objects'],6)
            self.assertEqual(result['exact_duplicates']['extra_rows'],1)
            self.assertEqual(result['families']['Apple Watch'],2)
            self.assertEqual(result['families']['Zepp Life'],1)
            self.assertEqual(result['me_elements_omitted_from_staging'],1)
            self.assertNotIn('DateOfBirth',(root/'raw-records.ndjson').read_text())
            self.assertTrue(any(issue['code']=='malformed_startDate' for issue in result['quality_issues']))
            pillow=next(item for item in result['stream_statistics'] if item['stream']['family']=='Pillow')
            self.assertEqual(pillow['statistics']['intervals']['union_seconds'],8*3600)
            self.assertEqual(pillow['statistics']['intervals']['connected_interval_blocks'],1)
            self.assertEqual(len(pillow['statistics']['sleep_categories']),2)

    def test_entity_and_traversal_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'test.zip'
            with zipfile.ZipFile(path,'w') as archive: archive.writestr('export.xml','<!DOCTYPE HealthData [<!ENTITY x "unsafe">]><HealthData/>')
            with zipfile.ZipFile(path) as archive:
                _,info=safe_archive(archive)
                with self.assertRaises(ValueError): scan_xml(archive,info)
            path=Path(directory)/'traversal.zip'
            with zipfile.ZipFile(path,'w') as archive: archive.writestr('../export.xml','<HealthData/>')
            with zipfile.ZipFile(path) as archive:
                with self.assertRaises(ValueError): safe_archive(archive)

    def test_candidate_does_not_mean_exact_duplicate(self):
        first='<Record type="HKQuantityTypeIdentifierStepCount" sourceName="iPhone" unit="count" value="12" startDate="2024-01-01 00:00:00 +0200" endDate="2024-01-01 00:01:00 +0200" creationDate="%s"/>'
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); path=root/'test.zip'
            with zipfile.ZipFile(path,'w') as archive: archive.writestr('export.xml','<HealthData>'+first%'2024-01-01 00:02:00 +0200'+first%'2024-01-01 00:03:00 +0200'+'</HealthData>')
            with zipfile.ZipFile(path) as archive:
                _,info=safe_archive(archive); connection,meta=parse(archive,info,root)
            result=summarize(connection,meta); connection.close()
            self.assertEqual(result['exact_duplicates']['extra_rows'],0)
            self.assertEqual(result['observation_key_candidates']['extra_rows'],1)

    def test_daily_summaries_are_not_malformed_measurement_intervals(self):
        self.assertEqual(inspect_flags('ActivitySummary', {'dateComponents':'2024-01-01'},None)[0], [])
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); path=root/'test.zip'
            with zipfile.ZipFile(path,'w') as archive: archive.writestr('export.xml','<HealthData><ActivitySummary dateComponents="2024-01-01"/><ActivitySummary dateComponents="2024-01-02"/></HealthData>')
            with zipfile.ZipFile(path) as archive:
                _,info=safe_archive(archive); connection,meta=parse(archive,info,root)
            result=summarize(connection,meta); connection.close()
            self.assertEqual(result['observation_key_candidates']['extra_rows'],0)
            self.assertEqual(result['coverage']['distinct_local_start_dates'],2)
            self.assertEqual(result['quality_issues'],[])

    def test_sdnn_rmssd_units_and_versions_stay_separate(self):
        base='<Record type="%s" sourceName="Watch" sourceVersion="%s" device="Watch" unit="%s" value="35" startDate="2024-01-01 00:00:00 +0200" endDate="2024-01-01 00:00:00 +0200"/>'
        xml='<HealthData>'+base%('HKQuantityTypeIdentifierHeartRateVariabilitySDNN','1','ms')+base%('customRMSSD','1','ms')+base%('HKQuantityTypeIdentifierHeartRateVariabilitySDNN','2','ms')+base%('HKQuantityTypeIdentifierHeartRateVariabilitySDNN','1','s')+'</HealthData>'
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);path=root/'test.zip'
            with zipfile.ZipFile(path,'w') as archive:archive.writestr('export.xml',xml)
            with zipfile.ZipFile(path) as archive:
                _,info=safe_archive(archive);connection,meta=parse(archive,info,root)
            result=summarize(connection,meta);connection.close()
            self.assertEqual(len(result['stream_statistics']),4)
            self.assertEqual(result['observation_key_candidates']['extra_rows'],0)

    def test_crc_corruption_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'test.zip'
            with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_STORED) as archive:archive.writestr('export.xml','<HealthData/>')
            data=path.read_bytes().replace(b'<HealthData/>',b'<HealthDatx/>');path.write_bytes(data)
            with zipfile.ZipFile(path) as archive:
                with self.assertRaises(ValueError):safe_archive(archive)

if __name__=='__main__': unittest.main()
