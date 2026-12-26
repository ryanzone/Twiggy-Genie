"""Shared fixtures. Each test gets its own throwaway SQLite database."""

import os

# Set before any app import: tests must never touch the database in .env, and the
# background order simulator must not move orders while a test is looking at them.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["ORDER_STEP_SECONDS"] = "0"
os.environ["OPENROUTER_API_KEY"] = ""  # tests must never call a real model
os.environ["LLM_API_KEY"] = ""
os.environ["GROQ_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["GROQ_WHISPER_API_KEY"] = ""
os.environ["WEATHER"] = "off"  # tests must not call the weather service

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app import db
from app.db import make_engine
from app.deps import get_session
from app.main import app
from app.models import Base


# A new empty database for each test.
@pytest.fixture
def engine(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


# A session on that database.
@pytest.fixture
def session(engine):
    with Session(engine) as session:
        yield session


# A fake browser that calls our app.
@pytest.fixture
def client(engine, monkeypatch):
    # The MCP tools open their own sessions, so point them at the test database too.
    monkeypatch.setattr(db, "SessionLocal", sessionmaker(engine, expire_on_commit=False))

    def test_session():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
