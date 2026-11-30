"""Pure suitability/selection functions and a readonly source boundary."""
from collections import Counter,defaultdict
from contextlib import contextmanager
from datetime import date,datetime,timedelta,timezone
from decimal import Decimal,InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import unicodedata
from .policies import VERSION,USE,POLICIES,SLEEP,metric_for

def canonical(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def identity(obj):return hashlib.sha256(canonical(obj).encode()).hexdigest()
def digest(path):
    result=hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda:source.read(1024*1024),b''):result.update(block)
    return result.hexdigest()

@contextmanager
def readonly(path):
    c=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    try:
        c.execute('PRAGMA foreign_keys=ON');c.execute('PRAGMA query_only=ON');c.execute('PRAGMA busy_timeout=5000');c.execute('BEGIN')
        yield c
    finally:c.rollback();c.close()

def time_value(text):
    try:
        value=datetime.fromisoformat(text.replace('Z','+00:00'))
        return value if value.utcoffset() is not None else None
    except (ValueError,AttributeError,TypeError):return None

def number_key(value):
    """Canonical decimal spelling without context rounding or unit conversion."""
    sign,digits,exponent=value.as_tuple();digits=list(digits)
    if not any(digits):return '0'
    while len(digits)>1 and digits[-1]==0:digits.pop();exponent+=1
    return Decimal((sign,tuple(digits),exponent)).to_eng_string()

def source_evidence(stream):
    """Descriptors and names are claims; inherited family labels never govern this."""
    device=stream['device_original'];source=unicodedata.normalize('NFKC',stream['source_name']).casefold()
    claims={}
    for field in ('name','manufacturer','model','hardware','software','localIdentifier','UDID'):
        match=re.search(r'(?:[,<]\s*|^)' + re.escape(field)+r':\s*(.*?)(?=,\s*[A-Za-z][A-Za-z0-9_]*\s*:|>|$)',device,re.I)
        if match:claims[field]=match.group(1).strip()
    device_text=unicodedata.normalize('NFKC',device).casefold()
    descriptor_watch='watch' in device_text;descriptor_phone='iphone' in device_text
    source_watch='watch' in source;source_phone='iphone' in source
    contradictions=[]
    if source_phone and descriptor_watch:contradictions.append('source_label_phone_descriptor_watch')
    if source_watch and descriptor_phone:contradictions.append('source_label_watch_descriptor_phone')
    return {'identity_verified':False,'inherited_family_used_for_identity':False,'descriptor_present':bool(device),
      'descriptor_claims':claims,'source_name_claims_watch':source_watch,'source_name_claims_phone':source_phone,
      'descriptor_claims_watch':descriptor_watch,'descriptor_claims_phone':descriptor_phone,'contradictions':contradictions,
      'descriptor_resemblance_hash':identity(re.sub(r'0x[0-9a-f]+','<opaque-address>',device,flags=re.I)),
      'interpretation':'unverified original source/descriptor evidence; resemblance never merges streams'}

