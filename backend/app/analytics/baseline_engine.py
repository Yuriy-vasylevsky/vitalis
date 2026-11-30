"""Robust references, explicit approvals, expiry and retained review history."""

from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from math import expm1, isfinite, log1p
from statistics import mean, median
from zoneinfo import ZoneInfo

from app.analytics.data_quality import aware, midnight
from app.analytics.types import Baseline, DailyView, Observation
from app.analytics.versioning import PARAMETERS, fingerprint

K = 1.482602218505602
FLOORS = PARAMETERS['floors']
SPARSE = PARAMETERS['sparse_minima']


def transform(feature: str, value: float) -> float:
    return log1p(value) if feature == "hrv_sdnn" else value


def inverse(feature: str, value: float) -> float:
    return expm1(value) if feature == "hrv_sdnn" else value


def circular_distance(a: float, b: float) -> float:
    difference = abs(a - b) % 1440
    return min(difference, 1440 - difference)


def reference_dates(end: datetime, window: int, timezone: str) -> tuple[date, ...]:
    end = aware(end)
    if window not in {7, 28, 90}:
        raise ValueError("Unsupported baseline window")
    start = end - timedelta(days=window)
    first = start.astimezone(ZoneInfo(timezone)).date()
    dates = []
    for i in range(window + 3):
        day = first + timedelta(days=i)
        if midnight(day, timezone) >= start and midnight(day + timedelta(days=1), timezone) <= end:
            dates.append(day)
    return tuple(dates)


def build_baseline(view: DailyView, feature: str, stream: tuple[str, ...], end: datetime,
                   window: int = 28, *, snapshot_id: str) -> Baseline:
    end = aware(end)
    if end != midnight(end.astimezone(ZoneInfo(view.timezone)).date(), view.timezone):
        raise ValueError("Reference cutoff must be a local midnight")
    dates = reference_dates(end, window, view.timezone)
    series = view.series(feature, stream)
    usable = [o for o in series if o.value is not None and o.reason is None and o.quality > 0]
    selected = sorted((o for o in usable if o.day in dates), key=lambda o: o.day)
    if len({o.day for o in selected}) != len(selected):
        raise ValueError("Duplicate daily observations cannot initialize a reference")
    identifiers=[key for o in selected for key in o.input_ids]
    if len(identifiers)!=len(set(identifiers)):
        raise ValueError("A source observation cannot represent multiple baseline dates")
    minimum = SPARSE.get(feature, {7: 5, 28: 21, 90: 63}).get(window)
    reasons = []
    if feature not in FLOORS:
        reasons.append("protocol_undefined" if feature == "cardio_recovery" else "unsupported_feature")
    if minimum is None or len(selected) < minimum:
        reasons.append("insufficient_baseline_dates")
    center = scale = raw_median = raw_mad = theta = None
    if not reasons:
        raw = [o.value for o in selected]
        if feature == "sleep_timing":
            theta = min(set(raw), key=lambda candidate: (sum(circular_distance(x, candidate) for x in raw), candidate))
            raw_median = theta
            y = [circular_distance(x, theta) for x in raw]
            center = median(y)
            raw_mad = median(abs(x - center) for x in y)
            scale = max(K * raw_mad, FLOORS[feature])
        else:
            raw_median = median(raw)
            raw_mad = median(abs(x - raw_median) for x in raw)
            y = [transform(feature, x) for x in raw]
            center = median(y)
            scale = max(K * median(abs(x - center) for x in y), FLOORS[feature])
        if any(not isfinite(value) for value in (raw_median, raw_mad, center, scale)):
            reasons.append('nonfinite_derived_statistic')
            center=scale=raw_median=raw_mad=theta=None
    start = end - timedelta(days=window)
    mature = bool(usable) and start >= midnight(min(o.day for o in usable), view.timezone)
    data = dict(user_id=view.user_id, feature=feature, timezone=view.timezone, epoch=view.epoch,
                stream=stream, snapshot_id=snapshot_id, window_start=start, window_end=end,
                window_days=window, dates=tuple(o.day for o in selected), expected_dates=len(dates),
                input_ids=tuple(sorted({key for o in selected for key in o.input_ids})),
                raw_median=raw_median, raw_mad=raw_mad, center=center, scale=scale,
                quality=mean(o.quality for o in selected) if selected else 0.0,
                provenance=min((o.provenance for o in selected), default=0.0), mature=mature,
                theta=theta, reasons=tuple(reasons),
                latest_input_at=max((o.known_at for o in selected if o.known_at), default=None),
                observations_hash=fingerprint(selected))
    return Baseline(baseline_id=fingerprint(data), **data)


