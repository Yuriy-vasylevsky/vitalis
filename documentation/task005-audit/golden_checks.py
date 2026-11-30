"""Independent hand/Decimal/Fraction audit cases; all fixtures are synthetic."""
from pathlib import Path
import sys
sys.path.insert(0,'C:/Projects/VITALIS/backend')
sys.path.insert(0,str(Path(__file__).parent))
from dataclasses import replace
from datetime import UTC,date,datetime,timedelta
from decimal import Decimal,localcontext
from fractions import Fraction
import json
from app.analytics.types import Observation,DailyView,Component
from app.analytics.baseline_engine import build_baseline,deviation
from app.analytics.common import penalty
from app.analytics.confidence_engine import component_support
from app.analytics.recovery_engine import recovery_score
from app.analytics.vital_score_engine import vital_score
from app.analytics.engine import AnalyticsEngine
from app.analytics.validation import load_profile
from app.schemas.health import Quality
from audit_driver import production,mid

OUT=Path(__file__).parent
checks=[]
def record(name,actual,expected,tolerance=1e-9):
    passed=abs(float(actual)-float(expected))<=tolerance if isinstance(expected,(int,float,Decimal,Fraction)) and not isinstance(expected,bool) else actual==expected
    checks.append({'name':name,'synthetic':True,'passed':passed,'actual':actual,'expected':str(expected)})

def fixture(feature,values):
    observations=tuple(Observation('synthetic-independent-user',feature,date(2026,1,1)+timedelta(days=i),value,
                                   'ms' if feature=='hrv_sdnn' else 'bpm',('synthetic-independent-stream',),
                                   (f'synthetic-independent-{i}',)) for i,value in enumerate(values))
    return DailyView('synthetic-independent-user','UTC','synthetic-epoch',observations)

with localcontext() as ctx:
    ctx.prec=60
    for feature,values in [('resting_heart_rate',[10.,12.,14.,16.,18.]),('hrv_sdnn',[9.,19.,39.,79.,159.])]:
        view=fixture(feature,values)
        b=build_baseline(view,feature,view.observations[0].stream,datetime(2026,1,8,tzinfo=UTC),7,snapshot_id='synthetic-audit')
        if feature=='resting_heart_rate':
            record('raw median independently known',b.raw_median,14)
            record('raw MAD independently known',b.raw_mad,2)
            record('robust scale independently known',b.scale,Decimal('2.965204437011204'))
            record('standardized deviation independently known',deviation(b,16),Decimal(2)/Decimal('2.965204437011204'))
        else:
            record('HRV center ln40',b.center,Decimal(40).ln())
            record('HRV MAD ln2 robust scale',b.scale,Decimal(2).ln()*Decimal('1.482602218505602'))
            record('HRV relative doubling standardized',deviation(b,79),Decimal(1)/Decimal('1.482602218505602'))
    for argument,expected in [(-1,0),(0,0),(1,Fraction(100,3)),(3,100),(4,100)]:
        record('component penalty '+str(argument),penalty(argument),expected)
    parts={name:Component(name,value,.8) for name,value in zip(('hrv','rhr','duration','regularity','load','activity'),(80,60,90,70,50,50))}
    record('Recovery full exact rational',recovery_score('synthetic-user',date(2026,1,1),parts).value,Fraction(368,5))
    core=recovery_score('synthetic-user',date(2026,1,1),{n:c for n,c in parts.items() if n!='load'})
    record('Recovery core exact rational',core.value,Fraction(686,9))
    record('core support not renormalized',core.support,Fraction(18,25))
    record('VITAL exact rational',vital_score('synthetic-user',date(2026,1,1),parts).value,Fraction(358,5))
    for missing in ('hrv','rhr','duration','regularity'):
        record('mandatory missing '+missing,recovery_score('synthetic-user',date(2026,1,1),{n:c for n,c in parts.items() if n!=missing}).value,None)

