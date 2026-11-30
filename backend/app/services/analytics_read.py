"""Bounded, operation-scoped persisted reads. Never calculate, save or migrate."""
import base64
from collections import defaultdict
from contextlib import contextmanager
from datetime import date,datetime,timedelta
import json
import os
import re
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo

from app.api.contracts import (ProfileDTO,ProfilesDTO,ScoreDTO,ComponentDTO,BaselineDTO,ProvenanceDTO,
    DateEntryDTO,ScoresDTO,DomainDTO,DomainDayDTO,MeasurementDTO,SleepDTO,SleepStagesDTO,WorkoutDTO,SummaryDTO,DashboardDTO,HistoryDTO,HistoryDateDTO)
from app.analytics.versioning import fingerprint,canonical

SCENARIOS={
    '15fa6e91-a130-5af0-bd59-eb68577ec0ba':('Profile A','Stable Routine'),
    '4ebce25b-12a5-5c5e-b38d-c49ebe2c90fd':('Profile B','Sleep Disruption'),
    '934b263a-b9fa-53ff-90e6-5fb490d926dd':('Profile C','High Activity'),
}
FEATURES={'hrv':'hrv_sdnn','rhr':'resting_heart_rate','duration':'sleep_duration','regularity':'sleep_timing','activity':'steps','load':'steps'}


class ReadError(Exception):
    def __init__(self,status,code,message):self.status,self.code,self.message=status,code,message


def require(condition):
    if not condition:raise ReadError(500,'persisted_integrity_error','Збережені дані не пройшли перевірку цілісності.')


def cursor_encode(scope,key):
    return base64.urlsafe_b64encode(canonical({'scope':scope,'key':key}).encode()).decode().rstrip('=')


def cursor_decode(cursor,scope):
    if not cursor:return None
    try:
        if len(cursor)>1500:raise ValueError()
        data=json.loads(base64.b64decode(cursor+'='*((-len(cursor))%4),altchars=b'-_',validate=True))
        if set(data)!={'scope','key'} or data['scope']!=scope:raise ValueError()
        return data['key']
    except (ValueError,TypeError,KeyError):raise ReadError(422,'invalid_cursor','Некоректний курсор або інші параметри запиту.') from None


@contextmanager
def repository():
    c=None
    try:
        configured=os.environ.get('VITALIS_ANALYTICS_DB')
        if not configured or not Path(configured).is_absolute():
            raise ReadError(503,'database_unavailable','Локальну базу аналітики не налаштовано.')
        c=sqlite3.connect(Path(configured).resolve().as_uri()+'?mode=ro',uri=True)
        c.row_factory=sqlite3.Row
        for pragma in ('foreign_keys=ON','recursive_triggers=ON','busy_timeout=5000','query_only=ON'):
            c.execute('PRAGMA '+pragma)
        if c.execute('PRAGMA user_version').fetchone()[0]!=2:
            raise ReadError(503,'schema_unavailable','Потрібна перевірена база schema 2.')
        tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        required={'analytics_'+name for name in ('snapshots','members','algorithms','anchors','approvals','reviews','results','components','input_links','runs','approval_ledger','activation_cancellations','component_approvals','schema_migrations')}
        if not required.issubset(tables):raise ReadError(503,'schema_unavailable','Неповна схема аналітичної бази.')
        c.execute('BEGIN')
        yield Reader(c)
    except ReadError:raise
    except sqlite3.Error:
        raise ReadError(503,'database_unavailable','База аналітики недоступна для читання.') from None
    except (ValueError,KeyError,TypeError,IndexError):
        raise ReadError(500,'persisted_integrity_error','Збережені дані не пройшли перевірку цілісності.') from None
    finally:
        if c is not None:c.rollback();c.close()


