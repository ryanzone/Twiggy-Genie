"""Database engine and sessions. The same code runs on Postgres and SQLite."""

# SQLAlchemy lets Python talk to the database.
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app import config


# Make a connection to a database.
def make_engine(url: str) -> Engine:
    # pool_pre_ping: a free-tier database closes idle connections; check before use.
    engine = create_engine(url, pool_pre_ping=True)
    if engine.dialect.name == "sqlite":
        # SQLite ignores foreign keys unless each connection turns them on.
        # Do this each time we connect.
        @event.listens_for(engine, "connect")
        def _enable_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

    return engine


# The connection the app uses.
engine = make_engine(config.DATABASE_URL)
# A session is one round of reading and saving.
SessionLocal: sessionmaker[Session] = sessionmaker(engine, expire_on_commit=False)
