"""Database engine and sessions. The same code runs on Postgres and SQLite."""

# An engine holds the database connections; a session is one unit of work on them.
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app import config


# A function (not just one object) so tests can build an engine for their own database.
def make_engine(url: str) -> Engine:
    # pool_pre_ping: a free-tier database closes idle connections; check before use.
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":
        # SQLite ignores foreign keys unless each connection turns them on.
        # Run the function below every time a new connection is opened.
        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

    return engine


# The engine the running app uses.
engine = make_engine(config.DATABASE_URL)
# Call SessionLocal() to get a session. expire_on_commit=False keeps loaded
# values readable after commit(), without querying the database again.
SessionLocal: sessionmaker[Session] = sessionmaker(engine, expire_on_commit=False)
