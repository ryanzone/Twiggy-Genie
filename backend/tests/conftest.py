"""Shared fixtures. Each test gets its own throwaway SQLite database."""

import pytest
from sqlalchemy.orm import Session

from app.db import make_engine
from app.models import Base


@pytest.fixture
def engine(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    with Session(engine) as session:
        yield session
