"""Transactional, append-only local SQLite analytics evidence and replay storage."""

import hashlib
import json
import sqlite3
from collections import defaultdict
from dataclasses import asdict
from datetime import UTC, date, datetime
from pathlib import Path

from app.analytics.baseline_engine import Approval, BaselineBook
from app.analytics.data_quality import aware
from app.analytics.engine import AnalyticsEngine
from app.analytics.explanations import explain
from app.analytics.types import Baseline
from app.analytics.versioning import ALGORITHM_VERSION, PARAMETERS, canonical, fingerprint, plain, runtime_manifest
from app.services.data_integrity import IDENTIFIERS
from app.services.synthetic import ProfileDataset
from app.analytics.storage_integrity import (configure,install_v2,insert_exact,approval_record,
    IntegrityFailure,MigrationRequiredError,row_dict)
from app.analytics.historical_compatibility import compatible_archive


def restore_baseline(data):
    fields=dict(data)
    for key in ('window_start','window_end','latest_input_at'):
        fields[key]=datetime.fromisoformat(fields[key]) if fields[key] is not None else None
    fields['dates']=tuple(date.fromisoformat(d) for d in fields['dates'])
    for key in ('stream','input_ids','reasons'):
        fields[key]=tuple(fields[key])
    identity=fields.pop('baseline_id')
    if fingerprint(fields)!=identity:
        raise ValueError('Reference content hash mismatch')
    return Baseline(identity,**fields)


def book_payload(book):
    return plain({'approvals':book.approvals,'candidates':book.candidates,'events':book.events})


def restore_book(payload):
    book=BaselineBook()
    # Restore audit history without inventing fresh approvals or timestamps.
    book.approvals=tuple(Approval(restore_baseline(a['baseline']),datetime.fromisoformat(a['decision_at']),
                                 datetime.fromisoformat(a['effective_at']),a['actor'],a['reason'],tuple(a['acknowledged_signals']))
                         for a in payload['approvals'])
    book.candidates=tuple(restore_baseline(b) for b in payload['candidates'])
    book.events=tuple(payload['events'])
    return book


def code_bundle():
    app_root=Path(__file__).resolve().parents[1]
    paths=[*app_root.joinpath('analytics').glob('*.py'),*app_root.joinpath('schemas').glob('*.py'),
           app_root/'services'/'synthetic.py',app_root/'services'/'data_integrity.py',
           app_root.parent/'requirements.txt',app_root.parent/'requirements-dev.txt']
    return {p.relative_to(app_root.parent).as_posix():p.read_text(encoding='utf-8') for p in sorted(paths)}


