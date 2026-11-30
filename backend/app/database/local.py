"""Explicit local engine factory; importing this module creates no files."""

from sqlalchemy import Engine, create_engine, event


def sqlite_engine(url: str = "sqlite+pysqlite:///:memory:") -> Engine:
    if not url.startswith("sqlite"):
        raise ValueError("Only local SQLite is supported in this phase")
    engine = create_engine(url)

    @event.listens_for(engine, "connect")
    def foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    return engine
