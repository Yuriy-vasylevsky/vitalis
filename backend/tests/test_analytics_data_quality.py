from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.analytics.data_quality import completeness, is_outlier, validate_inputs

AS_OF = datetime(2026, 10, 1, tzinfo=UTC)


def test_synthetic_input_revalidation_and_duplicates(datasets):
    data = datasets['profile_a']
    bad = data.health_metrics[0].model_copy(update={'value': float('nan')})
    batch = validate_inputs(data.user, [bad], as_of=AS_OF)
    assert 'invalid_HealthMetric' in batch.issues
    first = data.health_metrics[0]
    duplicate = first.model_copy(update={'metric_id': uuid4()})
    batch = validate_inputs(data.user, [first, duplicate], as_of=AS_OF)
    assert 'duplicate_conflict' in batch.issues


def test_freshness_and_naive_time(datasets):
    data = datasets['profile_a']
    with pytest.raises(ValueError):
        validate_inputs(data.user, as_of=datetime(2026, 10, 1))
    assert not validate_inputs(data.user, data.health_metrics, as_of=datetime(2025, 1, 1, tzinfo=UTC)).metrics
    assert completeness(3, 4) == .75
    assert is_outlier(3.50001) and not is_outlier(3.5)


def test_cross_user_data_rejected(datasets):
    batch = validate_inputs(datasets['profile_a'].user, datasets['profile_b'].health_metrics[:1], as_of=AS_OF)
    assert not batch.metrics and 'profile_provenance_mismatch' in batch.issues
