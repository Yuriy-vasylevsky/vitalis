from datetime import UTC, date, datetime

from app.analytics.aggregation import aggregate
from app.analytics.data_quality import validate_inputs


def test_daily_totals_missing_sleep_and_no_energy_double_count(datasets):
    data = datasets['profile_a']
    view = aggregate(validate_inputs(data.user, data.health_metrics, data.sleep_sessions, data.workouts,
                                    as_of=datetime(2026, 10, 1, tzinfo=UTC)))
    energy = [o for o in view.observations if o.feature == 'active_energy' and o.day == date(2026, 7, 1)][0]
    original = next(m for m in data.health_metrics if m.metric_type == 'active_energy')
    assert energy.value == original.value
    assert any(o.feature == 'hrv_sdnn' and o.value is None for o in view.observations)
    assert any(o.feature == 'rem_minutes' and o.value is None for o in view.observations)
    assert len({o.day for o in view.observations if o.feature == 'steps'}) == 90


def test_duplicate_slice_does_not_become_average(datasets):
    data = datasets['profile_a']
    m = data.health_metrics[0]
    view = aggregate(validate_inputs(data.user, [m, m], as_of=datetime(2026, 10, 1, tzinfo=UTC)))
    assert all(o.value is None for o in view.observations)
