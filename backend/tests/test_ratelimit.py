"""Too many calls in a minute are refused."""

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
