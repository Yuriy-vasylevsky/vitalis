"""Verify real local HTTP reads and unchanged accepted databases; no installs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import socket
import sqlite3
import subprocess
import sys
from time import monotonic,sleep
from local_http_probe import request_bytes


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def counts(path):
    c=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        return {'schema':c.execute('PRAGMA user_version').fetchone()[0],
                'counts':{t:c.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('analytics_results','analytics_runs','analytics_approval_ledger','analytics_component_approvals')},
                'integrity':c.execute('PRAGMA integrity_check').fetchone()[0],
                'foreign_key_check':c.execute('PRAGMA foreign_key_check').fetchall()}
    finally:c.close()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    root=Path('C:/Projects/VITALIS');out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    paths={'working':root/'local-data/development/analytics.sqlite','original':root/'local-data/task004-verified/analytics.sqlite',
           'backup':root/'local-data/historical-backups/task0052/analytics-legacy.sqlite',
           'disposable':root/'documentation/task0051-remediation/evidence-run1/migrated-original.sqlite'}
    before={role:{'path':str(path),'sha256':digest(path)} for role,path in paths.items()}
    state_before=counts(paths['working']);assert state_before['integrity']=='ok' and state_before['foreign_key_check']==[]
    with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    env=os.environ.copy();env['VITALIS_ANALYTICS_DB']=str(paths['working'])
    evidence=[]
    def request(path,method='GET'):
        status,body=request_bytes(f'http://127.0.0.1:{port}'+path,method=method)
        try:data=json.loads(body)
        except json.JSONDecodeError:data=body.decode()
        evidence.append({'path':path,'method':method,'status':status})
        return status,data
    with (out/'server.txt').open('w',encoding='utf-8') as log:
        server=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port),
                                 '--lifespan','on','--no-access-log','--log-level','warning'],cwd=root/'backend',env=env,
                                stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        try:
            deadline=monotonic()+25
            while True:
                try:
                    assert request('/api/v1/health')[0]==200;break
                except (OSError,TimeoutError):
                    if monotonic()>deadline or server.poll() is not None:raise
                    sleep(.1)
            assert request('/health')==(200,{'status':'ok'})
            status,profiles=request('/api/v1/profiles');assert status==200 and len(profiles['profiles'])==3
            routes=[f"/api/v1/profiles/{p['id']}/{route}" for p in profiles['profiles'] for route in ('dashboard','scores','sleep','activity','heart','history')]
            with ThreadPoolExecutor(4) as pool:responses=list(pool.map(request,routes))
            assert all(status==200 for status,_ in responses)
            for _,body in responses:
                text=json.dumps(body)
                assert not any(s in text for s in ('C:\\','snapshot_id','"manifest"','date_of_birth','biological_sex','"payload"'))
            profile=profiles['profiles'][0]['id']
            for label,day in (('available','2026-08-13'),('unavailable','2026-07-02')):
                status,body=request(f'/api/v1/profiles/{profile}/dashboard?date={day}');assert status==200
                (out/f'example-{label}.json').write_text(json.dumps(body,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
            status,docs=request('/docs');assert status==200 and 'https://' not in docs
            status,openapi=request('/openapi.json');assert status==200
            (out/'openapi.json').write_text(json.dumps(openapi,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
            assert request('/api/v1/profiles/not-uuid/scores')[0]==422
            assert request('/api/v1/profiles','POST')[0]==405
        finally:
            if server.poll() is None:server.terminate();server.wait(timeout=10)
    after={role:{'path':str(path),'sha256':digest(path)} for role,path in paths.items()}
    state_after=counts(paths['working'])
    assert before==after and state_before==state_after
    original_hashes=json.loads((root/'documentation/task0051-remediation/final-checks/summary.json').read_text())['production_file_hashes']
    assert all(digest(root/path)==value for path,value in original_hashes.items())
    sys.path.insert(0,str(root/'backend'))
    from app.analytics.persistence import code_bundle
    from app.analytics.versioning import fingerprint
    c=sqlite3.connect(paths['working'].as_uri()+'?mode=ro',uri=True)
    try:manifest=json.loads(c.execute('SELECT manifest FROM analytics_algorithms WHERE version=?',('vitalis-relative-wellness-0.2.1',)).fetchone()[0])
    finally:c.close()
    assert fingerprint(code_bundle())==manifest['bundle_hash']
    report={'http_checks':evidence,'all_endpoint_profile_reads_passed':True,'before':before,'after':after,
            'database_before':state_before,'database_after':state_after,'analytics_modules_unchanged':len(original_hashes),
            'current_algorithm_bundle_matches_saved_0_2_1':True,'probe_transport':'client_closes_after_complete_body_no_retries'}
    (out/'verification.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':'PASS','http_checks':len(evidence),'unchanged_databases':len(paths),'counts':state_after['counts'],'unchanged_analytics_modules':len(original_hashes)},indent=2))


if __name__=='__main__':main()
