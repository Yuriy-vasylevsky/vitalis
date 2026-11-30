import copy
from datetime import datetime,timezone
from fractions import Fraction
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from data_quality.engine import evaluate,source_evidence,find_groups,window_support,source_decisions,readonly,digest,connected_overlaps
from data_quality.policies import POLICIES,metric_for

def stream(identity='s1',family='Other'):
    return {'stream_id':identity,'kind':'Record','metric_type':POLICIES['heart_rate']['type'],'source_name':'Fictional App','source_version':'1','device_original':'<HKDevice: 0x123, name: Example, model: Watch, hardware: Watch9,5, software: 1>','unit_original':'count/min','family_label':family,'context_json':'{}'}

def row(identity='r1',metric='heart_rate',value='60',unit='count/min',start='2024-01-01 00:00:00 +0000',end='2024-01-01 00:01:00 +0000',stream_id='s1'):
    original_type=POLICIES[metric]['type']
    def projected(text):
        try:return datetime.fromisoformat(text).astimezone(timezone.utc).isoformat(timespec='microseconds')
        except ValueError:return None
    return {'record_id':identity,'kind':'Record','metric_type':original_type,'stream_id':stream_id,'value_original':value,'unit_original':unit,'start_original':start,'end_original':end,'start_utc':projected(start),'end_utc':projected(end),'start_local_date':start[:10] if start!='bad' else None,'end_local_date':end[:10],'exact_hash':'exact-'+identity,'candidate_hash':'candidate-'+identity,'duplicate_group_id':None,'ordinal':1,'raw_payload_json':'{"children":[]}'}

def assessed(**kwargs):
    record=row(**kwargs);source=stream(record['stream_id']);return evaluate(record,source,source_evidence(source))