data=load_profile(Path('C:/Projects/VITALIS/test-data/synthetic'),'profile_a')
engine=production(data)
day=date(2026,8,22)
original=engine.calculate(day)
def metric_day(record):
    from zoneinfo import ZoneInfo
    return (record.interval_start or record.measured_at).astimezone(ZoneInfo(data.user.timezone)).date()
def changed(metrics=None,sleeps=None):
    payload=data.model_dump()
    if metrics is not None:payload['health_metrics']=metrics
    if sleeps is not None:payload['sleep_sessions']=sleeps
    from app.services.synthetic import ProfileDataset
    return AnalyticsEngine(ProfileDataset.model_validate(payload),as_of=engine.as_of,book=engine.book,streams=engine.streams)
for feature,label in [('hrv_sdnn','HRV'),('resting_heart_rate','RHR')]:
    e=changed([m for m in data.health_metrics if not(m.metric_type==feature and metric_day(m)==day)])
    record('missing current '+label+' withholds both',all(s.value is None for s in e.calculate(day)),True)
from zoneinfo import ZoneInfo
zone=ZoneInfo(data.user.timezone)
sleeps=[s.model_copy(update={'total_sleep_minutes':None,'awake_minutes':None,'data_quality':Quality.PARTIAL})
        if s.end_time.astimezone(zone).date()==day else s for s in data.sleep_sessions]
record('unknown total sleep withholds both',all(s.value is None for s in changed(sleeps=sleeps).calculate(day)),True)
removed={day-timedelta(days=i) for i in (1,2,3,4,5)}
sleeps=[s for s in data.sleep_sessions if s.end_time.astimezone(zone).date() not in removed]
scores=changed(sleeps=sleeps).calculate(day)
record('missing regularity withholds both',all(s.value is None for s in scores),True)
metrics=[m for m in data.health_metrics if not(m.metric_type=='steps' and metric_day(m)==day)]
scores=changed(metrics=metrics).calculate(day)
record('missing current steps withholds VITAL',scores[1].value,None)
record('missing current steps does not fabricate lag gap',scores[0].value,original[0].value)
metrics=[m for m in data.health_metrics if not(m.metric_type=='steps' and metric_day(m)==day-timedelta(days=1))]
scores=changed(metrics=metrics).calculate(day)
record('missing lag produces core-only Recovery',scores[0].variant,'core_only')
record('missing lag preserves independent current VITAL',scores[1].value,original[1].value)
sleeps=[s.model_copy(update={'rem_minutes':None,'core_minutes':None,'deep_minutes':None,'data_quality':Quality.PARTIAL})
        if s.end_time.astimezone(zone).date()==day else s for s in data.sleep_sessions]
scores=changed(sleeps=sleeps).calculate(day)
record('missing stages preserves known-duration Recovery',scores[0].value,original[0].value)
record('missing stages preserves VITAL',scores[1].value,original[1].value)
metrics=[m.model_copy(update={'value':m.value+40}) if m.metric_type=='resting_heart_rate' and metric_day(m)==day else m for m in data.health_metrics]
c=next(c for c in changed(metrics=metrics).calculate(day)[0].components if c.name=='rhr')
record('outlier remains present and flagged',c.value is not None and c.diagnostics['unusual'],True)
reference=engine.book.approvals[0].baseline
start=mid(date(2026,8,22),engine.view.timezone)
record('timezone transition cannot reuse reference',engine.book.select(replace(engine.view,timezone='Europe/London'),reference.feature,reference.stream,start)[0],None)
record('spring New York day 23h',(mid(date(2026,3,9),'America/New_York')-mid(date(2026,3,8),'America/New_York')).total_seconds()/3600,23)
record('fall New York day 25h',(mid(date(2026,11,2),'America/New_York')-mid(date(2026,11,1),'America/New_York')).total_seconds()/3600,25)
result={'checks':checks,'passed':sum(c['passed'] for c in checks),'failed':sum(not c['passed'] for c in checks)}
(OUT/'golden_results.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'golden_passed':result['passed'],'golden_failed':result['failed'],'failures':[c for c in checks if not c['passed']]},indent=2))
