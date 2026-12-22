"""Sign up, log in, profile and the eval token, through the real HTTP routes."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.deps import get_session
from app.main import app
from app.models import AuthToken, User, utcnow

SIGNUP = {
    "email": "Ria@Example.com", "password": "correct-horse", "diet": "veg",
    "allergens": ["Peanuts"], "city": "bangalore", "budget": 500,
}


@pytest.fixture
def client(engine):
    def test_session():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_session] = test_session
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def bearer(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def signup(client, **changes) -> str:
    response = client.post("/api/auth/signup", json={**SIGNUP, **changes})
    assert response.status_code == 201, response.text
    return response.json()["token"]


def test_signup_then_profile_shows_cleaned_values(client):
    token = signup(client)

    profile = client.get("/api/profile", headers=bearer(token)).json()

    assert profile["email"] == "ria@example.com"
    assert profile["city"] == "Bengaluru"
    assert profile["allergens"] == ["peanut"]
    assert profile["address"] == "Bengaluru city centre"
    assert "password_hash" not in profile


def test_secrets_are_stored_only_as_hashes(client, session):
    token = signup(client)

    assert session.scalars(select(User)).one().password_hash != SIGNUP["password"]
    assert session.scalars(select(AuthToken)).one().token_hash != token


def test_same_email_twice_is_refused(client):
    signup(client)
    response = client.post("/api/auth/signup", json={**SIGNUP, "email": "ria@example.com"})
    assert response.status_code == 409


def test_login(client):
    signup(client)
    good = {"email": "RIA@example.com", "password": "correct-horse"}

    token = client.post("/api/auth/login", json=good).json()["token"]

    assert client.get("/api/profile", headers=bearer(token)).status_code == 200
    for bad in ({**good, "password": "wrong-password"}, {**good, "email": "no@example.com"}):
        assert client.post("/api/auth/login", json=bad).status_code == 401


@pytest.mark.parametrize("headers", [{}, bearer("made-up"), {"Authorization": "Basic abc"}])
def test_profile_needs_a_valid_token(client, headers):
    assert client.get("/api/profile", headers=headers).status_code == 401


def test_expired_token_is_refused(client, session):
    token = signup(client)
    session.scalars(select(AuthToken)).one().expires_at = utcnow() - timedelta(seconds=1)
    session.commit()

    assert client.get("/api/profile", headers=bearer(token)).status_code == 401


def test_profile_update_changes_only_what_is_sent(client):
    token = signup(client)

    response = client.patch("/api/profile", headers=bearer(token),
                            json={"city": "Mumbai", "diet": "jain"})

    body = response.json()
    assert (body["city"], body["diet"], body["budget"]) == ("Mumbai", "jain", 500)
    assert body["allergens"] == ["peanut"]
    assert body["address"] == "Mumbai city centre"
    assert round(body["lat"]) == 19


def test_budget_can_be_removed_but_diet_cannot_be_null(client):
    token = signup(client)

    cleared = client.patch("/api/profile", headers=bearer(token), json={"budget": None})
    assert cleared.json()["budget"] is None

    bad = client.patch("/api/profile", headers=bearer(token), json={"diet": None})
    assert bad.status_code == 422


@pytest.mark.parametrize("change", [
    {"diet": "vegan"}, {"city": "Atlantis"}, {"budget": 0},
    {"password": "short"}, {"email": "not-an-email"},
])
def test_bad_signup_values_are_refused(client, change):
    assert client.post("/api/auth/signup", json={**SIGNUP, **change}).status_code == 422


# The contract the hidden tests depend on.
def test_eval_token_creates_a_fresh_user_each_time(client):
    body = {"diet": "jain", "allergens": ["gluten"], "city": "Delhi", "budget": 500}

    first = client.post("/api/eval/token", json=body)
    second = client.post("/api/eval/token", json=body)

    assert first.status_code == 200
    assert set(first.json()) == {"token"}
    assert first.json()["token"] != second.json()["token"]
    profiles = [client.get("/api/profile", headers=bearer(r.json()["token"])).json()
                for r in (first, second)]
    assert profiles[0]["id"] != profiles[1]["id"]
    assert profiles[0]["diet"] == "jain"
    assert profiles[0]["allergens"] == ["gluten"]
    assert profiles[0]["budget"] == 500


def test_eval_token_works_without_allergens_or_budget(client):
    response = client.post("/api/eval/token", json={"diet": "nonveg", "city": "Pune"})
    assert response.status_code == 200