class AnalyticsStore:
    """Caller owns the local file location. No health values are logged."""

    def __init__(self, path=':memory:', *, migrate=False):
        self.connection=sqlite3.connect(str(path))
        configure(self.connection)
        legacy=self.connection.execute("SELECT 1 FROM sqlite_master WHERE name='analytics_results'").fetchone()
        if legacy and self.connection.execute('PRAGMA user_version').fetchone()[0]!=2 and not migrate:
            self.connection.close()
            raise MigrationRequiredError('Explicit migration required; use a disposable database copy first')
        self.connection.executescript('''
        CREATE TABLE IF NOT EXISTS analytics_snapshots(
            snapshot_id TEXT PRIMARY KEY, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS analytics_members(
            snapshot_id TEXT NOT NULL REFERENCES analytics_snapshots(snapshot_id),
            entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, user_id TEXT NOT NULL,
            content TEXT NOT NULL, content_hash TEXT NOT NULL,
            PRIMARY KEY(snapshot_id,entity_type,entity_id));
        CREATE TABLE IF NOT EXISTS analytics_algorithms(
            algorithm_key TEXT PRIMARY KEY, version TEXT NOT NULL UNIQUE, manifest TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS analytics_anchors(
            anchor_id TEXT PRIMARY KEY, snapshot_id TEXT NOT NULL REFERENCES analytics_snapshots(snapshot_id), payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS analytics_approvals(
            approval_id TEXT PRIMARY KEY, anchor_id TEXT NOT NULL REFERENCES analytics_anchors(anchor_id),
            user_id TEXT NOT NULL, feature TEXT NOT NULL, stream TEXT NOT NULL, effective_at TEXT NOT NULL, payload TEXT NOT NULL,
            UNIQUE(user_id,feature,stream,effective_at));
        CREATE TABLE IF NOT EXISTS analytics_reviews(
            event_id TEXT PRIMARY KEY, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS analytics_results(
            calculation_id TEXT PRIMARY KEY, snapshot_id TEXT NOT NULL REFERENCES analytics_snapshots(snapshot_id),
            algorithm_key TEXT NOT NULL REFERENCES analytics_algorithms(algorithm_key),
            user_id TEXT NOT NULL, kind TEXT NOT NULL, target_date TEXT NOT NULL,
            algorithm_version TEXT NOT NULL, baseline_version TEXT NOT NULL,
            observation_start TEXT NOT NULL, observation_end TEXT NOT NULL, calculated_at TEXT NOT NULL,
            value REAL, support REAL NOT NULL, completeness REAL NOT NULL, status TEXT NOT NULL,
            variant TEXT NOT NULL, context TEXT NOT NULL, score TEXT NOT NULL, explanation TEXT NOT NULL,
            supersedes TEXT REFERENCES analytics_results(calculation_id));
        CREATE TABLE IF NOT EXISTS analytics_components(
            calculation_id TEXT NOT NULL REFERENCES analytics_results(calculation_id), name TEXT NOT NULL,
            anchor_id TEXT REFERENCES analytics_anchors(anchor_id), payload TEXT NOT NULL,
            PRIMARY KEY(calculation_id,name));
        CREATE TABLE IF NOT EXISTS analytics_input_links(
            calculation_id TEXT NOT NULL, component TEXT NOT NULL,
            snapshot_id TEXT NOT NULL, entity_type TEXT NOT NULL, entity_id TEXT NOT NULL, role TEXT NOT NULL,
            PRIMARY KEY(calculation_id,component,snapshot_id,entity_type,entity_id,role),
            FOREIGN KEY(calculation_id,component) REFERENCES analytics_components(calculation_id,name),
            FOREIGN KEY(snapshot_id,entity_type,entity_id) REFERENCES analytics_members(snapshot_id,entity_type,entity_id));
        CREATE TABLE IF NOT EXISTS analytics_runs(
            run_id INTEGER PRIMARY KEY, calculation_id TEXT REFERENCES analytics_results(calculation_id),
            completed_at TEXT NOT NULL, status TEXT NOT NULL);
        ''')
        for table in ('analytics_snapshots','analytics_members','analytics_algorithms','analytics_anchors','analytics_approvals',
                      'analytics_reviews','analytics_results','analytics_components','analytics_input_links','analytics_runs'):
            for action in ('UPDATE','DELETE'):
                self.connection.execute(f"CREATE TRIGGER IF NOT EXISTS immutable_{table}_{action.lower()} BEFORE {action} ON {table} BEGIN SELECT RAISE(ABORT,'immutable analytics history'); END")
        self.connection.commit()
        install_v2(self.connection)
        self.bundle=code_bundle()
        self.runtime=runtime_manifest()

    def close(self):
        self.connection.close()

    def _snapshot(self, payload):
        text=canonical(payload)
        snapshot_id=fingerprint(payload)
        existing=self.connection.execute('SELECT payload FROM analytics_snapshots WHERE snapshot_id=?',(snapshot_id,)).fetchone()
        if existing:
            if existing[0]!=text:
                raise ValueError('Snapshot content conflict')
            return snapshot_id
        self.connection.execute('INSERT INTO analytics_snapshots VALUES(?,?)',(snapshot_id,text))
        id_fields={cls.__name__:field for cls,field in IDENTIFIERS.items()}
        groups=defaultdict(list)
        for member in payload['members']:
            kind,content=member['entity_type'],member['content']
            groups[(kind,str(content[id_fields[kind]]))].append(content)
        for (kind,entity_id),variants in groups.items():
            # Preserve every raw variant in the immutable snapshot, but do not
            # expose ambiguous duplicate IDs as usable normalized input members.
            if len(variants)!=1:
                continue
            content=variants[0]
            self.connection.execute('INSERT INTO analytics_members VALUES(?,?,?,?,?,?)',
                (snapshot_id,kind,entity_id,str(content['user_id']),canonical(content),fingerprint(content)))
        return snapshot_id

    def save_snapshot(self, payload):
        with self.connection:
            return self._snapshot(payload)

    def save(self, engine: AnalyticsEngine, score, *, calculated_at=None, supersedes=None):
        try:
            return self._save(engine,score,calculated_at=calculated_at,supersedes=supersedes)
        except Exception as exc:
            # Separate failure audit after the calculation transaction rolled back.
            # Store only an exception class, never an exception message or health payload.
            with self.connection:
                self.connection.execute('INSERT INTO analytics_runs(calculation_id,completed_at,status) VALUES(NULL,?,?)',
                                        (plain(datetime.now(UTC)),f'failed:{type(exc).__name__}'))
            raise

    def _save(self, engine: AnalyticsEngine, score, *, calculated_at=None, supersedes=None):
        configure(self.connection)
        calculated_at=aware(calculated_at or datetime.now(UTC))
        if calculated_at<engine.as_of:
            raise ValueError('Calculation timestamp cannot predate its as_of')
        if score.user_id!=engine.view.user_id:
            raise ValueError('Cross-user result')
        if fingerprint(engine.snapshot)!=engine.snapshot_id:
            raise ValueError('Input snapshot was mutated')
        expected=next(s for s in engine.calculate(score.day,algorithm_version=score.algorithm_version) if s.kind==score.kind)
        if canonical(expected)!=canonical(score):
            raise ValueError('Result does not match deterministic calculation')
        context=plain({'as_of':engine.as_of,'timezone':engine.view.timezone,'epoch':engine.view.epoch,
                       'streams':engine.streams,'book':book_payload(engine.book),'snapshot_id':engine.snapshot_id,
                       'kind':score.kind,'day':score.day,'algorithm_version':score.algorithm_version})
        manifest={'version':score.algorithm_version,'parameters':PARAMETERS,'runtime':self.runtime,
                  'bundle':self.bundle,'bundle_hash':fingerprint(self.bundle)}
        algorithm_key=fingerprint(manifest)
        identity=fingerprint({'context':context,'algorithm_key':algorithm_key})
        with self.connection:
            self.connection.execute('BEGIN IMMEDIATE')
            retry=bool(self.connection.execute('SELECT 1 FROM analytics_results WHERE calculation_id=?',(identity,)).fetchone())
            if retry:
                self.replay(identity)
            snapshot_id=self._snapshot(engine.snapshot)
            existing=self.connection.execute('SELECT algorithm_key FROM analytics_algorithms WHERE version=?',(score.algorithm_version,)).fetchone()
            if existing and existing[0]!=algorithm_key:
                raise ValueError('Algorithm version already has a different parameter/code manifest')
            insert_exact(self.connection,'analytics_algorithms',(algorithm_key,score.algorithm_version,canonical(manifest)))
            for baseline in (*engine.book.candidates,*(a.baseline for a in engine.book.approvals)):
                restore_baseline(plain(baseline))
                if not self.connection.execute('SELECT 1 FROM analytics_snapshots WHERE snapshot_id=?',(baseline.snapshot_id,)).fetchone():
                    raise ValueError('Reference input snapshot must be saved first')
                insert_exact(self.connection,'analytics_anchors',
                             (baseline.baseline_id,baseline.snapshot_id,canonical(baseline)))
            for approval in sorted(engine.book.approvals,key=lambda a:a.decision_at):
                insert_exact(self.connection,'analytics_approval_ledger',approval_record(approval))
                cancellation=self.connection.execute('SELECT cancellation_id,cancelled_at FROM analytics_activation_cancellations WHERE approval_id=?',
                                                     (fingerprint(approval),)).fetchone()
                if (not retry and cancellation and datetime.fromisoformat(cancellation[1])<=engine.as_of
                        and not any(e['event_id']==cancellation[0] for e in engine.book.events)):
                    raise IntegrityFailure('Stale approval context omits a persisted activation cancellation')
                for event in engine.book.events:
                    if event.get('state')=='cancelled' and event.get('approval_id')==fingerprint(approval):
                        at=datetime.fromisoformat(event['at'])
                        if not approval.decision_at<=at<approval.effective_at:
                            raise IntegrityFailure('Invalid activation cancellation chronology')
                        insert_exact(self.connection,'analytics_activation_cancellations',
                            (event['event_id'],fingerprint(approval),event['actor'],event['reason'],plain(at),canonical(event)))
            for event in engine.book.events:
                if fingerprint({k:v for k,v in event.items() if k!='event_id'})!=event['event_id']:
                    raise ValueError('Review event content hash mismatch')
                insert_exact(self.connection,'analytics_reviews',(event['event_id'],canonical(event)))
            if supersedes:
                old=self.connection.execute('SELECT user_id,kind,target_date,context FROM analytics_results WHERE calculation_id=?',(supersedes,)).fetchone()
                if not old or old[:3]!=(score.user_id,score.kind,score.day.isoformat()) or json.loads(old[3])['epoch']!=engine.view.epoch:
                    raise ValueError('Revision must refer to the same user/kind/date/epoch')
            from app.analytics.data_quality import midnight
            from datetime import timedelta
            values=(identity,snapshot_id,algorithm_key,score.user_id,score.kind,score.day.isoformat(),score.algorithm_version,
                 fingerprint(sorted(c.baseline_id for c in score.components if c.baseline_id)),
                 plain(min((c.period_start for c in score.components if c.period_start),default=midnight(score.day,engine.view.timezone))),
                 plain(max((c.period_end for c in score.components if c.period_end),default=midnight(score.day+timedelta(days=1),engine.view.timezone))),
                 plain(calculated_at),score.value,score.support,score.completeness,score.status,score.variant,
                 canonical(context),canonical(score),canonical(explain(score)),supersedes)
            old=self.connection.execute('SELECT calculated_at,supersedes FROM analytics_results WHERE calculation_id=?',(identity,)).fetchone()
            if old:
                values=(*values[:10],old[0],*values[11:19],old[1])
            insert_exact(self.connection,'analytics_results',values)
            for component in score.components:
                reference=next((a.baseline for a in engine.book.approvals if a.baseline.baseline_id==component.baseline_id),None)
                if component.baseline_id:
                    if reference is None or not component.period_start:
                        raise ValueError('Component references an unapproved anchor')
                    selected,_=engine.book.select(engine.view,reference.feature,reference.stream,component.period_start)
                    if selected is None or selected.baseline_id!=reference.baseline_id:
                        raise ValueError('Component anchor is not admissible for its evaluation block')
                insert_exact(self.connection,'analytics_components',
                             (identity,component.name,component.baseline_id,canonical(component)))
                if reference:
                    eligible=[a for a in engine.book.approvals if a.baseline.baseline_id==reference.baseline_id
                              and a.effective_at<=component.period_start and not engine.book.is_cancelled(a,component.period_start)]
                    selected=max(eligible,key=lambda a:a.effective_at)
                    insert_exact(self.connection,'analytics_component_approvals',(identity,component.name,fingerprint(selected)))
                for role,snap,ids in [('current',snapshot_id,component.input_ids),
                                     ('baseline',reference.snapshot_id,reference.input_ids) if reference else ('baseline',snapshot_id,())]:
                    for input_id in ids:
                        matches=self.connection.execute('SELECT entity_type,user_id FROM analytics_members WHERE snapshot_id=? AND entity_id=?',(snap,input_id)).fetchall()
                        if len(matches)!=1 or matches[0][1]!=score.user_id:
                            raise ValueError('Missing or cross-user snapshot input reference')
                        insert_exact(self.connection,'analytics_input_links',
                                     (identity,component.name,snap,matches[0][0],input_id,role))
            self.connection.execute('INSERT INTO analytics_runs(calculation_id,completed_at,status) VALUES(?,?,?)',(identity,plain(calculated_at),'completed'))
        return identity

    def replay(self, calculation_id):
        if not self.connection.execute('SELECT 1 FROM analytics_results WHERE calculation_id=?',(calculation_id,)).fetchone():
            raise KeyError(calculation_id)
        try:
            return self._replay(calculation_id)
        except IntegrityFailure:
            raise
        except (ValueError,KeyError,TypeError,IndexError) as exc:
            raise IntegrityFailure(f'Historical integrity failure: {exc}') from exc

    def _replay(self, calculation_id):
        row=self.connection.execute('''SELECT r.context,s.payload,r.explanation,a.manifest FROM analytics_results r
                                    JOIN analytics_snapshots s USING(snapshot_id) JOIN analytics_algorithms a USING(algorithm_key)
                                    WHERE r.calculation_id=?''',(calculation_id,)).fetchone()
        if not row:
            raise KeyError(calculation_id)
        context,payload,explanation,manifest=map(json.loads,row)
        if (manifest['bundle_hash']!=fingerprint(manifest['bundle']) or
            (manifest['bundle_hash']!=fingerprint(self.bundle) and not compatible_archive(manifest['version'],manifest['bundle_hash'])) or
            manifest['runtime']!=self.runtime or manifest['parameters']!=plain(PARAMETERS)):
            raise ValueError('Historical replay requires the archived algorithm/runtime; refusing current-code substitution')
        groups={'UserProfile':'user','HealthMetric':'health_metrics','SleepSession':'sleep_sessions',
                'WorkoutSession':'workouts','DailySummary':'daily_summaries','LifestyleLog':'lifestyle_logs'}
        data={key:[] for key in groups.values()}
        for member in payload['members']:
            key=groups[member['entity_type']]
            if key=='user':
                data[key]=member['content']
            else:
                data[key].append(member['content'])
        engine=AnalyticsEngine(ProfileDataset.model_validate(data),as_of=datetime.fromisoformat(context['as_of']),
                               book=restore_book(context['book']),streams=context['streams'],epoch=context['epoch'])
        if engine.snapshot_id!=context['snapshot_id']:
            raise ValueError('Snapshot reconstruction mismatch')
        result=next(s for s in engine.calculate(date.fromisoformat(context['day']),algorithm_version=context['algorithm_version']) if s.kind==context['kind'])
        if canonical(explain(result))!=canonical(explanation):
            raise IntegrityFailure('Historical calculation integrity mismatch')
        from app.analytics.replay_integrity import verify
        verify(self.connection,calculation_id,engine,result,context,manifest)
        return result