def evaluate(row,stream,evidence):
    metric=metric_for(row['metric_type'])
    result={'record_id':row['record_id'],'stream_id':row['stream_id'],'metric':metric,'category':None,'issues':[],
      'day':row['end_local_date'] if metric=='sleep' else row['start_local_date'],
      'start':time_value(row['start_original']),'end':time_value(row['end_original']),
      'exact_hash':row['exact_hash'],'candidate_hash':row['candidate_hash'],'unit':row['unit_original'],
      'value_key':row['value_original'],'sleep_category':None,'ordinal':row['ordinal']}
    if metric is None:
        result['issues']=[{'code':'outside_metric_specific_policy_scope','level':'information'}]
        return result
    result['category']='A'
    def issue(code,level='review'):
        result['issues'].append({'code':code,'level':level})
    if metric=='ambiguous_hrv':issue('ambiguous_hrv_statistic','exclude');return finalize(result)
    policy=POLICIES[metric]
    if metric.startswith('hrv'):issue('rr_measurement_protocol_not_verified')
    if not stream['source_name']:issue('missing_original_source_name','technical')
    if not evidence['descriptor_present']:issue('device_descriptor_missing')
    if evidence['contradictions']:issue('source_descriptor_claims_conflict')
    if not stream['source_version']:issue('source_version_missing')
    if row['duplicate_group_id']:issue('exact_duplicate_occurrence_preserved')
    start,end=result['start'],result['end']
    if start is None or end is None:issue('missing_malformed_or_offsetless_timestamp','technical')
    else:
        duration=(end-start).total_seconds();result['duration']=duration
        if duration<0:issue('end_before_start','technical')
        elif duration>policy['duration_review_seconds']:issue('long_interval_context_review')
        if row['start_utc']!=start.astimezone(timezone.utc).isoformat(timespec='microseconds') or row['end_utc']!=end.astimezone(timezone.utc).isoformat(timespec='microseconds'):
            issue('stored_timestamp_projection_disagrees','technical')
        if start.utcoffset()!=end.utcoffset():issue('offset_transition_preserved','information')
        if metric in ('steps','active_energy') and start.date()!=end.date():issue('cross_local_date_increment_allocation_unapproved')
        if metric in ('steps','active_energy') and duration==0:issue('point_increment_interval_context_unknown')
        if metric.startswith('hrv') and duration==0:issue('underlying_rr_protocol_window_unverified')
        if metric=='sleep' and duration==0:issue('empty_sleep_interval','technical')
    if metric=='sleep':
        result['sleep_category']=SLEEP.get(row['value_original'])
        if result['sleep_category'] is None:issue('unknown_or_missing_sleep_category','exclude')
        if row['unit_original']:issue('unexpected_sleep_category_unit')
        if result['sleep_category'] in ('in_bed','awake'):issue('not_asleep_category_for_specified_use','exclude')
    else:
        if not row['unit_original']:issue('missing_quantity_unit','technical')
        elif row['unit_original'] not in policy['units']:issue('unit_mapping_not_approved_for_use','exclude')
        try:
            value=Decimal(row['value_original'])
            if not value.is_finite():raise InvalidOperation
            result['value_key']=number_key(value)
            if value<0:issue('negative_quantity_for_nonnegative_metric','technical')
            elif value==0 and metric in ('heart_rate','resting_heart_rate','respiratory_rate','vo2_max'):issue('nonpositive_rate_not_suitable_for_use','exclude')
            if row['unit_original'] in policy['units'] and 'review_range' in policy and not (Decimal(policy['review_range'][0])<=value<=Decimal(policy['review_range'][1])):
                issue('physiological_value_context_review')
            if metric=='steps' and value!=value.to_integral_value():issue('fractional_count_context_review')
            if metric=='steps' and result.get('duration',0)>0 and value>Decimal(str(result['duration']))*5:issue('high_increment_rate_context_review')
            if metric=='active_energy' and row['unit_original']=='kcal' and result.get('duration',0)>0 and value>Decimal(str(result['duration']))*40/60:issue('high_energy_rate_context_review')
        except (InvalidOperation,ValueError,TypeError):issue('missing_or_nonfinite_numeric_value','technical')
        if metric=='hrv_rmssd' and row['metric_type']!=policy['type']:issue('custom_rmssd_identifier_protocol_unverified')
    if row.get('raw_payload_json'):
        raw=json.loads(row['raw_payload_json'])
        for child in raw.get('children',[]):
            attrs=child.get('attributes',{})
            if attrs.get('key','').casefold() in ('hkwasuserentered','hkmetadatakeywasuserentered') and str(attrs.get('value','')).casefold() in ('1','true','yes'):
                issue('user_entered_context_review')
    return finalize(result)

def finalize(result):
    if result['category'] is not None:
        levels={item['level'] for item in result['issues']}
        result['category']='C' if levels & {'technical','exclude'} else 'B' if 'review' in levels else 'A'
    return result

def mark(records,code,level='review'):
    for record in records:
        if record['category'] is not None and not any(issue['code']==code for issue in record['issues']):
            record['issues'].append({'code':code,'level':level});finalize(record)

