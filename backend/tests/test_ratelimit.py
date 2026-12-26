"""Too many calls in a minute are refused."""

import pytest

from app import config
from app.ratelimit import CHATS, LOGINS, SIGN_UPS


def test_guessing_passwords_is_slowed_down(client):
    body = {"email": "someone@example.com", "password": "wrong-password"}
    codes = [client.post("/api/auth/login", json=body).status_code for _ in range(LOGINS + 1)]

    assert codes == [401] * LOGINS + [429]


def test_making_accounts_has_a_limit_and_says_when_to_retry(client):
    body = {"diet": "veg", "city": "Bengaluru"}
    for _ in range(SIGN_UPS):
        assert client.post("/api/eval/token", json=body).status_code == 200

    refused = client.post("/api/eval/token", json=body)

    assert refused.status_code == 429 and int(refused.headers["Retry-After"]) > 0


def test_chat_is_limited_per_user(client):
    class Silent:
        async def stream(self, messages, tools):
            from app.agent.llm import LLMReply
            yield LLMReply(text="ok")

    client.app.state.llm = Silent()

    def user():
        token = client.post("/api/eval/token", json={"diet": "veg", "city": "Bengaluru"}).json()["token"]
        return {"Authorization": f"Bearer {token}"}

    first, second = user(), user()
    send = lambda headers: client.post("/api/chat", headers=headers, json={"message": "hello there"}).status_code

    assert [send(first) for _ in range(CHATS + 1)] == [200] * CHATS + [429]
    assert send(second) == 200  # one busy user does not block another


@pytest.mark.parametrize("hops", [0, 1])
def test_a_made_up_forwarded_address_does_not_reset_the_count(client, monkeypatch, hops):
    monkeypatch.setattr(config, "TRUSTED_PROXY_HOPS", hops)
    body = {"email": "someone@example.com", "password": "wrong-password"}
    # A new fake address every time; behind one proxy the real one is added after it.
    real = ", 203.0.113.7" if hops else ""
    codes = [client.post("/api/auth/login", json=body,
                         headers={"X-Forwarded-For": f"10.0.0.{n}{real}"}).status_code
             for n in range(LOGINS + 1)]

    assert codes[-1] == 429


def test_behind_a_proxy_different_callers_are_counted_apart(client, monkeypatch):
    monkeypatch.setattr(config, "TRUSTED_PROXY_HOPS", 1)
    body = {"email": "someone@example.com", "password": "wrong-password"}

    def guess(address):
        return client.post("/api/auth/login", json=body,
                           headers={"X-Forwarded-For": address}).status_code

    for _ in range(LOGINS):
        guess("198.51.100.1")
    assert guess("198.51.100.1") == 429 and guess("198.51.100.2") == 401
