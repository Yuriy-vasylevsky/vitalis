"""Reconcile every persisted result representation before returning replay."""
from datetime import datetime,timedelta
import json

from app.analytics.data_quality import midnight,aware
from app.analytics.versioning import canonical,fingerprint,plain
from app.analytics.storage_integrity import IntegrityFailure,row_dict,approval_record
from app.services.data_integrity import IDENTIFIERS


def verify(c,identity,engine,score,context,manifest):
    def require(condition,label):
        if not condition:raise IntegrityFailure('Historical integrity failure: '+label)
    row=row_dict(c.execute('SELECT * FROM analytics_results WHERE calculation_id=?',(identity,)))
    require(row is not None,'missing result')
    require(identity==fingerprint({'context':context,'algorithm_key':row['algorithm_key']}),'calculation identity')
    require(row['algorithm_key']==fingerprint(manifest),'algorithm identity')
    require(manifest['version']==score.algorithm_version,'algorithm version')
    expected={'snapshot_id':engine.snapshot_id,'user_id':score.user_id,'kind':score.kind,
              'target_date':score.day.isoformat(),'algorithm_version':score.algorithm_version,
              'baseline_version':fingerprint(sorted(x.baseline_id for x in score.components if x.baseline_id)),
              'value':score.value,'support':score.support,'completeness':score.completeness,
              'status':score.status,'variant':score.variant,'context':canonical(context),'score':canonical(score),
              'observation_start':plain(min((x.period_start for x in score.components if x.period_start),default=midnight(score.day,engine.view.timezone))),
              'observation_end':plain(max((x.period_end for x in score.components if x.period_end),default=midnight(score.day+timedelta(days=1),engine.view.timezone)))}
    for key,value in expected.items():require(row[key]==value,key)
    require(aware(datetime.fromisoformat(row['calculated_at']))>=engine.as_of,'calculation timestamp')
    snap=c.execute('SELECT payload FROM analytics_snapshots WHERE snapshot_id=?',(engine.snapshot_id,)).fetchone()
    require(snap is not None and snap[0]==canonical(engine.snapshot),'snapshot content')
    fields={cls.__name__:field for cls,field in IDENTIFIERS.items()}
    def members(snapshot_id):
        payload=json.loads(c.execute('SELECT payload FROM analytics_snapshots WHERE snapshot_id=?',(snapshot_id,)).fetchone()[0])
        require(fingerprint(payload)==snapshot_id,'input snapshot hash')
        groups={}
        for m in payload['members']:
            key=(m['entity_type'],str(m['content'][fields[m['entity_type']]]))
            groups.setdefault(key,[]).append(m['content'])
        expected={(snapshot_id,kind,key,str(v[0]['user_id']),canonical(v[0]),fingerprint(v[0]))
                  for (kind,key),v in groups.items() if len(v)==1}
        require(set(c.execute('SELECT * FROM analytics_members WHERE snapshot_id=?',(snapshot_id,)))==expected,'normalized input members')
    members(engine.snapshot_id)
    for approval in engine.book.approvals:
        actual=c.execute('SELECT * FROM analytics_approval_ledger WHERE approval_id=?',(fingerprint(approval),)).fetchone()
        require(actual==approval_record(approval),'approval context/ledger')
    for baseline in (*engine.book.candidates,*(a.baseline for a in engine.book.approvals)):
        require(c.execute('SELECT * FROM analytics_anchors WHERE anchor_id=?',(baseline.baseline_id,)).fetchone()==
                (baseline.baseline_id,baseline.snapshot_id,canonical(baseline)),'anchor content')
        members(baseline.snapshot_id)
    for event in engine.book.events:
        require(fingerprint({k:v for k,v in event.items() if k!='event_id'})==event['event_id'],'review identity')
        require(c.execute('SELECT payload FROM analytics_reviews WHERE event_id=?',(event['event_id'],)).fetchone()==(canonical(event),),'review context')
        if event.get('state')=='cancelled':
            require(c.execute('SELECT * FROM analytics_activation_cancellations WHERE cancellation_id=?',(event['event_id'],)).fetchone()==
                    (event['event_id'],event['approval_id'],event['actor'],event['reason'],plain(datetime.fromisoformat(event['at'])),canonical(event)),'cancellation context')
    require(set(c.execute('SELECT name,anchor_id,payload FROM analytics_components WHERE calculation_id=?',(identity,)))==
            {(x.name,x.baseline_id,canonical(x)) for x in score.components},'component values/identities')
    links=set();approvals=set()
    for component in score.components:
        reference=None
        if component.baseline_id:
            eligible=[a for a in engine.book.approvals if a.baseline.baseline_id==component.baseline_id and
                      a.effective_at<=component.period_start and not engine.book.is_cancelled(a,component.period_start)]
            require(bool(eligible),'component approved reference')
            selected=max(eligible,key=lambda a:a.effective_at);reference=selected.baseline
            approvals.add((identity,component.name,fingerprint(selected)))
        for role,snapshot_id,ids in [('current',engine.snapshot_id,component.input_ids),
                ('baseline',reference.snapshot_id,reference.input_ids) if reference else ('baseline',engine.snapshot_id,())]:
            for input_id in ids:
                rows=c.execute('SELECT entity_type,user_id FROM analytics_members WHERE snapshot_id=? AND entity_id=?',(snapshot_id,input_id)).fetchall()
                require(len(rows)==1 and rows[0][1]==score.user_id,'input identity/user')
                links.add((identity,component.name,snapshot_id,rows[0][0],input_id,role))
    require(set(c.execute('SELECT * FROM analytics_input_links WHERE calculation_id=?',(identity,)))==links,'input references')
    require(set(c.execute('SELECT * FROM analytics_component_approvals WHERE calculation_id=?',(identity,)))==approvals,'component approvals')
