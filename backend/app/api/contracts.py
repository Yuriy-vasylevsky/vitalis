"""Public read DTOs, deliberately outside archived analytics/schema bundles."""
from datetime import date
from typing import Literal
from uuid import UUID
from pydantic import BaseModel,ConfigDict,Field,AwareDatetime,model_validator


class DTO(BaseModel):
    model_config=ConfigDict(extra='forbid',frozen=True,allow_inf_nan=False)


class ProvenanceDTO(DTO):
    source: str
    is_synthetic: Literal[True]=True
    device: str|None=None
    measurement_method: str|None=None
    measurement_band: str|None=None
    epoch: str


class ProfileDTO(DTO):
    id: UUID
    name: str
    scenario: str
    timezone: str
    units: str
    is_synthetic: Literal[True]=True
    first_date: date
    last_date: date
    provenance: str


class ProfilesDTO(DTO):
    profiles: list[ProfileDTO]
    mode: Literal['synthetic-development']='synthetic-development'


class BaselineDTO(DTO):
    id: str
    window_start: AwareDatetime
    window_end: AwareDatetime
    reference: float|None
    unit: str|None
    count: int
    mature: bool


class ComponentDTO(DTO):
    name: str
    value: float|None=Field(ge=0,le=100)
    raw_value: float|None
    unit: str|None
    reason: str|None
    support: float=Field(ge=0,le=1)
    reference: float|None
    deviation: float|None
    effective_weight: float|None
    contribution: float|None
    lost_points: float|None
    period_start: AwareDatetime|None
    period_end: AwareDatetime|None
    baseline: BaselineDTO|None
    provenance: ProvenanceDTO|None


class ScoreDTO(DTO):
    calculation_id: str
    supersedes: str|None
    kind: Literal['recovery','vital']
    target_date: date
    timezone: str
    epoch: str
    algorithm_version: str
    baseline_version: str
    observation_start: AwareDatetime
    observation_end: AwareDatetime
    calculated_at: AwareDatetime
    input_as_of: AwareDatetime
    status: Literal['available','unavailable']
    value: float|None=Field(ge=0,le=100)
    variant: Literal['full','core_only','all_components']
    reasons: list[str]
    completeness: float=Field(ge=0,le=1)
    support: float=Field(ge=0,le=1)
    support_label: str
    explanation: str
    interpretation: str
    components: list[ComponentDTO]
    is_synthetic: Literal[True]=True

    @model_validator(mode='after')
    def consistent(self):
        if (self.value is not None)!=(self.status=='available'):
            raise ValueError('Stored availability/value disagreement')
        return self


class DateEntryDTO(DTO):
    date: date
    state: Literal['recorded','no_persisted_result']
    records: list[ScoreDTO]
    selected: dict[str,str|None]
    ambiguous: list[str]
    selection_basis: str


class ScoresDTO(DTO):
    profile_id: UUID
    start_date: date
    end_date: date
    days: list[DateEntryDTO]
    next_cursor: str|None


class MeasurementDTO(DTO):
    id: str
    metric: str
    date: date
    measured_at: AwareDatetime
    value: float|None
    unit: str
    quality: str
    provenance: ProvenanceDTO
    basis: Literal['persisted_measurement']='persisted_measurement'


class SleepStagesDTO(DTO):
    rem_minutes: float|None=Field(ge=0)
    core_minutes: float|None=Field(ge=0)
    deep_minutes: float|None=Field(ge=0)


class SleepDTO(DTO):
    id: str
    date: date
    start: AwareDatetime
    end: AwareDatetime
    total_minutes: float|None
    in_bed_minutes: float|None
    awake_minutes: float|None
    stages: SleepStagesDTO
    provenance: ProvenanceDTO
    basis: Literal['persisted_session']='persisted_session'


class WorkoutDTO(DTO):
    id: str
    date: date
    start: AwareDatetime
    end: AwareDatetime
    type: str
    duration_minutes: float
    active_energy: float|None
    provenance: ProvenanceDTO
    basis: Literal['persisted_session']='persisted_session'


class SummaryDTO(DTO):
    date: date
    steps: int|None
    active_energy: float|None
    workout_minutes: float|None
    basis: Literal['persisted_fixture_summary']='persisted_fixture_summary'
    source: str


class DomainDayDTO(DTO):
    date: date
    timezone: str
    epoch: str|None
    input_as_of: AwareDatetime|None
    state: Literal['recorded','no_persisted_result']
    measurements: list[MeasurementDTO]=Field(max_length=100)
    sleep: list[SleepDTO]=Field(max_length=100)
    workouts: list[WorkoutDTO]=Field(max_length=100)
    summary: SummaryDTO|None
    components: list[ComponentDTO]
    calculation_ids: list[str]


class DomainDTO(DTO):
    profile_id: UUID
    domain: Literal['sleep','activity','heart','all']
    start_date: date
    end_date: date
    days: list[DomainDayDTO]
    next_cursor: str|None


class DashboardDTO(DTO):
    profile: ProfileDTO
    date: date
    date_basis: Literal['latest_persisted','explicit']
    scores: DateEntryDTO
    domains: DomainDayDTO


class HistoryDateDTO(DTO):
    date: date
    state: Literal['recorded','no_persisted_result']


class HistoryDTO(DTO):
    profile_id: UUID
    start_date: date
    end_date: date
    calendar: list[HistoryDateDTO]
    records: list[ScoreDTO]
    next_cursor: str|None


class ErrorDetailDTO(DTO):
    code: str
    message: str


class ErrorDTO(DTO):
    error: ErrorDetailDTO


class HealthDTO(DTO):
    status: Literal['ok']='ok'
    database_schema: Literal[2]=2
    mode: Literal['synthetic-development']='synthetic-development'
