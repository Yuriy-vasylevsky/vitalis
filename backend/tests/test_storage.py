from datetime import UTC, datetime
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, StatementError
from sqlalchemy.orm import Session

from app.database.local import sqlite_engine
from app.database.mapping import to_row
from app.models.health import Base, HealthMetricRow, UserProfileRow
from app.schemas.health import AIInsight, HealthMetric, PersonalBaseline, UserProfile
from app.services.data_integrity import validate_records
from test_schemas import baseline_data, insight_data


def test_sqlite_all_entities_and_normalized_evidence(datasets):
    data = datasets["profile_a"]
    metric = data.health_metrics[0]
    records = [data.user, metric, data.sleep_sessions[0], data.workouts[0],
               data.daily_summaries[0], data.lifestyle_logs[0],
               PersonalBaseline(**baseline_data(data.user)), AIInsight(**insight_data(data.user, metric))]
    validate_records(records)
    engine = sqlite_engine()
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(to_row(records[0]))
        session.flush()
        session.add(to_row(metric))
        session.flush()
        session.add_all(to_row(record) for record in records[2:])
        session.commit()
        for record in records:
            row_type = type(to_row(record))
            assert session.scalar(select(func.count()).select_from(row_type)) == 1
        loaded = session.scalar(select(HealthMetricRow))
        assert loaded.measured_at.tzinfo == UTC
        assert HealthMetric.model_validate(loaded) == metric
        user = session.scalar(select(UserProfileRow))
        assert UserProfile.model_validate(user) == data.user
        assert len(user.insights[0].evidence) == 1
        assert user.insights[0].evidence[0].metric_id == metric.metric_id
    engine.dispose()


def test_database_foreign_keys(datasets):
    engine = sqlite_engine()
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(to_row(datasets["profile_a"].health_metrics[0]))
        with pytest.raises(IntegrityError):
            session.commit()
    engine.dispose()


def test_database_duplicate_rejected_across_transactions(datasets):
    data = datasets["profile_a"]
    metric = data.health_metrics[0]
    engine = sqlite_engine()
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(to_row(data.user))
        session.commit()
        session.add(to_row(metric))
        session.commit()
        duplicate = HealthMetric(**(metric.model_dump() | {"metric_id": uuid4(), "value": metric.value + 1}))
        session.add(to_row(duplicate))
        with pytest.raises(IntegrityError):
            session.commit()
    engine.dispose()


def test_naive_storage_timestamp_rejected(datasets):
    engine = sqlite_engine()
    Base.metadata.create_all(engine)
    row = to_row(datasets["profile_a"].user)
    row.created_at = datetime(2026, 7, 1)
    with Session(engine) as session:
        session.add(row)
        with pytest.raises(StatementError, match="Naive"):
            session.commit()
    engine.dispose()
