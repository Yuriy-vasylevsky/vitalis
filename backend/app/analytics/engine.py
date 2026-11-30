"""Explicit synthetic-only orchestration; no baseline is activated implicitly."""

from dataclasses import replace
from datetime import date, timedelta

from app.analytics.activity_engine import activity_component, recent_activity_component
from app.analytics.aggregation import aggregate
from app.analytics.baseline_engine import BaselineBook, reference_dates
from app.analytics.cardiovascular_engine import rhr_component
from app.analytics.data_quality import aware, midnight, validate_inputs
from app.analytics.hrv_engine import hrv_component
from app.analytics.recovery_engine import recovery_score
from app.analytics.sleep_engine import duration_component, regularity_component
from app.analytics.types import Component
from app.analytics.versioning import ALGORITHM_VERSION, fingerprint, snapshot
from app.analytics.vital_score_engine import vital_score
from app.services.synthetic import ProfileDataset

FEATURES = ('hrv_sdnn','resting_heart_rate','sleep_duration','sleep_timing','steps')


class AnalyticsEngine:
    def __init__(self, dataset: ProfileDataset, *, as_of, book=None, streams=None, epoch='initial'):
        self.dataset = ProfileDataset.model_validate(dataset.model_dump())
        self.as_of = aware(as_of)
        self.book = book if book is not None else BaselineBook()
        self.streams = {k:tuple(v) for k,v in (streams or {}).items()}
        self.snapshot = snapshot(self.dataset.records())
        self.snapshot_id = fingerprint(self.snapshot)
        batch = validate_inputs(self.dataset.user, self.dataset.health_metrics, self.dataset.sleep_sessions,
                                self.dataset.workouts, as_of=self.as_of, epoch=epoch)
        self.view = replace(aggregate(batch), snapshot_id=self.snapshot_id)

    def configure_streams(self, reference_end):
        """One explicit configuration, selected by historical counts only; never a daily fallback."""
        if self.streams:
            raise ValueError('Streams already frozen; create a new explicit epoch to change them')
        dates = reference_dates(reference_end,28,self.view.timezone)
        for feature in FEATURES:
            candidates = self.view.streams(feature)
            if candidates:
                self.streams[feature] = min(candidates,key=lambda stream:(
                    -sum(o.day in dates and o.value is not None and o.reason is None for o in self.view.series(feature,stream)),stream))

    def calculate(self, day: date, *, algorithm_version=ALGORITHM_VERSION):
        functions = {'hrv':('hrv_sdnn',hrv_component),'rhr':('resting_heart_rate',rhr_component),
                     'duration':('sleep_duration',duration_component),'regularity':('sleep_timing',regularity_component),
                     'activity':('steps',activity_component),'load':('steps',recent_activity_component)}
        parts={}
        for name,(feature,function) in functions.items():
            if not self.dataset.user.is_synthetic:
                parts[name]=Component(name,None,reason='synthetic_only_release')
            elif midnight(day+timedelta(days=1),self.view.timezone)>self.as_of:
                parts[name]=Component(name,None,reason='target_day_incomplete')
            elif feature not in self.streams:
                parts[name]=Component(name,None,reason='source_not_configured')
            else:
                parts[name]=function(self.view,self.book,self.streams[feature],day)
        return (recovery_score(self.view.user_id,day,parts,algorithm_version=algorithm_version),
                vital_score(self.view.user_id,day,parts,algorithm_version=algorithm_version))

    def review_day(self, day: date):
        """Explicit review pass; proposals/signals never activate a reference."""
        end=midnight(day+timedelta(days=1),self.view.timezone)
        if end>self.as_of:
            raise ValueError('Cannot review an incomplete/future local date')
        for feature,stream in self.streams.items():
            matches=[a for a in self.book.approvals if a.baseline.feature==feature and a.baseline.stream==stream
                     and a.baseline.user_id==self.view.user_id and a.baseline.epoch==self.view.epoch
                     and a.baseline.timezone==self.view.timezone and a.effective_at<=midnight(day,self.view.timezone)
                     and not self.book.is_cancelled(a,midnight(day,self.view.timezone))]
            if matches:
                latest=max(matches,key=lambda a:(a.effective_at,a.baseline.baseline_id))
                self.book.monitor(latest.baseline,self.view.series(feature,stream),day)
            self.book.propose_due(self.view,feature,stream,end,self.snapshot_id)
