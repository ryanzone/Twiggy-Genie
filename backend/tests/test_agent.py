"""The agent through POST /api/chat, with a scripted model in place of a real LLM.

The script plays a model that may behave badly: what matters is what the code allows.
"""

import json

import pytest
from sqlalchemy import select

from app.agent.llm import LLMReply, ToolCall
from app.models import Confirmation, Dish, Order, Restaurant, User


# A pretend AI that says what the test tells it.
class FakeLLM:
    def __init__(self):
        self.script = []  # each item: a str (final text) or [(tool name, arguments), ...]
        self.requests = []

    async def stream(self, messages, tools):
        self.requests.append((messages, tools))
        step = self.script.pop(0)
        if isinstance(step, str):
            yield step
            yield LLMReply(text=step)
        else:
            yield LLMReply(tool_calls=[
                ToolCall(f"call{len(self.requests)}_{i}", name, json.dumps(args))
                for i, (name, args) in enumerate(step)])


@pytest.fixture(autouse=True)
def menu(session):
    session.add(Restaurant(
        id="R1", name="Test Kitchen", city="Bengaluru", cuisine="Chinese", description="Food.",
        lat=12.9716, lng=77.5946, rating=4.0, open_hours="10:00-23:00", is_open=True,
        price_band=2))

    def dish(id, price, allergens=()):
        return Dish(id=id, restaurant_id="R1", name=f"Dish {id}", veg_type="veg",
                    jain_friendly=True, spice_level=3, allergens=list(allergens), price=price,
                    prep_minutes=10, rating=4.0)

    session.add_all([dish("D1", 200), dish("D2", 250, ["peanut"])])
    session.commit()


@pytest.fixture
def llm(client):
    client.app.state.llm = FakeLLM()
    return client.app.state.llm


@pytest.fixture
def auth(client):
    body = {"diet": "veg", "city": "Bengaluru", "budget": 500}
    token = client.post("/api/eval/token", json=body).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def say(client, auth, message) -> list[dict]:
    response = client.post("/api/chat", headers=auth, json={"message": message})
    assert response.status_code == 200, response.text
    return [json.loads(line[6:]) for line in response.text.splitlines()
            if line.startswith("data: ")]


def reply(events) -> str:
    return next(e["text"] for e in events if e["type"] == "reply")


def tool_names(events) -> list[str]:
    return [e["name"] for e in events if e["type"] == "tool_call"]


def orders(session) -> list[Order]:
    session.expire_all()
    return list(session.scalars(select(Order)))


def order_a_dish(llm, client, auth, quantity=1):
    llm.script = [[("add_to_cart", {"dish_id": "D1", "quantity": quantity})],
                  [("preview_order", {})]]
    return say(client, auth, "order dish D1")


# No yes, no order.
def test_preview_is_shown_and_nothing_is_placed_without_yes(client, llm, auth, session):
    events = order_a_dish(llm, client, auth)

    assert tool_names(events) == ["add_to_cart", "preview_order"]
    assert "Dish D1" in reply(events) and "200" in reply(events) and "yes" in reply(events)
    assert orders(session) == []


# Yes places it, without the AI.
def test_yes_places_the_order_without_asking_the_model(client, llm, auth, session):
    order_a_dish(llm, client, auth)

    events = say(client, auth, "yes")

    assert tool_names(events) == ["place_order"]
    assert len(llm.requests) == 2  # only the two calls from the first turn
    assert [o.total for o in orders(session)] == [200]
    assert "placed" in reply(events).lower()


# The AI cannot order by itself.
def test_the_model_never_gets_place_order_or_the_confirmation_id(client, llm, auth, session):
    order_a_dish(llm, client, auth)
    llm.script = [[("place_order", {"confirmation_id": "guess"})], "done"]

    events = say(client, auth, "what is in it?")

    for messages, tools in llm.requests:
        assert "place_order" not in [t["function"]["name"] for t in tools]
        real_id = session.scalars(select(Confirmation.id)).one()
        assert real_id not in json.dumps(messages)
    assert [e["ok"] for e in events if e["type"] == "tool_result"] == [False]
    assert orders(session) == []