class QualityTests(unittest.TestCase):
    def test_identity_is_not_inherited_from_family(self):
        a=source_evidence(stream(family='Apple Watch'));b=source_evidence(stream(family='iPhone'))
        self.assertEqual(a,b);self.assertFalse(a['identity_verified'])
        self.assertEqual(a['descriptor_claims']['hardware'],'Watch9,5')

    def test_descriptor_source_conflict_is_review_not_proof(self):
        source=stream();source['source_name']='iPhone';evidence=source_evidence(source)
        self.assertEqual(len(evidence['contradictions']),1)
        result=evaluate(row(),source,evidence)
        self.assertEqual(result['category'],'B');self.assertFalse(any(i['level']=='technical' for i in result['issues']))

    def test_normal_measurement_verified_only_for_declared_use(self):
        self.assertEqual(assessed()['category'],'A')

    def test_unusual_physiology_does_not_become_technical_error(self):
        result=assessed(value='999')
        self.assertEqual(result['category'],'B')
        self.assertFalse(any(i['level'] in ('technical','exclude') for i in result['issues']))

    def test_extreme_finite_value_is_review_not_overflow_or_rounding(self):
        result=assessed(value='1e9999');self.assertEqual(result['category'],'B')
        from data_quality.engine import number_key
        from decimal import Decimal
        self.assertEqual(number_key(Decimal('35.0')),number_key(Decimal('35')))
        self.assertNotEqual(number_key(Decimal('35.00000000000000000000000000001')),number_key(Decimal('35')))

    def test_negative_quantity_and_nan_are_technical(self):
        for value in ('-1','NaN','Infinity',''):
            with self.subTest(value=value):
                result=assessed(value=value);self.assertEqual(result['category'],'C')
                self.assertTrue(any(i['level']=='technical' for i in result['issues']))

    def test_zero_rate_is_use_exclusion_without_technical_diagnosis(self):
        result=assessed(value='0');self.assertEqual(result['category'],'C')
        self.assertFalse(any(i['level']=='technical' for i in result['issues']))

    def test_sdnn_and_rmssd_are_not_interchangeable(self):
        self.assertEqual(metric_for(POLICIES['hrv_sdnn']['type']),'hrv_sdnn')
        self.assertEqual(metric_for('ProviderRMSSD'),'hrv_rmssd')
        self.assertEqual(metric_for('ProviderSDNN_RMSSD'),'ambiguous_hrv')
        self.assertNotEqual(assessed(metric='hrv_sdnn',unit='ms',value='30')['metric'],assessed(metric='hrv_rmssd',unit='ms',value='30')['metric'])

    def test_seconds_not_checked_as_milliseconds_or_converted(self):
        result=assessed(metric='hrv_sdnn',value='0.05',unit='s')
        self.assertEqual(result['category'],'C')
        self.assertFalse(any(i['code']=='physiological_value_context_review' for i in result['issues']))
        self.assertEqual(result['value_key'],'0.05')

    def test_bad_dates_and_stored_projection_mismatch(self):
        self.assertEqual(assessed(start='bad')['category'],'C')
        raw=row();raw['start_utc']='incorrect';source=stream()
        self.assertEqual(evaluate(raw,source,source_evidence(source))['category'],'C')

    def test_sleep_category_semantics_and_zero_interval(self):
        self.assertEqual(assessed(metric='sleep',value='HKCategoryValueSleepAnalysisAsleepREM',unit=None)['category'],'A')
        in_bed=assessed(metric='sleep',value='HKCategoryValueSleepAnalysisInBed',unit=None)
        self.assertEqual(in_bed['category'],'C');self.assertFalse(any(i['level']=='technical' for i in in_bed['issues']))
        self.assertEqual(assessed(metric='sleep',value='unknown',unit=None)['category'],'C')
        self.assertEqual(assessed(metric='sleep',value='3',unit=None,end='2024-01-01 00:00:00 +0000')['category'],'C')

    def test_zero_steps_and_energy_are_not_missing(self):
        for metric,unit in [('steps','count'),('active_energy','kcal')]:
            self.assertEqual(assessed(metric=metric,value='0',unit=unit)['category'],'A')

    def test_energy_units_are_never_automatically_converted(self):
        result=assessed(metric='active_energy',value='4.184',unit='kJ')
        self.assertEqual(result['value_key'],'4.184');self.assertEqual(result['unit'],'kJ')

    def test_point_hrv_has_unknown_protocol_not_bad_interval(self):
        result=assessed(metric='hrv_sdnn',value='30',unit='ms',end='2024-01-01 00:00:00 +0000')
        self.assertEqual(result['category'],'B');self.assertFalse(any(i['level']=='technical' for i in result['issues']))

    def test_support_matches_independent_fraction_and_no_duplicate_inflation(self):
        first=assessed();second=assessed(identity='r2',start='2024-01-02 00:00:00 +0000',end='2024-01-02 00:01:00 +0000')
        duplicate=copy.deepcopy(first);duplicate['record_id']='duplicate'
        invalid=assessed(identity='bad',value='NaN')
        support=window_support([first,second,duplicate,invalid],'2024-01-01','2024-01-07')
        self.assertEqual(support['raw_rows'],4);self.assertEqual(support['distinct_payloads'],3)
        self.assertAlmostEqual(support['support_index'],float(Fraction(4,21)))

    def test_missing_metric_support_zero_not_a_health_value(self):
        self.assertEqual(window_support([],'2024-01-01','2024-01-07')['support_index'],0)

    def test_selection_is_one_stream_and_default_is_not_active(self):
        a=assessed();b=assessed(identity='b',stream_id='s2',start='2024-01-02 00:00:00 +0000',end='2024-01-02 00:01:00 +0000')
        sources={'s1':stream(),'s2':stream('s2','Apple Watch')}
        decisions=source_decisions([a,b],sources,'2024-01-07',(7,))
        heart=next(d for d in decisions if d['metric']=='heart_rate')
        self.assertIsNone(heart['selected_stream_id']);self.assertEqual(heart['recommended_stream_id'],'s1')
        self.assertAlmostEqual(heart['support']['support_index'],float(Fraction(1,7)))
        explicit=source_decisions([a,b],sources,'2024-01-07',(7,),{'heart_rate':'s2'})
        self.assertEqual(next(d for d in explicit if d['metric']=='heart_rate')['selected_stream_id'],'s2')
        self.assertFalse(any(d['active_profile'] for d in explicit))

    def test_unknown_selection_rejected_and_no_implicit_fallback(self):
        with self.assertRaises(ValueError):source_decisions([assessed()],{'s1':stream()},'2024-01-07',(7,),{'heart_rate':'unknown'})
        decision=next(d for d in source_decisions([assessed()],{'s1':stream()},'2024-02-07',(7,),{'heart_rate':'s1'}) if d['metric']=='heart_rate')
        self.assertIsNone(decision['selected_stream_id'])
        alternative=assessed(identity='alternative',stream_id='s2',start='2024-02-01 00:00:00 +0000',end='2024-02-01 00:01:00 +0000')
        decision=next(d for d in source_decisions([assessed(),alternative],{'s1':stream(),'s2':stream('s2')},'2024-02-07',(7,),{'heart_rate':'s1'}) if d['metric']=='heart_rate')
        self.assertEqual(decision['recommended_stream_id'],'s2')
        self.assertIsNone(decision['selected_stream_id']);self.assertEqual(decision['support_basis_stream_id'],'s1')
        self.assertEqual(decision['support']['support_index'],0)

    def test_expected_sleep_envelope_is_not_a_stage_conflict(self):
        envelope=assessed(identity='bed',metric='sleep',value='0',unit=None)
        stage=assessed(identity='core',metric='sleep',value='3',unit=None)
        groups=find_groups([envelope,stage],[],[])
        self.assertFalse(any(g['kind']=='sleep_detailed_stage_conflict_candidate' for g in groups))

    def test_conflicting_stages_are_reviewed_and_not_erased(self):
        core=assessed(identity='core',metric='sleep',value='3',unit=None);deep=assessed(identity='deep',metric='sleep',value='4',unit=None)
        groups=find_groups([core,deep],[],[])
        self.assertTrue(any(g['kind']=='sleep_detailed_stage_conflict_candidate' for g in groups))
        self.assertEqual(core['category'],'B');self.assertEqual(deep['category'],'B')

    def test_touching_endpoints_are_not_overlaps(self):
        a=assessed();b=assessed(identity='b',start='2024-01-01 00:01:00 +0000',end='2024-01-01 00:02:00 +0000')
        self.assertEqual(list(connected_overlaps([a,b])),[])

    def test_cross_source_coincidence_never_deletes_or_merges(self):
        a=assessed();b=assessed(identity='b',stream_id='s2');before=(a['record_id'],b['record_id'])
        groups=find_groups([a,b],[],[])
        self.assertTrue(any(g['kind']=='cross_stream_same_value_interval_candidate' for g in groups))
        self.assertEqual((a['record_id'],b['record_id']),before);self.assertEqual(a['category'],'A')

    def test_daily_summary_coexistence_is_not_numerical_equivalence(self):
        increment=assessed(metric='steps',unit='count',value='10')
        groups=find_groups([increment],[{'record_id':'summary','day':'2024-01-01'}],[])
        self.assertTrue(any(g['kind']=='summary_and_increment_coexistence' for g in groups))
        self.assertFalse(any(g['kind']=='exact_duplicate' for g in groups))

    def test_native_identifier_conflict_is_a_review_candidate(self):
        a=assessed();b=assessed(identity='b',value='65')
        natives=[{'record_id':r['record_id'],'source_name':'Fictional','key_original':'uuid','value_original':'same-fictional-id'} for r in (a,b)]
        groups=find_groups([a,b],[],natives)
        self.assertTrue(any(g['kind']=='native_identifier_multiple_payloads' for g in groups))
        self.assertEqual(a['category'],'B');self.assertEqual(b['category'],'B')

    def test_readonly_boundary_rejects_writes_and_preserves_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'source.sqlite';c=sqlite3.connect(path);c.execute('CREATE TABLE original(value TEXT)');c.commit();c.close();before=digest(path)
            with readonly(path) as source:
                with self.assertRaises(sqlite3.OperationalError):source.execute("INSERT INTO original VALUES('not allowed')")
                self.assertEqual(source.execute('PRAGMA query_only').fetchone()[0],1)
                self.assertEqual(source.execute('PRAGMA foreign_keys').fetchone()[0],1)
            self.assertEqual(digest(path),before)

if __name__=='__main__':unittest.main()
