"""Database engine and sessions. The same code runs on Postgres and SQLite."""

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app import config


def make_engine(url: str) -> Engine:
    # pool_pre_ping: a free-tier database closes idle connections; check before use.
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":
        # SQLite ignores foreign keys unless each connection turns them on.
        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

    return engine


engine = make_engine(config.DATABASE_URL)
SessionLocal: sessionmaker[Session] = sessionmaker(engine, expire_on_commit=False)
