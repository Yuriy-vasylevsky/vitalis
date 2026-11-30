import importlib

import pytest

from app.analytics.common import penalty


@pytest.mark.parametrize('value,expected',[(-5,0),(0,0),(1,100/3),(3,100),(5,100)])
def test_penalty_mapping_arithmetic(value,expected):
    assert penalty(value)==pytest.approx(expected)


def test_package_import_has_no_sqlite_side_effect(monkeypatch):
    import sqlite3
    import app.analytics
    def forbidden(*args,**kwargs):
        raise AssertionError('Import must not open a database')
    monkeypatch.setattr(sqlite3,'connect',forbidden)
    importlib.reload(app.analytics)
