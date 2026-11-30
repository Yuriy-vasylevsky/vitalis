"""Capture test-only fixtures from the actual read-only ASGI API, not invented scores."""
import asyncio
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'backend'));sys.path.insert(0,str(ROOT/'backend/tests'))
from test_analytics_read_api import get


if __name__=='__main__':
    os.environ['VITALIS_ANALYTICS_DB']='C:/Projects/VITALIS/local-data/development/analytics.sqlite'
    out=ROOT/'frontend/tests/fixtures';out.mkdir(parents=True,exist_ok=True)
    def save(name,path,params=None):
        status,data=get(path,params);assert status==200,(name,status)
        (out/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');return data
    profiles=save('profiles','/api/v1/profiles')['profiles']
    for i,profile in enumerate(profiles):
        save(f'latest-{i}',f"/api/v1/profiles/{profile['id']}/dashboard")
    identity=profiles[0]['id'];params={'start_date':'2026-09-22','end_date':'2026-09-28'}
    scores=save('scores',f'/api/v1/profiles/{identity}/scores',{'start_date':'2026-07-01','end_date':'2026-09-28','limit':100})
    save('heart',f'/api/v1/profiles/{identity}/heart',params);sleeps=save('sleep',f'/api/v1/profiles/{identity}/sleep',{'start_date':'2026-07-01','end_date':'2026-09-28','limit':100})
    def score(day,kind):return next((s for s in day['records'] if s['calculation_id']==day['selected'][kind]),None)
    days={
        'available':next(day['date'] for day in scores['days'] if (s:=score(day,'vital')) and s['status']=='available'),
        'unavailable':scores['days'][0]['date'],
        'reduced':next(day['date'] for day in scores['days'] if (s:=score(day,'recovery')) and s['status']=='available' and s['variant']=='core_only'),
        'missing-stages':next(day['date'] for day in sleeps['days'] if any(any(v is None for v in session['stages'].values()) for session in day['sleep'])),
        'missing-hrv':next(day['date'] for day in scores['days'] if (s:=score(day,'vital')) and any(part['name']=='hrv' and part['reason'] in ('missing_measurement','current_measurement_unavailable') for part in s['components'])),
    }
    for name,day in days.items():save(name,f'/api/v1/profiles/{identity}/dashboard',{'date':day})
    (out/'dates.json').write_text(json.dumps(days,indent=2)+'\n')
    print('Captured actual synthetic API fixtures:',days)
