"""Explicit local database selection; startup never creates or migrates history."""
import os
from pathlib import Path
import sqlite3
import stat

from app.analytics.storage_integrity import MigrationRequiredError,configure


class StartupReadStore:
    """Lifespan readiness handle only; no schema/writer initialization."""
    def __init__(self,path):
        self.connection=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
        try:
            configure(self.connection)
            self.connection.execute('PRAGMA query_only=ON')
        except Exception:
            self.connection.close()
            raise

    def close(self):self.connection.close()


def open_configured_store():
    configured=os.environ.get('VITALIS_ANALYTICS_DB')
    if configured is None:return None
    if not configured.strip():raise ValueError('VITALIS_ANALYTICS_DB must name an existing absolute schema-2 database path')
    path=Path(configured).expanduser()
    if not path.is_absolute() or not path.is_file():
        raise ValueError('VITALIS_ANALYTICS_DB must name an existing absolute schema-2 database path')
    # Read-only preflight precedes the writable store constructor and any DDL.
    c=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        if c.execute('PRAGMA user_version').fetchone()[0]!=2:
            raise MigrationRequiredError('Startup requires analytics schema 2; explicitly migrate a separate copy. Original history must not be migrated in place.')
        required={'analytics_'+name for name in ('snapshots','members','algorithms','anchors','approvals','reviews',
                  'results','components','input_links','runs','approval_ledger','activation_cancellations',
                  'component_approvals','schema_migrations')}
        tables={r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not required.issubset(tables):raise ValueError('Configured database is missing required analytics schema-2 tables')
    finally:c.close()
    if not path.stat().st_mode & stat.S_IWRITE:
        raise ValueError('Development startup requires a writable schema-2 working copy; do not select historical backups')
    return StartupReadStore(path)
