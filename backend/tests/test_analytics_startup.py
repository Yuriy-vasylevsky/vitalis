import asyncio
from pathlib import Path
import sqlite3
import stat

import pytest

from app.analytics.persistence import AnalyticsStore
from app.analytics.storage_integrity import MigrationRequiredError
from app.core.analytics_startup import open_configured_store
from app.main import app,health


def test_optional_database_is_explicit(monkeypatch):
    monkeypatch.delenv('VITALIS_ANALYTICS_DB',raising=False)
    assert open_configured_store() is None


@pytest.mark.parametrize('value',['','   ','relative.sqlite'])
def test_invalid_configuration_rejected(monkeypatch,value):
    monkeypatch.setenv('VITALIS_ANALYTICS_DB',value)
    with pytest.raises(ValueError,match='existing absolute'):open_configured_store()


def test_missing_database_not_created(monkeypatch,tmp_path):
    path=tmp_path/'missing.sqlite';monkeypatch.setenv('VITALIS_ANALYTICS_DB',str(path))
    with pytest.raises(ValueError):open_configured_store()
    assert not path.exists()


def test_legacy_startup_refuses_without_modification(monkeypatch,tmp_path):
    path=tmp_path/'legacy.sqlite';c=sqlite3.connect(path)
    c.execute('CREATE TABLE analytics_results(calculation_id TEXT PRIMARY KEY)');c.commit();c.close()
    before=path.read_bytes();monkeypatch.setenv('VITALIS_ANALYTICS_DB',str(path))
    with pytest.raises(MigrationRequiredError,match='separate copy'):open_configured_store()
    assert path.read_bytes()==before


def test_incomplete_schema_two_rejected(monkeypatch,tmp_path):
    path=tmp_path/'invalid.sqlite';c=sqlite3.connect(path);c.execute('PRAGMA user_version=2');c.close()
    before=path.read_bytes();monkeypatch.setenv('VITALIS_ANALYTICS_DB',str(path))
    with pytest.raises(ValueError,match='missing required'):open_configured_store()
    assert path.read_bytes()==before


def test_lifespan_schema_two_connection_and_shutdown(monkeypatch,tmp_path):
    path=tmp_path/'working.sqlite';AnalyticsStore(path).close()
    monkeypatch.setenv('VITALIS_ANALYTICS_DB',str(path))
    async def exercise():
        async with app.router.lifespan_context(app):
            store=app.state.analytics_store
            assert store.connection.execute('PRAGMA foreign_keys').fetchone()[0]==1
            assert store.connection.execute('PRAGMA recursive_triggers').fetchone()[0]==1
            assert store.connection.execute('PRAGMA busy_timeout').fetchone()[0]==5000
            assert health()=={'status':'ok'}
        with pytest.raises(sqlite3.ProgrammingError):store.connection.execute('SELECT 1')
    asyncio.run(exercise())


def test_readonly_schema_two_not_selected_for_development(monkeypatch,tmp_path):
    path=tmp_path/'readonly.sqlite';AnalyticsStore(path).close()
    path.chmod(stat.S_IREAD);monkeypatch.setenv('VITALIS_ANALYTICS_DB',str(path))
    try:
        with pytest.raises(ValueError,match='writable schema-2'):open_configured_store()
    finally:path.chmod(stat.S_IWRITE)
