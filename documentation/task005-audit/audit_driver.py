"""TASK005 audit-only independent Decimal oracle, availability ledger and timings.

Reads production code/fixtures; writes NEW audit outputs only. All data synthetic.
Does not import production aggregation, baseline math or score math for oracle values.
"""
from pathlib import Path
import sys
ROOT=Path('C:/Projects/VITALIS')
sys.path.insert(0,str(ROOT/'backend'))
from collections import Counter,defaultdict
from datetime import UTC,date,datetime,time,timedelta
from decimal import Decimal,localcontext
from fractions import Fraction
import csv,json,math,sqlite3
from time import perf_counter
from zoneinfo import ZoneInfo

from app.analytics.engine import AnalyticsEngine,FEATURES
from app.analytics.baseline_engine import build_baseline
from app.analytics.validation import load_profile
from app.services.synthetic import generate

D=Decimal
K=D('1.482602218505602')
START=date(2026,7,1)
OUT=Path(__file__).resolve().parent


def mid(day,z):
    return datetime.combine(day,time(),ZoneInfo(z)).astimezone(UTC)


def med(values):
    x=sorted(values); n=len(x)
    return x[n//2] if n%2 else (x[n//2-1]+x[n//2])/2


def dec(value): return D(str(value))
def gap(a,b): return min(abs(a-b),D(1440)-abs(a-b))
def pen(a): return D(100)*min(D(3),max(D(0),a))/D(3)


def production(data,days=90):
    engine=AnalyticsEngine(data,as_of=mid(START+timedelta(days=days),data.user.timezone)+timedelta(hours=2))
    cutoff=mid(date(2026,8,5),data.user.timezone)
    engine.configure_streams(cutoff)
    for feature in FEATURES:
        b=build_baseline(engine.view,feature,engine.streams[feature],cutoff,snapshot_id=engine.snapshot_id)
        engine.book.approve(b,decision_at=cutoff+timedelta(minutes=5),effective_at=cutoff+timedelta(minutes=5),
                            actor='synthetic-independent-audit-config',reason='Fixed fictional activation; no replacement')
    return engine


def raw_oracle(raw):
    z=raw['user']['timezone']; zone=ZoneInfo(z)
    groups=defaultdict(list); raw_presence=defaultdict(set)
    for r in raw['health_metrics']:
        f=r['metric_type']
        if f not in ('hrv_sdnn','resting_heart_rate','steps'): continue
        stamp=datetime.fromisoformat(r['interval_start'] or r['measured_at'])
        day=stamp.astimezone(zone).date()
        raw_presence[f].add(day)
        if r['value'] is not None and r['data_quality'] in ('complete','partial'):
            groups[(f,day)].append((dec(r['value']),D(1) if r['data_quality']=='complete' else D('.75')))
    daily={}
    for (f,day),items in groups.items():
        daily[(f,day)]=(med([v for v,q in items]),sum(q for v,q in items)/len(items))
    by_sleep=defaultdict(list)
    for r in raw['sleep_sessions']:
        if r['data_quality'] in ('complete','partial'):
            by_sleep[datetime.fromisoformat(r['end_time']).astimezone(zone).date()].append(r)
    for day,items in by_sleep.items():
        r=sorted(items,key=lambda x:(-x['time_in_bed_minutes'],x['start_time'],x['sleep_session_id']))[0]
        a,b=datetime.fromisoformat(r['start_time']),datetime.fromisoformat(r['end_time'])
        clock=(a+(b-a)/2).astimezone(zone)
        theta=D(clock.hour*60+clock.minute)+D(clock.second)/60+D(clock.microsecond)/D(60000000)
        daily[('sleep_timing',day)]=(theta,D(1))
        if r['total_sleep_minutes'] is not None:
            daily[('sleep_duration',day)]=(dec(r['total_sleep_minutes']),D(1) if r['awake_minutes'] is not None else D('.75'))
    cutoff=mid(date(2026,8,5),z); left=cutoff-timedelta(days=28)
    dates=[START+timedelta(days=i) for i in range(90) if mid(START+timedelta(days=i),z)>=left and mid(START+timedelta(days=i+1),z)<=cutoff]
    refs={}
    for f in FEATURES:
        items=[daily[(f,day)] for day in dates if (f,day) in daily]
        values=[v for v,q in items]
        assert len(values)>=21
        theta=None
        if f=='sleep_timing':
            theta=min(set(values),key=lambda t:(sum(gap(v,t) for v in values),t))
            y=[gap(v,theta) for v in values]
        else:
            y=[(1+v).ln() if f=='hrv_sdnn' else v for v in values]
        center=med(y); mad=med([abs(v-center) for v in y])
        eps={'hrv_sdnn':D('.05'),'resting_heart_rate':D(1),'steps':D(500),'sleep_duration':D(15),'sleep_timing':D(15)}[f]
        refs[f]={'center':center,'mad':mad,'scale':max(K*mad,eps),'theta':theta,'n':len(items),
                 'coverage':D(len(items))/len(dates),'q':sum(q for v,q in items)/len(items),
                 'raw_median':theta if f=='sleep_timing' else med(values),
                 'raw_mad':mad if f=='sleep_timing' else med([abs(v-med(values)) for v in values])}
    def standardized(f,value):
        ref=refs[f]
        y=gap(value,ref['theta']) if f=='sleep_timing' else ((1+value).ln() if f=='hrv_sdnn' else value)
        return (y-ref['center'])/ref['scale']
    def current(name,f,day,length=1,sign=1,symmetric=False):
        b=mid(day-timedelta(days=length-1),z)
        if b<cutoff+timedelta(minutes=5): return None,D(0),'initialization'
        if b-cutoff>=timedelta(days=56): return None,D(0),'expired_baseline'
        items=[daily[(f,day-timedelta(days=i))] for i in range(length) if (f,day-timedelta(days=i)) in daily]
        if len(items)<(5 if f=='sleep_timing' else length):
            return None,D(0),{'hrv':'missing_hrv','rhr':'missing_rhr','duration':'missing_sleep','regularity':'missing_regularity','activity':'missing_steps'}[name]
        if f=='sleep_timing':
            x=med([gap(v,refs[f]['theta']) for v,q in items]); deviation=(x-refs[f]['center'])/refs[f]['scale']
        else: deviation=standardized(f,items[0][0])
        q=sum(q for v,q in items)/len(items)
        support=D('.9')*min(refs[f]['coverage']*refs[f]['q'],D(len(items))/length*q)
        if support<D('.6'): return None,support,'insufficient_support'
        adverse=abs(deviation) if symmetric else D(sign)*deviation
        return 100-pen(adverse),support,None
    def evaluate(day):
        components={
            'hrv':current('hrv','hrv_sdnn',day,sign=-1),
            'rhr':current('rhr','resting_heart_rate',day),
            'duration':current('duration','sleep_duration',day,sign=-1),
            'regularity':current('regularity','sleep_timing',day,7),
            'activity':current('activity','steps',day,symmetric=True)}
        lagstart=mid(day-timedelta(days=3),z)
        lag=[daily.get(('steps',day-timedelta(days=i))) for i in (1,2,3)]
        if lagstart<cutoff+timedelta(minutes=5): components['load']=(None,D(0),'initialization')
        elif lagstart-cutoff>=timedelta(days=56): components['load']=(None,D(0),'expired_baseline')
        elif any(v is None for v in lag): components['load']=(None,D(0),'missing_recent_activity')
        else:
            zz=sum(w*max(D(-3),min(D(3),standardized('steps',item[0]))) for w,item in zip((D('.5'),D('.3'),D('.2')),lag))
            cs=D('.9')*min(refs['steps']['coverage']*refs['steps']['q'],sum(item[1] for item in lag)/3)
            components['load']=(100-pen(zz),cs,None) if cs>=D('.6') else (None,cs,'insufficient_support')
        results={}
        for kind,weights in [('recovery',{'hrv':D('.25'),'rhr':D('.25'),'duration':D('.28'),'regularity':D('.12'),'load':D('.1')}),
                             ('vital',{'hrv':D('.2'),'rhr':D('.2'),'duration':D('.28'),'regularity':D('.12'),'activity':D('.2')})]:
            required=[n for n in weights if n!='load']
            reasons=sorted(set(components[n][2] for n in required if components[n][0] is None))
            support=sum(w*components[n][1] for n,w in weights.items() if components[n][0] is not None)
            included=sum(w for n,w in weights.items() if components[n][0] is not None)
            if support<D('.6') and not reasons: reasons.append('insufficient_total_support')
            value=None if reasons else sum(w*components[n][0] for n,w in weights.items() if components[n][0] is not None)/(included if kind=='recovery' else D(1))
            results[kind]=(value,support,reasons,components)
        return results
    return refs,evaluate


def availability_audit():
    ledger=[]; summary={}; mismatches=[]; baseline_checks=[]; max_error=0.; max_support_error=0.
    stored=json.loads((ROOT/'local-data/task004-verified/validation.json').read_text())
    for profile in ('profile_a','profile_b','profile_c'):
        root=ROOT/'test-data/synthetic'/profile
        raw={f:json.loads((root/f'{f}.json').read_text()) for f in ('user','health_metrics','sleep_sessions')}
        data=load_profile(ROOT/'test-data/synthetic',profile)
        engine=production(data)
        with localcontext() as ctx:
            ctx.prec=60
            refs,evaluate=raw_oracle(raw)
            for approval in engine.book.approvals:
                actual=approval.baseline; expected=refs[actual.feature]
                for field,key in [('center','center'),('scale','scale'),('raw_median','raw_median'),('raw_mad','raw_mad'),('count','n'),('coverage','coverage'),('quality','q')]:
                    error=abs(float(getattr(actual,field))-float(expected[key]))
                    baseline_checks.append({'profile':profile,'feature':actual.feature,'field':field,
                                            'actual':getattr(actual,field),'expected':str(expected[key]),'absolute_error':error})
                    if error>1e-9:mismatches.append([profile,'baseline',actual.feature,field,error])
            counters={kind:Counter() for kind in ('recovery','vital')}
            for i in range(90):
                day=START+timedelta(days=i); expected=evaluate(day)
                for actual in engine.calculate(day):
                    value,support,reasons,parts=expected[actual.kind]
                    archived=stored['profiles'][profile]['scores'][actual.kind]['daily'][i]
                    error=abs(actual.value-float(value)) if actual.value is not None and value is not None else None
                    support_error=abs(actual.support-float(support))
                    max_support_error=max(max_support_error,support_error)
                    if error is not None:max_error=max(max_error,error)
                    if ((actual.value is None)!=(value is None) or (error is not None and error>1e-9) or support_error>1e-9
                        or archived['value']!=actual.value or archived['reasons']!=list(actual.reasons)):
                        mismatches.append([profile,str(day),actual.kind,error,support_error])
                    reason='available' if value is not None else '+'.join(reasons)
                    counters[actual.kind][reason]+=1
                    ledger.append({'profile':profile,'date':str(day),'kind':actual.kind,'actual_status':actual.status,
                                   'actual_value':actual.value,'independent_value':str(value) if value is not None else None,
                                   'absolute_error':error,'support_error':support_error,'root_cause_group':reason,
                                   'exact_production_reasons':json.dumps(list(actual.reasons)),
                                   'component_reasons':json.dumps({c.name:c.reason for c in actual.components if c.reason}),
                                   'independent_component_reasons':json.dumps({n:p[2] for n,p in parts.items() if p[2]})})
        summary[profile]={kind:dict(counts) for kind,counts in counters.items()}
    with (OUT/'availability_540.csv').open('w',encoding='utf-8',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(ledger[0]));writer.writeheader();writer.writerows(ledger)
    result={'synthetic':True,'rows_checked':len(ledger),'mismatches':mismatches,'max_score_error':max_error,
            'max_support_error':max_support_error,'baseline_comparisons':baseline_checks,'summary':summary}
    (OUT/'independent_oracle.json').write_text(json.dumps(result,indent=2)+'\n')
    print('ORACLE',json.dumps(result),flush=True)


def benchmarks():
    rows=[]
    for days in (90,365,1000):
        t=perf_counter(); datasets=generate(days=days); gen_time=perf_counter()-t
        for name,data in datasets.items():
            t=perf_counter(); engine=production(data,days); prep=perf_counter()-t
            t=perf_counter(); available=Counter()
            for i in range(days):
                results=engine.calculate(START+timedelta(days=i))
                for result in results:
                    if result.value is not None: available[result.kind]+=1
            calc=perf_counter()-t
            t=perf_counter()
            for i in range(days):engine.review_day(START+timedelta(days=i))
            review=perf_counter()-t
            row={'days':days,'profile':name,'synthetic':True,'generation_all_three_seconds':gen_time,
                 'prepare_seconds':prep,'calculate_all_dates_seconds':calc,'review_all_dates_seconds':review,
                 'score_attempts':2*days,'available':dict(available),'candidate_count':len(engine.book.candidates),
                 'policy':'One explicit initial reference approval, no replacements; references expire normally. No SQLite writes.'}
            rows.append(row); print('BENCH',json.dumps(row),flush=True)
    (OUT/'performance.json').write_text(json.dumps(rows,indent=2)+'\n')


if __name__=='__main__':
    availability_audit();benchmarks()