class Reader:
    def __init__(self,connection):
        self.c=connection;self.snapshots={};self.parsed={};self.member_index={};self.algorithms={};self.verified_members={}

    def snapshot(self,identity):
        if identity not in self.snapshots:
            row=self.c.execute('SELECT payload FROM analytics_snapshots WHERE snapshot_id=?',(identity,)).fetchone()
            require(row is not None)
            data=json.loads(row[0]);require(fingerprint(data)==identity)
            self.snapshots[identity]=data['members']
            fields={'UserProfile':'user_id','HealthMetric':'metric_id','SleepSession':'sleep_session_id','WorkoutSession':'workout_id','DailySummary':'summary_id','LifestyleLog':'log_id'}
            grouped=defaultdict(list)
            for member in data['members']:
                kind=member['entity_type']
                require(kind in fields)
                grouped[(kind,str(member['content'][fields[kind]]))].append(member['content'])
            self.member_index[identity]=grouped
        return self.snapshots[identity]

    def member(self,snapshot_id,identity,user):
        key=(snapshot_id,identity,user)
        if key in self.verified_members:return self.verified_members[key]
        self.snapshot(snapshot_id)
        members=self.c.execute('SELECT * FROM analytics_members WHERE snapshot_id=? AND entity_id=?',(snapshot_id,identity)).fetchall()
        require(len(members)==1)
        member=members[0];content=json.loads(member['content'])
        require(member['user_id']==user and content['user_id']==user and member['content_hash']==fingerprint(content))
        variants=self.member_index[snapshot_id].get((member['entity_type'],identity),[])
        require(len(variants)==1 and canonical(variants[0])==member['content'])
        self.verified_members[key]=member['entity_type']
        return member['entity_type']

    def profiles(self):
        profiles=[]
        for row in self.c.execute('SELECT user_id,min(target_date) first,max(target_date) last,min(snapshot_id) snap FROM analytics_results GROUP BY user_id ORDER BY user_id'):
            if row['user_id'] not in SCENARIOS:continue
            users=[m['content'] for m in self.snapshot(row['snap']) if m['entity_type']=='UserProfile' and m['content']['user_id']==row['user_id']]
            require(len(users)==1 and users[0]['is_synthetic'] and users[0]['source']=='synthetic')
            user=users[0];name,scenario=SCENARIOS[row['user_id']]
            profiles.append(ProfileDTO(id=row['user_id'],name=name,scenario=scenario,timezone=user['timezone'],units=user['preferred_units'],first_date=row['first'],last_date=row['last'],provenance='synthetic'))
        return ProfilesDTO(profiles=profiles)

    def profile(self,identity):
        return next((p for p in self.profiles().profiles if str(p.id)==identity),None) or self.not_found()

    @staticmethod
    def not_found():raise ReadError(404,'profile_not_found','Синтетичний профіль не знайдено.')

    def range(self,profile,start,end):
        end=end or profile.last_date;start=start or end-timedelta(days=min(27,(end-date.min).days))
        if start>end or (end-start).days>=366:
            raise ReadError(422,'invalid_date_range','Потрібен діапазон від 1 до 366 локальних дат.')
        return start,end

    @staticmethod
    def provenance(stream,epoch):
        if not stream:return None
        if len(stream)==7:
            return ProvenanceDTO(source=stream[1],device=stream[2] or None,measurement_method=stream[3],measurement_band=stream[6],epoch=epoch)
        return ProvenanceDTO(source=stream[1],epoch=epoch)

    def score(self,row):
        if row['calculation_id'] in self.parsed:return self.parsed[row['calculation_id']]
        score,context,explanation=map(json.loads,(row['score'],row['context'],row['explanation']))
        if row['algorithm_key'] not in self.algorithms:
            manifest_row=self.c.execute('SELECT manifest,version FROM analytics_algorithms WHERE algorithm_key=?',(row['algorithm_key'],)).fetchone()
            require(manifest_row is not None)
            manifest=json.loads(manifest_row['manifest'])
            require(fingerprint(manifest)==row['algorithm_key'] and manifest['bundle_hash']==fingerprint(manifest['bundle']) and manifest['version']==manifest_row['version'])
            self.algorithms[row['algorithm_key']]=manifest_row['version']
        require(self.algorithms[row['algorithm_key']]==row['algorithm_version'])
        require(row['snapshot_id']==context['snapshot_id'])
        require(row['calculation_id']==fingerprint({'context':context,'algorithm_key':row['algorithm_key']}))
        for field,key in [('user_id','user_id'),('kind','kind'),('target_date','day'),('algorithm_version','algorithm_version'),('value','value'),('support','support'),('completeness','completeness'),('variant','variant')]:
            require(row[field]==score[key])
        require(context['day']==score['day'] and context['kind']==score['kind'] and context['algorithm_version']==score['algorithm_version'])
        ancestor=row;seen={row['calculation_id']}
        while ancestor['supersedes']:
            require(ancestor['supersedes'] not in seen);seen.add(ancestor['supersedes'])
            ancestor=self.c.execute('SELECT * FROM analytics_results WHERE calculation_id=?',(ancestor['supersedes'],)).fetchone()
            require(ancestor is not None)
            parent_context=json.loads(ancestor['context'])
            require(all(ancestor[k]==row[k] for k in ('user_id','kind','target_date')) and parent_context['epoch']==context['epoch'] and parent_context['timezone']==context['timezone'])
        require(row['status']==('available' if score['value'] is not None else 'unavailable'))
        require(datetime.fromisoformat(row['calculated_at'])>=datetime.fromisoformat(context['as_of']))
        starts=[datetime.fromisoformat(x['period_start']) for x in score['components'] if x['period_start']]
        ends=[datetime.fromisoformat(x['period_end']) for x in score['components'] if x['period_end']]
        if starts:require(datetime.fromisoformat(row['observation_start'])==min(starts))
        if ends:require(datetime.fromisoformat(row['observation_end'])==max(ends))
        require(row['baseline_version']==fingerprint(sorted(x['baseline_id'] for x in score['components'] if x['baseline_id'])))
        for field,key in [('value','value'),('support','support_index'),('completeness','nominal_completeness'),('status','status'),('variant','variant'),('algorithm_version','algorithm_version')]:require(row[field]==explanation[key])
        require(score['reasons']==explanation['reasons'])
        normalized={r['name']:r for r in self.c.execute('SELECT * FROM analytics_components WHERE calculation_id=?',(row['calculation_id'],))}
        explained={x['name']:x for x in explanation['components']}
        require(set(normalized)==set(explained)=={x['name'] for x in score['components']})
        approvals={fingerprint(a):a for a in context['book']['approvals']}
        components=[];expected_links=set()
        for component in score['components']:
            name=component['name'];require(normalized[name]['payload']==canonical(component) and normalized[name]['anchor_id']==component['baseline_id'])
            require(all(explained[name][k]==v for k,v in component.items()))
            baseline=None
            links=self.c.execute('SELECT a.* FROM analytics_component_approvals ca JOIN analytics_approval_ledger a USING(approval_id) WHERE ca.calculation_id=? AND ca.component=?',(row['calculation_id'],name)).fetchall()
            if component['baseline_id']:
                require(len(links)==1 and links[0]['anchor_id']==component['baseline_id'])
                approval=approvals.get(links[0]['approval_id']);require(approval is not None and canonical(approval)==links[0]['payload'])
                b=approval['baseline'];anchor=self.c.execute('SELECT payload FROM analytics_anchors WHERE anchor_id=?',(b['baseline_id'],)).fetchone()
                require(anchor is not None and anchor[0]==canonical(b) and b['user_id']==row['user_id'])
                require(fingerprint({k:v for k,v in b.items() if k!='baseline_id'})==b['baseline_id'])
                baseline=BaselineDTO(id=b['baseline_id'],window_start=b['window_start'],window_end=b['window_end'],reference=component['reference'],unit=component['unit'],count=len(b['dates']),mature=b['mature'])
            else:require(not links)
            for role,snap,ids in [('current',row['snapshot_id'],component['input_ids']),
                ('baseline',b['snapshot_id'],b['input_ids']) if baseline else ('baseline',row['snapshot_id'],())]:
                for identity in ids:
                    entity_type=self.member(snap,identity,row['user_id'])
                    expected_links.add((name,snap,entity_type,identity,role))
            public={k:component[k] for k in ('name','value','raw_value','unit','reason','support','reference','deviation','period_start','period_end')}
            public.update({k:explained[name][k] for k in ('effective_weight','contribution','lost_points')})
            components.append(ComponentDTO(**public,baseline=baseline,provenance=self.provenance(context['streams'].get(FEATURES[name]),context['epoch'])))
        invalid=self.c.execute('''SELECT count(*) FROM analytics_input_links l LEFT JOIN analytics_members m
            ON m.snapshot_id=l.snapshot_id AND m.entity_type=l.entity_type AND m.entity_id=l.entity_id
            WHERE l.calculation_id=? AND (m.user_id IS NULL OR m.user_id!=?)''',(row['calculation_id'],row['user_id'])).fetchone()[0]
        require(invalid==0)
        require(set(tuple(r) for r in self.c.execute('SELECT component,snapshot_id,entity_type,entity_id,role FROM analytics_input_links WHERE calculation_id=?',(row['calculation_id'],)))==expected_links)
        dto=ScoreDTO(**{k:row[k] for k in ('calculation_id','supersedes','kind','algorithm_version','baseline_version','observation_start','observation_end','calculated_at','status','value','variant','completeness','support')},
            target_date=row['target_date'],timezone=context['timezone'],epoch=context['epoch'],input_as_of=context['as_of'],reasons=score['reasons'],components=components,
            support_label=explanation['support_label'],explanation=explanation['text'],interpretation=explanation['interpretation'])
        self.parsed[row['calculation_id']]=dto
        return dto

    def score_rows(self,profile,start,end):
        return self.c.execute('SELECT * FROM analytics_results WHERE user_id=? AND target_date BETWEEN ? AND ? ORDER BY target_date,kind,calculation_id',(str(profile.id),str(start),str(end))).fetchall()

    def day(self,day,rows,version=None,chosen=None):
        records=[self.score(r) for r in rows if not version or r['algorithm_version']==version]
        selected={};ambiguous=[]
        for kind in ('recovery','vital'):
            candidates=[s for s in records if s.kind==kind]
            parents={s.supersedes for s in candidates if s.supersedes}
            heads=[s for s in candidates if s.calculation_id not in parents]
            if chosen and chosen.get(kind):
                match=next((s for s in candidates if s.calculation_id==chosen[kind]),None)
                if match is None:raise ReadError(422,'invalid_selection','Обраний розрахунок не належить цьому профілю, даті та типу.')
                selected[kind]=match.calculation_id
            elif len(heads)>1:selected[kind]=None;ambiguous.append(kind)
            else:selected[kind]=heads[0].calculation_id if heads else None
        return DateEntryDTO(date=day,state='recorded' if records else 'no_persisted_result',records=records,selected=selected,ambiguous=ambiguous,selection_basis='explicit_calculation' if chosen and any(chosen.values()) else ('explicit_algorithm_version' if version else 'supersedes_chain_heads'))

    def scores(self,identity,start=None,end=None,limit=31,cursor=None,version=None,scope_kind='scores'):
        profile=self.profile(identity);start,end=self.range(profile,start,end)
        scope=fingerprint([scope_kind,identity,str(start),str(end),version])
        key=cursor_decode(cursor,scope)
        try:page_start=date.fromisoformat(key) if key is not None else start
        except (ValueError,TypeError):raise ReadError(422,'invalid_cursor','Некоректний курсор дати.') from None
        if not start<=page_start<=end:raise ReadError(422,'invalid_cursor','Курсор поза діапазоном.')
        page_end=page_start+timedelta(days=min(limit-1,(end-page_start).days));grouped=defaultdict(list)
        for row in self.score_rows(profile,page_start,page_end):grouped[date.fromisoformat(row['target_date'])].append(row)
        days=[self.day(page_start+timedelta(days=i),grouped[page_start+timedelta(days=i)],version) for i in range((page_end-page_start).days+1)]
        next_cursor=cursor_encode(scope,str(page_end+timedelta(days=1))) if page_end<end else None
        return ScoresDTO(profile_id=identity,start_date=start,end_date=end,days=days,next_cursor=next_cursor)

    def domain_day(self,profile,entry,domain):
        if entry.ambiguous:raise ReadError(409,'ambiguous_revision','Оберіть конкретну версію або розрахунок для цієї дати.')
        selected=[s for s in entry.records if s.calculation_id in entry.selected.values()]
        components={}
        # Each score retains its own mask; VITAL supplies current activity, Recovery supplies lagged load.
        for score in sorted(selected,key=lambda s:s.kind):
            for part in score.components:
                if part.name not in components or score.kind=='vital':components[part.name]=part
        if not selected:return DomainDayDTO(date=entry.date,timezone=profile.timezone,epoch=None,input_as_of=None,state=entry.state,measurements=[],sleep=[],workouts=[],summary=None,components=[],calculation_ids=[])
        rows=[self.c.execute('SELECT snapshot_id,context FROM analytics_results WHERE calculation_id=?',(s.calculation_id,)).fetchone() for s in selected]
        # A domain response cannot silently pool corrected source snapshots across independent score heads.
        if len({r['snapshot_id'] for r in rows})!=1:raise ReadError(409,'ambiguous_snapshot','Оберіть узгоджений набір збережених розрахунків.')
        context=json.loads(rows[0]['context']);zone=ZoneInfo(context['timezone']);as_of=datetime.fromisoformat(context['as_of'])
        require(all((json.loads(r['context'])['timezone'],json.loads(r['context'])['epoch'],json.loads(r['context'])['as_of'])==(context['timezone'],context['epoch'],context['as_of']) for r in rows))
        metrics=[];sleep=[];workouts=[];summary=None
        streams=context['streams'];epoch=context['epoch']
        for member in self.snapshot(rows[0]['snapshot_id']):
            item=member['content'];kind=member['entity_type']
            require(item['user_id']==str(profile.id) and item['is_synthetic'] and item['source']=='synthetic')
            if kind=='HealthMetric' and domain in ('heart','activity','all'):
                metric=item['metric_type']
                if metric not in (('hrv_sdnn','resting_heart_rate') if domain=='heart' else ('steps','active_energy') if domain=='activity' else ('hrv_sdnn','resting_heart_rate','steps','active_energy')):continue
                at=datetime.fromisoformat(item['measured_at']);local=datetime.fromisoformat(item['interval_start']).astimezone(zone).date() if item['interval_start'] else at.astimezone(zone).date()
                if local!=entry.date or at>as_of or datetime.fromisoformat(item['created_at'])>as_of:continue
                band=str(at.astimezone(zone).hour//6) if metric in ('hrv_sdnn','resting_heart_rate') else 'all'
                stream=[str(profile.id),item['source'],item['device'] or '',item['measurement_method'],item['unit'],epoch,band]
                if metric in streams and stream!=streams[metric]:continue
                metrics.append(MeasurementDTO(id=item['metric_id'],metric=metric,date=local,measured_at=at,value=item['value'],unit=item['unit'],quality=item['data_quality'],provenance=self.provenance(stream,epoch)))
            elif kind=='SleepSession' and domain in ('sleep','all'):
                end=datetime.fromisoformat(item['end_time']);local=end.astimezone(zone).date()
                if local!=entry.date or end>as_of:continue
                sleep.append(SleepDTO(id=item['sleep_session_id'],date=local,start=item['start_time'],end=end,total_minutes=item['total_sleep_minutes'],in_bed_minutes=item['time_in_bed_minutes'],awake_minutes=item['awake_minutes'],stages=SleepStagesDTO(**{k:item[k] for k in ('rem_minutes','core_minutes','deep_minutes')}),provenance=ProvenanceDTO(source=item['source'],epoch=epoch)))
            elif kind=='WorkoutSession' and domain in ('activity','all'):
                local=datetime.fromisoformat(item['start_time']).astimezone(zone).date()
                if local!=entry.date or datetime.fromisoformat(item['end_time'])>as_of:continue
                workouts.append(WorkoutDTO(id=item['workout_id'],date=local,start=item['start_time'],end=item['end_time'],type=item['workout_type'],duration_minutes=item['duration_minutes'],active_energy=item['active_energy'],provenance=ProvenanceDTO(source=item['source'],epoch=epoch)))
            elif kind=='DailySummary' and domain in ('activity','all') and item['date']==str(entry.date):
                if datetime.fromisoformat(item['generated_at'])>as_of:continue
                require(summary is None)
                summary=SummaryDTO(date=item['date'],steps=item['steps'],active_energy=item['active_energy'],workout_minutes=item['workout_duration'],source=item['source'])
        wanted={'sleep':{'duration','regularity'},'heart':{'hrv','rhr'},'activity':{'activity','load'},'all':set(FEATURES)}[domain]
        return DomainDayDTO(date=entry.date,timezone=context['timezone'],epoch=epoch,input_as_of=as_of,state=entry.state,measurements=sorted(metrics,key=lambda m:(m.measured_at,m.id)),sleep=sorted(sleep,key=lambda s:s.end),workouts=sorted(workouts,key=lambda w:w.start),summary=summary,components=[v for k,v in components.items() if k in wanted],calculation_ids=[s.calculation_id for s in selected])

    def domains(self,identity,domain,start=None,end=None,limit=31,cursor=None,version=None):
        profile=self.profile(identity);page=self.scores(identity,start,end,limit,cursor,version,scope_kind=domain)
        days=[self.domain_day(profile,entry,domain) for entry in page.days]
        return DomainDTO(profile_id=identity,domain=domain,start_date=page.start_date,end_date=page.end_date,days=days,next_cursor=page.next_cursor)

    def dashboard(self,identity,day=None,version=None,recovery_id=None,vital_id=None):
        profile=self.profile(identity);target=day or profile.last_date
        entry=self.day(target,self.score_rows(profile,target,target),version,{'recovery':recovery_id,'vital':vital_id})
        return DashboardDTO(profile=profile,date=target,date_basis='explicit' if day else 'latest_persisted',scores=entry,domains=self.domain_day(profile,entry,'all'))

    def history(self,identity,start=None,end=None,limit=30,cursor=None,version=None):
        profile=self.profile(identity);start,end=self.range(profile,start,end)
        scope=fingerprint(['history',identity,str(start),str(end),version]);key=cursor_decode(cursor,scope)
        if key is not None and (not isinstance(key,list) or len(key)!=3 or not all(isinstance(x,str) for x in key)):
            raise ReadError(422,'invalid_cursor','Некоректний курсор історії.')
        if key is not None:
            try:
                cursor_date=date.fromisoformat(key[0])
                if not start<=cursor_date<=end or key[1] not in ('recovery','vital') or not re.fullmatch('[a-f0-9]{64}',key[2]):raise ValueError()
            except ValueError:raise ReadError(422,'invalid_cursor','Некоректний курсор історії.') from None
        rows=[r for r in reversed(self.score_rows(profile,start,end)) if not version or r['algorithm_version']==version]
        present={r['target_date'] for r in rows}
        calendar=[HistoryDateDTO(date=start+timedelta(days=i),state='recorded' if str(start+timedelta(days=i)) in present else 'no_persisted_result') for i in range((end-start).days+1)]
        rows=[r for r in rows if key is None or (r['target_date'],r['kind'],r['calculation_id'])<tuple(key)]
        page=rows[:limit];next_cursor=cursor_encode(scope,[page[-1][k] for k in ('target_date','kind','calculation_id')]) if len(rows)>limit else None
        return HistoryDTO(profile_id=identity,start_date=start,end_date=end,calendar=calendar,records=[self.score(r) for r in page],next_cursor=next_cursor)
