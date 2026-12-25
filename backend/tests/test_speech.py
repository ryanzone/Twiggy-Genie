"""Recordings are checked before they are sent on; Groq itself is faked here."""

import httpx
import pytest

from app import config
from app.routers import speech


@pytest.fixture
def auth(client):
    token = client.post("/api/eval/token", json={"diet": "veg", "city": "Pune"}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def groq(monkeypatch):
    """Records what would have been sent, and answers like Groq does."""
    sent = []

    async def post(self, url, **kwargs):
        sent.append(kwargs)
        return httpx.Response(200, json={"text": " two masala dosas "}, request=httpx.Request("POST", url))

    monkeypatch.setattr(config, "WHISPER_API_KEY", "test-key")
    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    return sent


def upload(client, headers, body=b"sound", kind="audio/webm;codecs=opus", language="ta"):
    return client.post(f"/api/transcribe?language={language}", content=body,
                       headers={**headers, "Content-Type": kind})


def test_a_recording_becomes_words(client, auth, groq):
    assert upload(client, auth).json() == {"text": "two masala dosas"}
    assert groq[0]["data"]["language"] == "ta"


def test_fusion_languages_let_whisper_detect(client, auth, groq):
    upload(client, auth, language="hinglish")
    assert "language" not in groq[0]["data"]


def test_bad_uploads_are_refused_and_not_sent(client, auth, groq):
    assert upload(client, {}).status_code == 401
    assert upload(client, auth, kind="text/plain").status_code == 415
    assert upload(client, auth, body=b"").status_code == 422
    assert upload(client, auth, body=b"x" * (speech.MAX_BYTES + 1)).status_code == 413
    assert groq == []


def test_without_a_key_it_says_so(client, auth, monkeypatch):
    monkeypatch.setattr(config, "WHISPER_API_KEY", "")
    assert upload(client, auth).status_code == 503