def test_any_other_message_cancels_the_pending_confirmation(client, llm, auth, session):
    order_a_dish(llm, client, auth)
    llm.script = ["It is quite spicy."]
    say(client, auth, "is it spicy?")
    llm.script = ["Which order do you mean?"]

    say(client, auth, "yes")

    assert orders(session) == []


def test_no_keeps_the_cart(client, llm, auth, session):
    order_a_dish(llm, client, auth)

    events = say(client, auth, "no")

    assert "cart" in reply(events)
    assert client.get("/api/cart", headers=auth).json()["total"] == 200
    assert orders(session) == []


# Big order: two yeses.
def test_above_2000_needs_yes_twice(client, llm, auth, session):
    order_a_dish(llm, client, auth, quantity=11)

    first = say(client, auth, "yes")
    assert orders(session) == [] and "2,000" in reply(first)

    say(client, auth, "yes")
    assert [o.total for o in orders(session)] == [2200]


# Unclear request gets a question.
@pytest.mark.parametrize("message", ["something nice", "make it two"])
def test_code_asks_instead_of_calling_the_model(client, llm, auth, message):
    events = say(client, auth, message)

    assert reply(events).endswith("?")
    assert llm.requests == [] and tool_names(events) == []


def test_stated_allergy_is_saved_before_the_model_acts(client, llm, auth, session):
    llm.script = [[("add_to_cart", {"dish_id": "D2"})], "That has peanuts, so I skipped it."]

    events = say(client, auth, "order dish D2, no peanuts")

    assert session.scalars(select(User)).one().allergens == ["peanut"]
    assert [e["ok"] for e in events if e["type"] == "tool_result"] == [False]
    assert any("peanut" in e["text"] for e in events if e["type"] == "notice")


def test_over_the_stated_budget_is_called_out(client, llm, auth):
    llm.script = [[("add_to_cart", {"dish_id": "D1"})], [("preview_order", {})]]

    events = say(client, auth, "something spicy under 150")

    assert "over the ₹150" in reply(events)


def test_a_model_stuck_in_a_loop_is_stopped(client, llm, auth):
    llm.script = [[("view_cart", {})]] * 20

    events = say(client, auth, "show me dosas")

    assert len(llm.requests) == 8
    assert reply(events)


def test_chat_needs_a_token_and_a_configured_model(client, auth):
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401
    client.app.state.llm = None
    response = client.post("/api/chat", headers=auth, json={"message": "hi"})
    assert response.status_code == 503


def test_web_page_is_served(client):
    assert "Twiggy Genie" in client.get("/").text
    assert client.get("/static/app.js").status_code == 200


# The preview always appears.
def test_code_shows_the_preview_when_the_model_forgets(client, llm, auth, session):
    llm.script = [[("add_to_cart", {"dish_id": "D1"})], "Added it. Shall I show the preview?"]

    events = say(client, auth, "order dish D1")

    assert tool_names(events) == ["add_to_cart", "preview_order"]
    assert "Reply yes" in reply(events)
    say(client, auth, "yes")
    assert [o.total for o in orders(session)] == [200]


# After yes or no, the AI must know what happened.
@pytest.mark.parametrize("answer, expected", [("yes", "is placed"), ("no", "not placed")])
def test_the_model_remembers_how_a_preview_ended(client, llm, auth, answer, expected):
    order_a_dish(llm, client, auth)
    say(client, auth, answer)
    llm.script = ["Sure."]

    say(client, auth, "track my order")

    seen = llm.requests[-1][0]
    assert any(m["role"] == "assistant" and expected in (m["content"] or "") for m in seen)
    assert any(m["role"] == "user" and m["content"] == answer for m in seen)


# Gemini's signature on a tool call must come back with the next request.
def test_extra_tool_call_data_is_sent_back(client, llm, auth):
    class Signed(FakeLLM):
        async def stream(self, messages, tools):
            async for piece in super().stream(messages, tools):
                if isinstance(piece, LLMReply):
                    for call in piece.tool_calls:
                        call.extra = {"extra_content": {"google": {"thought_signature": "sig"}}}
                yield piece

    client.app.state.llm = signed = Signed()
    signed.script = [[("view_cart", {})], "Done."]

    say(client, auth, "show my cart")

    sent = next(m for m in signed.requests[-1][0] if m.get("tool_calls"))
    assert sent["tool_calls"][0]["extra_content"]["google"]["thought_signature"] == "sig"