def connected_overlaps(records):
    """Positive interval connected components; endpoints touching are not overlap."""
    ordered=sorted((r for r in records if r['start'] is not None and r['end'] is not None and r['end']>r['start']),key=lambda r:(r['start'],r['end'],r['record_id']))
    group=[];boundary=None
    for record in ordered:
        if boundary is None or record['start']>=boundary:
            if len(group)>1:yield group
            group=[record];boundary=record['end']
        else:group.append(record);boundary=max(boundary,record['end'])
    if len(group)>1:yield group

def find_groups(records,aggregate_rows,native_rows):
    groups=[];buckets=defaultdict(list)
    def add(kind,members,detail=None):
        ids=sorted({r['record_id'] for r in members})
        groups.append({'id':identity([kind,ids]),'kind':kind,'record_ids':ids,'detail':detail or {}})
    for record in records:
        buckets[('exact',record['exact_hash'])].append(record)
        buckets[('candidate',record['stream_id'],record['candidate_hash'])].append(record)
        if record['category'] is None:continue
        if record['start'] is not None and record['end'] is not None:
            buckets[('cross_value',record['metric'],record['unit'],record['start'].astimezone(timezone.utc).isoformat(),record['end'].astimezone(timezone.utc).isoformat(),record['value_key'])].append(record)
        category=record['sleep_category'] if record['metric']=='sleep' else None
        buckets[('within',record['stream_id'],category)].append(record)
        buckets[('cross_interval',record['metric'],record['unit'])].append(record)
        if record['metric']=='sleep' and category in ('core','deep','rem','awake'):
            buckets[('sleep_detail',record['stream_id'])].append(record)
        if record['metric'] in ('steps','active_energy') and record.get('duration',0)>=20*3600:
            buckets[('daily_quantity',record['metric'],record['unit'],record['day'])].append(record)
    for key,members in buckets.items():
        kind=key[0]
        if kind=='exact' and len(members)>1:add('exact_duplicate',members)
        elif kind=='candidate' and len(members)>1 and len({r['exact_hash'] for r in members})>1:
            add('candidate_duplicate',members);mark(members,'same_observation_key_requires_review')
        elif kind=='cross_value' and len({r['stream_id'] for r in members})>1:
            add('cross_stream_same_value_interval_candidate',members);mark(members,'cross_stream_coincidence_not_merge_permission','information')
        elif kind=='within':
            for group in connected_overlaps(members):add('within_stream_overlap',group);mark(group,'within_stream_interval_overlap_review')
        elif kind=='cross_interval':
            for group in connected_overlaps(members):
                if len({r['stream_id'] for r in group})>1:add('cross_stream_overlap',group)
        elif kind=='sleep_detail':
            for group in connected_overlaps(members):
                if len({r['sleep_category'] for r in group})>1:add('sleep_detailed_stage_conflict_candidate',group);mark(group,'mutually_exclusive_sleep_stages_overlap_review')
        elif kind=='daily_quantity' and len(members)>1:add('potential_daily_quantity_duplicates',members);mark(members,'long_daily_quantity_coexistence_review')
    by_id={r['record_id']:r for r in records};native_groups=defaultdict(list)
    for native in native_rows:native_groups[(native['source_name'],native['key_original'],native['value_original'])].append(native['record_id'])
    for ids in native_groups.values():
        members=[by_id[key] for key in set(ids) if key in by_id]
        if len({r['exact_hash'] for r in members})>1:add('native_identifier_multiple_payloads',members);mark(members,'native_identifier_conflict_review')
    day_groups=defaultdict(list)
    for row in aggregate_rows:day_groups[row['day']].append({'record_id':row['record_id']})
    measurements=defaultdict(list)
    for record in records:
        if record['metric'] in ('steps','active_energy'):measurements[record['day']].append(record)
    for day,members in day_groups.items():
        if len(members)>1:add('repeated_daily_summary_date',members,{'day':day})
        if measurements[day]:add('summary_and_increment_coexistence',members+measurements[day],{'day':day,'not_proof_of_duplicate':True})
    return groups

