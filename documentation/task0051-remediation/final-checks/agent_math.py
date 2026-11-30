"""TASK005 audit-only reproductions. All records are explicitly fictional synthetic fixtures.

Run with C:/Projects/VITALIS/backend/.venv/Scripts/python.exe this-file.py.
No production files, original datasets or historical databases are modified.
"""

import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from uuid import uuid4

ROOT = Path('C:/Projects/VITALIS')
sys.path.insert(0, str(ROOT/'backend'))

from app.analytics.aggregation import aggregate
from app.analytics.baseline_engine import BaselineBook, build_baseline
from app.analytics.data_quality import validate_inputs
from app.analytics.types import DailyView, Observation
from app.analytics.validation import load_profile


def view_for(values):
    return DailyView('synthetic-audit-user', 'UTC', 'synthetic-audit-epoch', tuple(
        Observation('synthetic-audit-user', 'resting_heart_rate', date(2026,1,1)+timedelta(days=i),
                    value, 'bpm', ('synthetic-audit-stream',), (f'synthetic-{i}',))
        for i,value in enumerate(values)))


def recurring_review():
    view=view_for([60.]*28+[65.]*5+[60.]*2+[60.]*7+[65.]*5+[60.]*2+[60.]*30)
    end=datetime(2026,1,29,tzinfo=UTC)
    baseline=build_baseline(view,'resting_heart_rate',('synthetic-audit-stream',),end,snapshot_id='synthetic-audit-snapshot')
    book=BaselineBook()
    book.approve(baseline,decision_at=end,effective_at=end,actor='synthetic-audit-reviewer',reason='Synthetic fixture activation')
    book.monitor(baseline,view.observations,date(2026,2,4))
    original=[e['event_id'] for e in book.events if e['state']=='pending']
    for event_id in original:
        book.disposition(event_id,actor='synthetic-audit-reviewer',reason='Resolved first synthetic episode',at=datetime(2026,2,5,tzinfo=UTC))
    book.monitor(baseline,view.observations,date(2026,2,11))
    second_triggers=book.monitor(baseline,view.observations,date(2026,2,18))
    resolved={e.get('resolves') for e in book.events if e['state']=='resolved'}
    unresolved=[e['event_id'] for e in book.events if e['state']=='pending' and e['event_id'] not in resolved]
    candidate=build_baseline(view,'resting_heart_rate',baseline.stream,datetime(2026,2,19,tzinfo=UTC),snapshot_id='synthetic-audit-snapshot')
    approved_without_ack=False
    try:
        book.approve(candidate,decision_at=candidate.window_end,effective_at=candidate.window_end,
                     actor='synthetic-audit-reviewer',reason='Synthetic second-episode review without acknowledgment')
        approved_without_ack=True
    except ValueError:
        pass
    return {'initial_pending':len(original),'second_episode_triggers':second_triggers,
            'new_unresolved_events':len(unresolved),'replacement_approved_without_ack':approved_without_ack}


def scheduled_rollback():
    view=view_for([60.]*28+[65.]*70)
    book=BaselineBook()
    first=build_baseline(view,'resting_heart_rate',('synthetic-audit-stream',),datetime(2026,1,29,tzinfo=UTC),snapshot_id='synthetic-audit-snapshot')
    book.approve(first,decision_at=first.window_end,effective_at=datetime(2026,3,1,tzinfo=UTC),actor='synthetic-audit-reviewer',reason='Synthetic future activation')
    newer=build_baseline(view,first.feature,first.stream,datetime(2026,2,26,tzinfo=UTC),snapshot_id='synthetic-audit-snapshot')
    book.approve(newer,decision_at=newer.window_end,effective_at=newer.window_end,actor='synthetic-audit-reviewer',reason='Synthetic newer replacement')
    before,_=book.select(view,first.feature,first.stream,datetime(2026,2,28,tzinfo=UTC))
    after,_=book.select(view,first.feature,first.stream,datetime(2026,3,1,tzinfo=UTC))
    return {'Feb28_center':before.center,'Mar1_center':after.center,
            'Feb28_reference_end':before.window_end.isoformat(),'Mar1_reference_end':after.window_end.isoformat()}


def cross_source_quarantine():
    data=load_profile(ROOT/'test-data/synthetic','profile_a')
    original=next(m for m in data.health_metrics if m.metric_type=='hrv_sdnn' and m.value is not None)
    other1=original.model_copy(update={'metric_id':uuid4(),'device':'synthetic-other-device','value':95.})
    other2=other1.model_copy(update={'metric_id':uuid4()})
    view=aggregate(validate_inputs(data.user,[original,other1,other2],as_of=datetime(2026,10,1,tzinfo=UTC)))
    return {'valid_selected_source_value':original.value,
            'observed': [{'device':o.stream[2],'value':o.value,'reason':o.reason} for o in view.observations]}


if __name__=='__main__':
    print(json.dumps({'synthetic':True,'recurring_review':recurring_review(),
                      'scheduled_rollback':scheduled_rollback(),
                      'cross_source_quarantine':cross_source_quarantine()},indent=2))
