"""Explicit local SQLite connection setup; no database is created at API startup."""
from os import environ
from pathlib import Path

from sqlalchemy import URL, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker


def database_path() -> Path:
    return Path(environ.get("EXPENSE_DB_PATH", str(
        Path.home() / ".expense-analyser" / "expenses.sqlite3"
    ))).expanduser().resolve()


def create_sqlite_engine(path: Path | None = None) -> Engine:
    location = (path or database_path()).expanduser().resolve()
    location.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    engine = create_engine(
        URL.create("sqlite+pysqlite", database=str(location)),
        hide_parameters=True,
        connect_args={"autocommit": False},
    )

    @event.listens_for(engine, "connect")
    def enforce_foreign_keys(connection, _record):
        # SQLite ignores this PRAGMA inside a transaction.
        previous = connection.autocommit
        connection.autocommit = True
        try:
            connection.execute("PRAGMA foreign_keys = ON")
        finally:
            connection.autocommit = previous

    return engine


def session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)
