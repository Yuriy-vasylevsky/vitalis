"""ASGI/API read tests without new Python dependencies or production writes."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3
from urllib.parse import urlencode
from uuid import uuid4
from zoneinfo import ZoneInfo
from datetime import datetime

import pytest
from pydantic import ValidationError
from app.main import app
from app.api.contracts import ScoreDTO,ProfilesDTO
from app.services.analytics_read import repository
from app.services.analytics_read import cursor_encode
from app.analytics.versioning import fingerprint
from app.analytics.persistence import AnalyticsStore
from app.analytics.engine import AnalyticsEngine

DB=Path('C:/Projects/VITALIS/local-data/development/analytics.sqlite')
A='15fa6e91-a130-5af0-bd59-eb68577ec0ba';B='4ebce25b-12a5-5c5e-b38d-c49ebe2c90fd'
C='934b263a-b9fa-53ff-90e6-5fb490d926dd'


async def call(path,query=None,method='GET'):
    messages=[]
    async def receive():return {'type':'http.request','body':b'','more_body':False}
    async def send(message):messages.append(message)
    scope={'type':'http','asgi':{'version':'3.0'},'http_version':'1.1','method':method,'scheme':'http',
           'path':path,'raw_path':path.encode(),'query_string':urlencode(query or {}).encode(),'root_path':'',
           'headers':[(b'host',b'127.0.0.1')],'client':('127.0.0.1',1234),'server':('127.0.0.1',8000)}
    await app(scope,receive,send)
    status=next(m['status'] for m in messages if m['type']=='http.response.start')
    body=b''.join(m.get('body',b'') for m in messages if m['type']=='http.response.body')
    try:payload=json.loads(body)
    except json.JSONDecodeError:payload=body.decode()
    return status,payload


def get(path,query=None):return asyncio.run(call(path,query))


@pytest.fixture(autouse=True)
def readonly_environment(monkeypatch):
    assert DB.exists(),'Verified TASK005.2 local database is required for these integration tests'
    monkeypatch.setenv('VITALIS_ANALYTICS_DB',str(DB))
    def forbidden(*args,**kwargs):raise AssertionError('GET attempted calculation/persistence/replay')
    monkeypatch.setattr(AnalyticsEngine,'calculate',forbidden)
    monkeypatch.setattr(AnalyticsStore,'save',forbidden)
    monkeypatch.setattr(AnalyticsStore,'replay',forbidden)


def test_profiles_are_synthetic_and_private_fields_absent():
    status,data=get('/api/v1/profiles');assert status==200
    assert len(ProfilesDTO.model_validate(data).profiles)==3
    text=json.dumps(data)
    for key in ('date_of_birth','biological_sex','height_cm','weight_kg','snapshot','C:','manifest'):assert key not in text
    assert [p['name'] for p in data['profiles']]==['Profile A','Profile B','Profile C']


@pytest.mark.parametrize('endpoint',['dashboard','scores','sleep','activity','heart','history'])
@pytest.mark.parametrize('profile',[A,B,C])
def test_all_read_routes_and_profile_isolation(endpoint,profile):
    status,data=get(f'/api/v1/profiles/{profile}/{endpoint}');assert status==200
    assert all(other not in json.dumps(data) for other in (A,B,C) if other!=profile)
    assert 'payload' not in json.dumps(data) and 'snapshot_id' not in json.dumps(data)


@pytest.mark.parametrize('profile',[A,B,C])
def test_persisted_scores_match_both_algorithm_versions_and_exact_reasons(profile):
    status,data=get(f'/api/v1/profiles/{profile}/scores',{'start_date':'2026-07-01','end_date':'2026-09-28','limit':100})
    assert status==200 and len(data['days'])==90 and data['next_cursor'] is None
    c=sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)
    expected={key:json.loads(payload) for key,payload in c.execute('SELECT calculation_id,score FROM analytics_results WHERE user_id=?',(profile,))}
    explanations={key:json.loads(payload) for key,payload in c.execute('SELECT calculation_id,explanation FROM analytics_results WHERE user_id=?',(profile,))};c.close()
    seen={}
    for day in data['days']:
        for result in day['records']:
            seen[result['calculation_id']]=result
            original=expected[result['calculation_id']]
            assert result['value']==original['value'] and result['reasons']==original['reasons']
            assert result['support']==original['support'] and result['completeness']==original['completeness']
            assert result['algorithm_version']==original['algorithm_version']
            components={part['name']:part for part in original['components']}
            explained={part['name']:part for part in explanations[result['calculation_id']]['components']}
            for component in result['components']:
                raw=components[component['name']]
                for field in ('value','raw_value','unit','reason','reference','deviation','support'):
                    assert component[field]==raw[field]
                for field in ('effective_weight','contribution','lost_points'):
                    assert component[field]==explained[component['name']][field]
                assert (component['baseline']['id'] if component['baseline'] else None)==raw['baseline_id']
    assert set(seen)==set(expected)
    assert {s['algorithm_version'] for s in seen.values()}=={s['algorithm_version'] for s in expected.values()}


def test_explicit_revision_and_missing_days():
    status,data=get(f'/api/v1/profiles/{A}/scores',{'start_date':'2026-08-13','end_date':'2026-08-13'})
    assert status==200
    day=data['days'][0];recovery=[r for r in day['records'] if r['kind']=='recovery']
    assert len(recovery)==2
    head=next(r for r in recovery if r['supersedes']);assert day['selected']['recovery']==head['calculation_id']
    status,old=get(f'/api/v1/profiles/{A}/dashboard',{'date':'2026-08-13','algorithm_version':'vitalis-relative-wellness-0.2.0'})
    assert status==200 and old['scores']['selected']['recovery']==head['supersedes']
    status,empty=get(f'/api/v1/profiles/{A}/scores',{'start_date':'2026-10-01','end_date':'2026-10-03'})
    assert status==200 and len(empty['days'])==3
    assert all(d['state']=='no_persisted_result' and not d['records'] for d in empty['days'])


def test_unavailable_does_not_hide_measurements_or_invent_stages():
    status,data=get(f'/api/v1/profiles/{A}/dashboard',{'date':'2026-07-02'})
    assert status==200 and all(r['status']=='unavailable' and r['value'] is None for r in data['scores']['records'])
    assert any(m['metric']=='hrv_sdnn' and m['value'] is not None for m in data['domains']['measurements'])
    status,sleeps=get(f'/api/v1/profiles/{A}/sleep',{'start_date':'2026-07-01','end_date':'2026-09-28','limit':100})
    assert status==200
    assert any(s['stages']['rem_minutes'] is None for d in sleeps['days'] for s in d['sleep'])


def test_date_pagination_and_history_keyset():
    params={'start_date':'2026-08-01','end_date':'2026-08-05','limit':2}
    first=get(f'/api/v1/profiles/{A}/scores',params)[1]
    second=get(f'/api/v1/profiles/{A}/scores',{**params,'cursor':first['next_cursor']})[1]
    assert [d['date'] for d in second['days']]==['2026-08-03','2026-08-04']
    assert get(f'/api/v1/profiles/{B}/scores',{**params,'cursor':first['next_cursor']})[0]==422
    hparams={'start_date':'2026-07-01','end_date':'2026-09-28','limit':3}
    one=get(f'/api/v1/profiles/{A}/history',hparams)[1]
    two=get(f'/api/v1/profiles/{A}/history',{**hparams,'cursor':one['next_cursor']})[1]
    assert len(one['records'])==len(two['records'])==3
    assert not {r['calculation_id'] for r in one['records']} & {r['calculation_id'] for r in two['records']}


@pytest.mark.parametrize('params',[{'start_date':'2026-09-01','end_date':'2026-08-01'},{'start_date':'2025-01-01','end_date':'2026-01-02'},{'limit':0},{'limit':101},{'start_date':'not-date'},{'cursor':'bad_cursor'}])
def test_invalid_query_rejected_without_details(params):
    status,data=get(f'/api/v1/profiles/{A}/scores',params)
    assert status==422 and set(data)=={'error'} and 'C:' not in json.dumps(data)


def test_profile_errors_and_write_routes_absent():
    assert get('/api/v1/profiles/not-uuid/scores')[0]==422
    assert get(f'/api/v1/profiles/{uuid4()}/scores')[0]==404
    assert asyncio.run(call('/api/v1/profiles',method='POST'))[0]==405


def test_connection_is_query_only_and_closed():
    with repository() as reader:
        c=reader.c
        for p,expected in [('query_only',1),('foreign_keys',1),('recursive_triggers',1),('busy_timeout',5000)]:assert c.execute('PRAGMA '+p).fetchone()[0]==expected
        with pytest.raises(sqlite3.OperationalError):c.execute("INSERT INTO analytics_runs VALUES(999999,NULL,'x','x')")
    with pytest.raises(sqlite3.ProgrammingError):c.execute('SELECT 1')


def test_gets_concurrent_errors_and_domains_never_modify_database():
    before=sha256(DB.read_bytes()).hexdigest()
    urls=['/api/v1/health','/api/v1/profiles',*[f'/api/v1/profiles/{A}/{p}' for p in ('dashboard','scores','sleep','activity','heart','history')]]
    with ThreadPoolExecutor(4) as pool:assert all(r[0]==200 for r in pool.map(get,urls))
    assert sha256(DB.read_bytes()).hexdigest()==before


def test_response_dto_rejects_inconsistent_availability():
    data=get(f'/api/v1/profiles/{A}/dashboard',{'date':'2026-08-22'})[1]['scores']['records'][0]
    with pytest.raises(ValidationError):ScoreDTO.model_validate({**data,'status':'unavailable'})
    with pytest.raises(ValidationError):ScoreDTO.model_validate({**data,'private_context':{}})


def test_sanitized_unconfigured_and_corrupt_results(monkeypatch,tmp_path):
    monkeypatch.delenv('VITALIS_ANALYTICS_DB');assert get('/api/v1/profiles')[0]==503
    copy=tmp_path/'corrupt.sqlite';shutil.copyfile(DB,copy)
    c=sqlite3.connect(copy)
    for name, in c.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall():c.execute(f'DROP TRIGGER "{name}"')
    c.execute('UPDATE analytics_results SET value=12.345 WHERE user_id=? AND target_date=?',(A,'2026-08-22'));c.commit();c.close()
    monkeypatch.setenv('VITALIS_ANALYTICS_DB',str(copy))
    status,data=get(f'/api/v1/profiles/{A}/dashboard',{'date':'2026-08-22'})
    assert status==500 and data['error']['code']=='persisted_integrity_error'
    assert str(copy) not in json.dumps(data)


def scratch_database(tmp_path,monkeypatch):
    path=tmp_path/'scratch.sqlite';shutil.copyfile(DB,path)
    c=sqlite3.connect(path)
    for name, in c.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall():c.execute(f'DROP TRIGGER "{name}"')
    c.commit();monkeypatch.setenv('VITALIS_ANALYTICS_DB',str(path))
    return c


def test_independent_heads_explicit_ambiguity_and_selection(monkeypatch,tmp_path):
    c=scratch_database(tmp_path,monkeypatch)
    key=c.execute('SELECT calculation_id FROM analytics_results WHERE user_id=? AND algorithm_version LIKE ?',(A,'%0.2.1')).fetchone()[0]
    c.execute('UPDATE analytics_results SET supersedes=NULL WHERE calculation_id=?',(key,));c.commit();c.close()
    params={'start_date':'2026-08-13','end_date':'2026-08-13'}
    status,data=get(f'/api/v1/profiles/{A}/scores',params)
    assert status==200 and data['days'][0]['ambiguous']==['recovery']
    assert data['days'][0]['selected']['recovery'] is None
    assert get(f'/api/v1/profiles/{A}/dashboard',{'date':'2026-08-13'})[0]==409
    assert get(f'/api/v1/profiles/{A}/heart',params)[0]==409
    status,chosen=get(f'/api/v1/profiles/{A}/dashboard',{'date':'2026-08-13','recovery_id':key})
    assert status==200 and chosen['scores']['selection_basis']=='explicit_calculation'
    assert chosen['scores']['selected']['recovery']==key


@pytest.mark.parametrize('target',['input_links','normalized_member','manifest','baseline','supersedes'])
def test_integrity_projection_rejects_corrupt_representations(monkeypatch,tmp_path,target):
    c=scratch_database(tmp_path,monkeypatch)
    key=c.execute('SELECT calculation_id FROM analytics_results WHERE user_id=? AND target_date=? AND kind=?',(A,'2026-08-22','recovery')).fetchone()[0]
    if target=='input_links':c.execute('DELETE FROM analytics_input_links WHERE calculation_id=?',(key,))
    elif target=='normalized_member':c.execute("UPDATE analytics_members SET content='{}'")
    elif target=='manifest':c.execute("UPDATE analytics_algorithms SET manifest='{}'")
    elif target=='baseline':c.execute("UPDATE analytics_anchors SET payload='{}'")
    else:
        foreign=c.execute('SELECT calculation_id FROM analytics_results WHERE user_id=? LIMIT 1',(B,)).fetchone()[0]
        c.execute('UPDATE analytics_results SET supersedes=? WHERE calculation_id=?',(foreign,key))
    c.commit();c.close()
    status,data=get(f'/api/v1/profiles/{A}/dashboard',{'date':'2026-08-22'})
    assert status==500 and data['error']['code']=='persisted_integrity_error'
    assert 'traceback' not in json.dumps(data).lower()


@pytest.mark.parametrize('profile,zone',[(A,'Europe/Kyiv'),(B,'America/New_York'),(C,'Europe/London')])
def test_frozen_zone_measurement_days_and_sdnn_only(profile,zone):
    status,data=get(f'/api/v1/profiles/{profile}/heart',{'start_date':'2026-07-01','end_date':'2026-07-07'})
    assert status==200 and len(data['days'])==7
    for day in data['days']:
        assert day['timezone']==zone
        for measurement in day['measurements']:
            assert measurement['metric'] in ('hrv_sdnn','resting_heart_rate')
            assert datetime.fromisoformat(measurement['measured_at']).astimezone(ZoneInfo(zone)).date().isoformat()==day['date']
            assert measurement['unit']==('ms' if measurement['metric']=='hrv_sdnn' else 'bpm')


def test_missing_observations_are_not_zero():
    status,data=get(f'/api/v1/profiles/{B}/heart',{'start_date':'2026-07-01','end_date':'2026-09-28','limit':100})
    assert status==200
    empty=[d for d in data['days'] if not any(m['metric']=='hrv_sdnn' and m['value'] is not None for m in d['measurements'])]
    assert empty
    assert all(not any(m['metric']=='hrv_sdnn' and m['value']==0 for m in d['measurements']) for d in empty)


def test_history_cursor_keys_are_validated():
    scope=fingerprint(['history',A,'2026-08-01','2026-08-05',None])
    cursor=cursor_encode(scope,['not-date','recovery','abc'])
    assert get(f'/api/v1/profiles/{A}/history',{'start_date':'2026-08-01','end_date':'2026-08-05','cursor':cursor})[0]==422


def test_domain_cursors_bound_to_domain():
    params={'start_date':'2026-08-01','end_date':'2026-08-05','limit':1}
    page=get(f'/api/v1/profiles/{A}/heart',params)[1]
    assert get(f'/api/v1/profiles/{A}/sleep',{**params,'cursor':page['next_cursor']})[0]==422


def test_explicit_calculation_cannot_cross_profile():
    c=sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)
    key=c.execute('SELECT calculation_id FROM analytics_results WHERE user_id=? AND kind=? LIMIT 1',(B,'recovery')).fetchone()[0];c.close()
    assert get(f'/api/v1/profiles/{A}/dashboard',{'date':'2026-08-22','recovery_id':key})[0]==422


def test_openapi_explicit_contract_and_no_write_operations():
    status,data=get('/openapi.json');assert status==200
    assert set(data['paths'])=={'/health','/api/v1/health','/api/v1/profiles',*[f'/api/v1/profiles/{{profile_id}}/{p}' for p in ('dashboard','scores','sleep','activity','heart','history')]}
    assert all(set(methods)=={'get'} for methods in data['paths'].values())
    assert all(name in data['components']['schemas'] for name in ('ScoreDTO','SleepStagesDTO','ProvenanceDTO','HistoryDTO','ErrorDTO'))
    assert get('/health')==(200,{'status':'ok'})


def test_unavailable_and_incomplete_databases_are_not_created_or_migrated(monkeypatch,tmp_path):
    missing=tmp_path/'missing.sqlite';monkeypatch.setenv('VITALIS_ANALYTICS_DB',str(missing))
    assert get('/api/v1/health')[0]==503 and not missing.exists()
    partial=tmp_path/'partial.sqlite';c=sqlite3.connect(partial);c.execute('PRAGMA user_version=2');c.close()
    before=partial.read_bytes();monkeypatch.setenv('VITALIS_ANALYTICS_DB',str(partial))
    assert get('/api/v1/health')[0]==503 and partial.read_bytes()==before


def test_database_structure_and_foreign_keys_unchanged():
    c=sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True)
    try:
        assert c.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
        assert c.execute('PRAGMA foreign_key_check').fetchall()==[]
        assert [c.execute(f'SELECT count(*) FROM {table}').fetchone()[0] for table in ('analytics_results','analytics_runs','analytics_approval_ledger','analytics_component_approvals')]==[542,545,15,1585]
    finally:c.close()


def test_docs_use_only_local_assets():
    status,html=get('/docs');assert status==200
    assert 'href="/openapi.json"' in html
    assert 'https://' not in html and '<script' not in html


@pytest.mark.parametrize('day',['0001-01-01','9999-12-31'])
def test_calendar_boundaries_do_not_overflow(day):
    status,data=get(f'/api/v1/profiles/{A}/scores',{'start_date':day,'end_date':day})
    assert status==200 and len(data['days'])==1 and data['days'][0]['records']==[]


def test_startup_does_not_initialize_writer_or_schema(monkeypatch):
    from app.core.analytics_startup import open_configured_store
    def forbidden(*args,**kwargs):raise AssertionError('Startup initialized AnalyticsStore writer')
    monkeypatch.setattr(AnalyticsStore,'__init__',forbidden)
    before=sha256(DB.read_bytes()).hexdigest();handle=open_configured_store()
    try:
        assert handle.connection.execute('PRAGMA query_only').fetchone()[0]==1
        with pytest.raises(sqlite3.OperationalError):handle.connection.execute('CREATE TABLE unwanted(x)')
    finally:handle.close()
    assert sha256(DB.read_bytes()).hexdigest()==before


def test_history_retains_requested_calendar_even_without_records():
    status,data=get(f'/api/v1/profiles/{A}/history',{'start_date':'2026-10-01','end_date':'2026-10-03'})
    assert status==200 and data['records']==[] and data['next_cursor'] is None
    assert data['calendar']==[{'date':f'2026-10-0{i}','state':'no_persisted_result'} for i in (1,2,3)]
