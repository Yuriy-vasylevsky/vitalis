import pytest

from app.services.synthetic import generate


@pytest.fixture(scope="session")
def datasets():
    return generate()


@pytest.fixture
def metric(datasets):
    return datasets["profile_a"].health_metrics[0].model_dump(mode="json")


@pytest.fixture
def sleep(datasets):
    return datasets["profile_a"].sleep_sessions[0].model_dump(mode="json")


@pytest.fixture
def workout(datasets):
    return datasets["profile_a"].workouts[0].model_dump(mode="json")