def deviation(reference: Baseline, value: float) -> float:
    if reference.center is None or reference.scale is None:
        raise ValueError("Unavailable baseline")
    y = circular_distance(value, reference.theta) if reference.theta is not None else transform(reference.feature, value)
    return (y - reference.center) / reference.scale


@dataclass(frozen=True)
class Approval:
    baseline: Baseline
    decision_at: datetime
    effective_at: datetime
    actor: str
    reason: str
    acknowledged_signals: tuple[str, ...] = ()


class BaselineBook:
    """No automatic activation. Callers must provide an explicit approval event."""

    def __init__(self):
        self.approvals: tuple[Approval, ...] = ()
        self.candidates: tuple[Baseline, ...] = ()
        self.events: tuple[dict, ...] = ()

    def is_cancelled(self, approval: Approval, at: datetime | None = None) -> bool:
        identity=fingerprint(approval)
        return any(e['state']=='cancelled' and e.get('approval_id')==identity
                   and (at is None or aware(datetime.fromisoformat(e['at']))<=aware(at)) for e in self.events)

    def cancel_activation(self, approval_id: str, *, actor: str, reason: str, at: datetime) -> str:
        at=aware(at)
        approval=next((a for a in self.approvals if fingerprint(a)==approval_id),None)
        if approval is None or not actor.strip() or not reason.strip():
            raise ValueError('Cancellation requires an existing approval, actor and reason')
        if at<approval.decision_at or at>=approval.effective_at:
            raise ValueError('Only a scheduled, not-yet-effective activation may be cancelled')
        event={'state':'cancelled','approval_id':approval_id,'baseline_id':approval.baseline.baseline_id,
               'feature':approval.baseline.feature,'actor':actor,'reason':reason,'at':at.isoformat()}
        identity=fingerprint(event)
        if any(e['event_id']==identity for e in self.events):
            return identity
        if self.is_cancelled(approval):
            raise ValueError('Activation already cancelled')
        self.events+=({**event,'event_id':identity},)
        return identity

    @staticmethod
    def validate_timeline(approvals, events=(), at: datetime | None = None) -> None:
        cancelled={e['approval_id'] for e in events if e['state']=='cancelled'
                   and (at is None or aware(datetime.fromisoformat(e['at']))<=aware(at))}
        groups={}
        for a in approvals:
            if fingerprint(a) in cancelled: continue
            b=a.baseline
            key=(b.user_id,b.feature,b.stream)
            groups.setdefault(key,[]).append(a)
        for group in groups.values():
            group=sorted(group,key=lambda a:(a.effective_at,fingerprint(a)))
            for older,newer in zip(group,group[1:]):
                if older.effective_at==newer.effective_at:
                    raise ValueError('Conflicting baseline activation')
                if older.baseline.timezone!=newer.baseline.timezone or older.baseline.epoch!=newer.baseline.epoch:
                    raise ValueError('A timezone/source change requires a new explicit epoch')
                if newer.baseline.window_end<older.baseline.window_end:
                    raise ValueError('Non-monotonic activation timeline: cancel the conflicting future schedule first')

    def approve(self, candidate: Baseline, *, decision_at: datetime, effective_at: datetime,
                actor: str, reason: str, acknowledge: tuple[str, ...] = ()) -> Approval:
        decision_at, effective_at = aware(decision_at), aware(effective_at)
        if not candidate.score_ready or not actor.strip() or not reason.strip():
            raise ValueError("Mature candidate and explicit approval metadata required")
        if effective_at < decision_at or candidate.window_end > decision_at or (candidate.latest_input_at and candidate.latest_input_at > decision_at):
            raise ValueError("Approval cannot predate its inputs or take effect retroactively")
        if effective_at-candidate.window_end >= timedelta(days=56):
            raise ValueError("Cannot activate an expired reference")
        resolved = {e.get("resolves") for e in self.events if e["state"] == "resolved"}
        pending = {e["event_id"] for e in self.events if e["state"] == "pending" and e["event_id"] not in resolved and e["feature"] == candidate.feature
                   and e["stream"] == list(candidate.stream)}
        if not pending.issubset(set(acknowledge)):
            raise ValueError("Pending reference deviations require explicit acknowledgment")
        approval = Approval(candidate, decision_at, effective_at, actor, reason, acknowledge)
        if approval in self.approvals:
            return approval
        self.validate_timeline((*self.approvals,approval),self.events,decision_at)
        self.approvals += (approval,)
        return approval

    def select(self, view: DailyView, feature: str, stream: tuple[str, ...], evaluation_start: datetime) -> tuple[Baseline | None, str | None]:
        start = aware(evaluation_start)
        matches = [a for a in self.approvals if a.baseline.user_id == view.user_id
                   and a.baseline.score_ready
                   and a.baseline.feature == feature and a.baseline.stream == stream
                   and a.baseline.epoch == view.epoch and a.baseline.timezone == view.timezone
                   and a.effective_at <= start and a.baseline.window_end <= start and not self.is_cancelled(a,start)]
        if not matches:
            return None, "approved_baseline_unavailable"
        matches.sort(key=lambda a: (a.effective_at, a.baseline.baseline_id), reverse=True)
        reference=matches[0].baseline
        if any(e.get('baseline_id')==reference.baseline_id and e['state']=='invalidated' for e in self.events):
            return None,'reference_invalidated'
        if start-reference.window_end >= timedelta(days=56):
            return None,'reference_review_required'
        current=sorted((o for o in view.series(feature,stream) if o.day in reference.dates
                        and o.value is not None and not o.reason and o.quality>0),key=lambda o:o.day)
        if fingerprint(current)!=reference.observations_hash:
            return None,'reference_inputs_changed'
        return reference,None

    def propose_due(self, view: DailyView, feature: str, stream: tuple[str, ...], end: datetime, snapshot_id: str) -> Baseline | None:
        approvals = [a for a in self.approvals if a.baseline.user_id == view.user_id and a.baseline.feature == feature and a.baseline.stream == stream and not self.is_cancelled(a,end)]
        if not approvals:
            return None
        origin = min(a.effective_at for a in approvals)
        valid = [o for o in view.series(feature, stream) if o.value is not None and o.reason is None and o.quality >= .75
                 and midnight(o.day, view.timezone) >= origin and midnight(o.day + timedelta(days=1), view.timezone) <= end]
        count = len({o.day for o in valid})
        tick = count // 7
        if tick == 0 or any(e.get("tick") == tick and e["feature"] == feature and e.get("stream") == list(stream) and e["state"] == "proposal" for e in self.events):
            return None
        candidate = build_baseline(view, feature, stream, end, snapshot_id=snapshot_id)
        self.candidates += (candidate,)
        event = {"state": "proposal", "feature": feature, "stream": list(stream), "tick": tick,
                 "baseline_id": candidate.baseline_id, "cutoff": end.isoformat(),
                 "reference_changes":self.reference_changes(candidate)}
        self.events += ({**event, "event_id": fingerprint(event)},)
        return candidate

    def reference_changes(self, candidate: Baseline) -> dict:
        matches=sorted((a for a in self.approvals if a.baseline.user_id==candidate.user_id
                        and a.baseline.feature==candidate.feature and a.baseline.stream==candidate.stream
                        and a.baseline.timezone==candidate.timezone and a.effective_at<=candidate.window_end and not self.is_cancelled(a,candidate.window_end)),
                       key=lambda a:(a.effective_at,a.baseline.baseline_id))
        if not matches:
            return {'status':'no_approved_origin'}
        def change(old):
            if old.raw_median is None or candidate.raw_median is None:
                return None
            return (circular_distance(candidate.raw_median,old.raw_median) if candidate.feature=='sleep_timing'
                    else candidate.raw_median-old.raw_median)
        return {'origin_id':matches[0].baseline.baseline_id,'active_id':matches[-1].baseline.baseline_id,
                'raw_change_from_active':change(matches[-1].baseline),'raw_change_from_origin':change(matches[0].baseline),
                'interpretation':'circular clock distance' if candidate.feature=='sleep_timing' else 'canonical-unit median difference'}

    def monitor(self, reference: Baseline, observations: tuple[Observation, ...], day: date) -> tuple[str, ...]:
        values = {}
        for observation in observations:
            if (observation.feature != reference.feature or observation.stream != reference.stream or observation.user_id != reference.user_id
                    or observation.value is None or observation.reason or observation.quality < .75
                    or midnight(observation.day, reference.timezone) < reference.window_end or observation.day > day):
                continue
            z = deviation(reference, observation.value)
            if reference.feature in {"hrv_sdnn", "sleep_duration"}:
                z = -z
            elif reference.feature == "steps":
                z = abs(z)
            elif reference.feature not in {"resting_heart_rate", "sleep_timing"}:
                continue
            values[observation.day] = z
        week = [value for d, value in values.items() if day - timedelta(days=6) <= d <= day]
        month = [value for d, value in values.items() if day - timedelta(days=27) <= d <= day]
        triggers = []
        if sum(v >= 1 for v in week) >= 5:
            triggers.append("persistent_departure")
        if len(month) >= 21 and median(month) >= .5:
            triggers.append("sustained_departure")
        resolutions={e['resolves']:e for e in self.events if e['state']=='resolved'}
        for trigger in ('persistent_departure','sustained_departure'):
            previous=[e for e in self.events if e['state']=='pending' and e.get('baseline_id')==reference.baseline_id and e.get('trigger')==trigger]
            if any(e['event_id'] not in resolutions for e in previous): continue
            latest=max(previous,key=lambda e:(e['day'],e['event_id'])) if previous else None
            armed_day=None
            if latest:
                resolved_at=aware(datetime.fromisoformat(resolutions[latest['event_id']]['at']))
                first=resolved_at.astimezone(ZoneInfo(reference.timezone)).date()+timedelta(days=1)
                for offset in range(max(0,(day-first).days+1)):
                    boundary=first+timedelta(days=offset)
                    horizon=7 if trigger=='persistent_departure' else 28
                    sample=[v for d,v in values.items() if boundary-timedelta(days=horizon-1)<=d<=boundary]
                    minimum=5 if horizon==7 else 21
                    if boundary not in values or len(sample)<minimum: continue
                    detected=sum(v>=1 for v in sample)>=5 if horizon==7 else median(sample)>=.5
                    if not detected:
                        armed_day=boundary
                        break
                if armed_day is None: continue
                arm={'state':'rearmed','rearms':latest['event_id'],'baseline_id':reference.baseline_id,
                     'feature':reference.feature,'trigger':trigger,'day':armed_day.isoformat()}
                arm_id=fingerprint(arm)
                if not any(e['event_id']==arm_id for e in self.events):self.events+=({**arm,'event_id':arm_id},)
            if trigger in triggers:
                event = {"state": "pending", "feature": reference.feature, "stream": list(reference.stream),
                         "baseline_id": reference.baseline_id, "day": day.isoformat(), "trigger": trigger}
                if latest:event.update(previous_episode=latest['event_id'],rearmed_on=armed_day.isoformat())
                self.events += ({**event, "event_id": fingerprint(event)},)
        return tuple(triggers)

    def disposition(self, event_id: str, *, actor: str, reason: str, at: datetime) -> None:
        if not actor.strip() or not reason.strip() or not any(e["event_id"] == event_id for e in self.events):
            raise ValueError("Explicit review disposition required")
        # Append-only resolution; original pending event is retained.
        event = {"state": "resolved", "resolves": event_id, "actor": actor, "reason": reason, "at": aware(at).isoformat(), "feature": "review"}
        if not any(e['event_id']==fingerprint(event) for e in self.events):self.events += ({**event, "event_id": fingerprint(event)},)

    def invalidate(self, baseline_id: str, *, actor: str, reason: str, at: datetime) -> None:
        if not actor.strip() or not reason.strip():
            raise ValueError("Invalidation requires explicit actor and reason")
        event = {"state": "invalidated", "baseline_id": baseline_id, "actor": actor, "reason": reason,
                 "at": aware(at).isoformat(), "feature": "review"}
        self.events += ({**event, "event_id": fingerprint(event)},)