def window_support(records,start,end):
    """Counts unique payloads/dates, not independent physiological sessions."""
    members=[r for r in records if r['day'] and start<=r['day']<=end]
    usable=[r for r in members if r['category'] in ('A','B')]
    all_keys={r['exact_hash'] for r in members};usable_keys={r['exact_hash'] for r in usable};days={r['day'] for r in usable}
    length=(date.fromisoformat(end)-date.fromisoformat(start)).days+1
    coverage=len(days)/length;usable_fraction=len(usable_keys)/len(all_keys) if all_keys else 0.
    result={'raw_rows':len(members),'distinct_payloads':len(all_keys),'usable_distinct_payloads':len(usable_keys),'usable_local_dates':len(days),'window_days':length,'calendar_coverage':coverage,'usable_payload_fraction':usable_fraction,'support_index':coverage*usable_fraction,'categories':dict(Counter(r['category'] for r in members)), 'a_local_dates':len({r['day'] for r in members if r['category']=='A'}),'undated_rows_not_assignable_to_window':sum(not r['day'] for r in records),'interpretation':'uncalibrated operational support; not probability, clinical reliability, independence or expected wear adherence'}
    if any(r['metric']=='sleep' for r in records):
        result['sleep_categories_observed']=sorted({r['sleep_category'] for r in members if r['sleep_category']})
        result['detailed_stage_dates']={category:len({r['day'] for r in usable if r['sleep_category']==category}) for category in ('core','deep','rem')}
        result['detailed_stages_not_observed']=[category for category,count in result['detailed_stage_dates'].items() if not count]
        result['sleep_completeness_verified']=False
    return result

def source_decisions(records,streams,end_date,windows,selections=None):
    decisions=[];selections=selections or {};by_metric=defaultdict(lambda:defaultdict(list))
    for record in records:
        if record['metric'] in POLICIES:by_metric[record['metric']][record['stream_id']].append(record)
    for metric in selections:
        if metric not in POLICIES or selections[metric] not in by_metric[metric]:raise ValueError('Unknown explicit metric/stream selection')
    for metric in POLICIES:
        for days in windows:
            start=(date.fromisoformat(end_date)-timedelta(days=days-1)).isoformat();candidates=[]
            for stream_id,members in by_metric[metric].items():
                support=window_support(members,start,end_date)
                candidates.append({'stream_id':stream_id,'support':support,'reason':'no_usable_observations_in_window' if not support['usable_distinct_payloads'] else 'eligible_for_owner_review'})
            ranked=sorted((c for c in candidates if c['support']['usable_distinct_payloads']),key=lambda c:(-c['support']['usable_local_dates'],-c['support']['a_local_dates'],-c['support']['usable_payload_fraction'],c['stream_id']))
            recommended=ranked[0]['stream_id'] if ranked else None
            explicit=selections.get(metric)
            chosen=explicit if explicit and any(c['stream_id']==explicit for c in ranked) else None
            basis=explicit if explicit else recommended
            for candidate in candidates:
                candidate['decision']='selected_explicitly_for_derived_inspection' if candidate['stream_id']==chosen else 'recommended_not_activated' if candidate['stream_id']==recommended else 'not_selected'
                if candidate['support']['usable_distinct_payloads'] and candidate['stream_id']!=recommended:candidate['reason']='lower_calendar_coverage_then_A_date_coverage_then_usable_fraction_then_stable_id_tie_break'
                if candidate['stream_id']==chosen:candidate['reason']='explicit_stream_selected_for_derived_inspection'
                if explicit and candidate['stream_id']==explicit and chosen is None:candidate['reason']='explicit_stream_has_no_usable_evidence_in_this_window'
            decisions.append({'metric':metric,'use':POLICIES[metric].get('use',USE),'start':start,'end':end_date,'window_days':days,'recommended_stream_id':recommended,'selected_stream_id':chosen,'active_profile':False,'support_basis_stream_id':basis,'support':next((c['support'] for c in candidates if c['stream_id']==basis),window_support([],start,end_date)),'candidates':candidates,'limitations':POLICIES[metric]['context']+' Sparse cadence is not automatically a collection failure.'})
    return decisions
