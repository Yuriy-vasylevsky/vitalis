"""Local synthetic evaluation CLI with explicit simulated reference approvals."""

import argparse
from collections import Counter
from datetime import UTC, date, datetime, timedelta
import json
from pathlib import Path
from statistics import mean
from time import perf_counter

from app.analytics.baseline_engine import build_baseline
from app.analytics.cardiovascular_engine import analyze_cardiovascular
from app.analytics.data_quality import midnight
from app.analytics.engine import AnalyticsEngine, FEATURES
from app.analytics.hrv_engine import analyze_hrv
from app.analytics.persistence import AnalyticsStore
from app.analytics.sleep_engine import analyze_sleep
from app.analytics.versioning import ALGORITHM_VERSION, canonical, plain
from app.services.synthetic import ProfileDataset

ROOT=Path(__file__).resolve().parents[3]


def load_profile(root: Path, name: str) -> ProfileDataset:
    return ProfileDataset.model_validate({key:json.loads((root/name/f'{key}.json').read_text(encoding='utf-8')) for key in ProfileDataset.model_fields})


def validate_profiles(output: Path, *, approved_synthetic_configuration: bool = False) -> dict:
    if not approved_synthetic_configuration:
        raise ValueError('Explicit synthetic evaluation approval configuration is required')
    if output.exists():
        raise FileExistsError('Refusing to overwrite an existing validation destination')
    output.mkdir(parents=True,exist_ok=False)
    store=AnalyticsStore(output/'analytics.sqlite')
    report={'synthetic':True,'algorithm_version':ALGORITHM_VERSION,
            'evaluation_configuration':'task004-synthetic-v1: fixed Aug 5 reference cutoff; simulated approval +5 minutes; no replacements',
            'warning':'Simulation approvals are fictional evaluation events, not historical human approvals or clinical clearance.',
            'profiles':{}}
    start_perf=perf_counter()
    try:
        for profile in ('profile_a','profile_b','profile_c'):
            profile_start=perf_counter()
            data=load_profile(ROOT/'test-data'/'synthetic',profile)
            engine=AnalyticsEngine(data,as_of=datetime(2026,10,1,tzinfo=UTC))
            cutoff=midnight(date(2026,8,5),engine.view.timezone)
            engine.configure_streams(cutoff)
            for feature in FEATURES:
                candidate=build_baseline(engine.view,feature,engine.streams[feature],cutoff,snapshot_id=engine.snapshot_id)
                engine.book.approve(candidate,decision_at=cutoff+timedelta(minutes=5),effective_at=cutoff+timedelta(minutes=5),
                                    actor='synthetic-evaluation-config',reason='Explicit simulated initial activation; not clinical validation')
            summaries={kind:[] for kind in ('recovery','vital')}
            keys=[]
            calculation_seconds=0.0
            for i in range(90):
                day=date(2026,7,1)+timedelta(days=i)
                before=perf_counter()
                results=engine.calculate(day)
                calculation_seconds+=perf_counter()-before
                for score in results:
                    key=store.save(engine,score)
                    keys.append(key)
                    summaries[score.kind].append({'date':day.isoformat(),'value':score.value,'variant':score.variant,
                                                 'support':score.support,'completeness':score.completeness,'reasons':list(score.reasons)})
                engine.review_day(day)
            # Persist the review/candidate ledger as a new explicit result-context revision, not a replacement.
            review_score=engine.calculate(date(2026,9,28))[0]
            review_key=store.save(engine,review_score,supersedes=keys[-2])
            replay_keys=(keys[0],keys[-1],review_key)
            for key in replay_keys:
                store.replay(key)
            domains={'hrv':analyze_hrv(engine.view,engine.book,engine.streams['hrv_sdnn'],date(2026,9,28)),
                     'cardiovascular':analyze_cardiovascular(engine.view,engine.book,engine.streams['resting_heart_rate'],date(2026,9,28)),
                     'sleep':analyze_sleep(engine.view,engine.book,engine.streams['sleep_duration'],date(2026,9,28))}
            metrics={}
            for kind,rows in summaries.items():
                available=[row for row in rows if row['value'] is not None]
                reasons=Counter(reason for row in rows for reason in row['reasons'])
                metrics[kind]={'total_dates':len(rows),'available':len(available),'unavailable':len(rows)-len(available),
                               'variants':dict(Counter(r['variant'] for r in available)),
                               'first_available':available[0]['date'] if available else None,
                               'mean':mean(r['value'] for r in available) if available else None,
                               'minimum':min((r['value'] for r in available),default=None),
                               'maximum':max((r['value'] for r in available),default=None),'reason_counts':dict(reasons),'daily':rows}
            report['profiles'][profile]={'scores':metrics,'domains':plain(domains),'review_events':plain(engine.book.events),
                                         'candidate_count':len(engine.book.candidates),'active_references':len(engine.book.approvals),
                                         'replayed_results':len(replay_keys),'calculation_seconds':calculation_seconds,
                                         'total_seconds_with_sqlite':perf_counter()-profile_start}
        report['elapsed_seconds']=perf_counter()-start_perf
        report['stored_calculations']=store.connection.execute('SELECT count(*) FROM analytics_results').fetchone()[0]
        report['snapshot_count']=store.connection.execute('SELECT count(*) FROM analytics_snapshots').fetchone()[0]
        report['database_bytes']=(output/'analytics.sqlite').stat().st_size
        with (output/'validation.json').open('x',encoding='utf-8',newline='\n') as stream:
            stream.write(json.dumps(plain(report),indent=2,ensure_ascii=False,allow_nan=False)+'\n')
        return report
    finally:
        store.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--approve-synthetic-config',action='store_true')
    args=parser.parse_args()
    report=validate_profiles(args.output,approved_synthetic_configuration=args.approve_synthetic_config)
    print(json.dumps({'stored_calculations':report['stored_calculations'],'elapsed_seconds':report['elapsed_seconds'],
                      'profiles':{p:{kind:values['available'] for kind,values in row['scores'].items()} for p,row in report['profiles'].items()}},indent=2))


if __name__=='__main__':
    main()
