"""The eight MCP tools, called by the official MCP client over real HTTP."""

import asyncio
import threading
import time
from datetime import timedelta

import httpx
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app import db
from app.deps import get_session
from app.main import app
from app.models import Confirmation, utcnow
from app.services.dataset import import_dataset

TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart",
         "preview_order", "place_order", "track_order", "cancel_order"}


# Start a real server for the test.
@pytest.fixture
def url(engine, session, monkeypatch):
    """A real server on a free port, using this test's database and the real dataset."""
    import_dataset(session)
    monkeypatch.setattr(db, "SessionLocal", sessionmaker(engine, expire_on_commit=False))

    def test_session():
        with Session(engine, expire_on_commit=False) as s:
            yield s

    app.dependency_overrides[get_session] = test_session
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        assert thread.is_alive(), "server failed to start"
        time.sleep(0.01)
    yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    server.should_exit = True
    thread.join(10)
    app.dependency_overrides.clear()


def new_token(url, **profile) -> str:
    body = {"diet": "veg", "city": "Bengaluru", "allergens": [], "budget": 500, **profile}
    return httpx.post(f"{url}/api/eval/token", json=body).json()["token"]


# Connect as an MCP client.
def mcp(url, token, action):
    """Open an MCP session with this token and run `action(session)`."""
    async def run():
        headers = {"Authorization": f"Bearer {token}"}
        async with httpx.AsyncClient(headers=headers, timeout=30) as http:
            async with streamable_http_client(f"{url}/mcp", http_client=http) as (read, write, _):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    return await action(client)
    return asyncio.run(run())


def call(url, token, tool, **arguments):
    return mcp(url, token, lambda client: client.call_tool(tool, arguments))


def ok(url, token, tool, **arguments) -> dict:
    result = call(url, token, tool, **arguments)
    assert not result.isError, result.content[0].text
    return result.structuredContent


def error(url, token, tool, **arguments) -> str:
    result = call(url, token, tool, **arguments)
    assert result.isError, result.structuredContent
    return result.content[0].text


# The 8 tools exist.
def test_exactly_the_eight_tools_with_typed_schemas(url):
    tools = mcp(url, new_token(url), lambda c: c.list_tools()).tools

    assert {t.name for t in tools} == TOOLS
    for tool in tools:
        assert tool.description
        assert tool.inputSchema["type"] == "object"
        assert tool.outputSchema["type"] == "object"
    place = next(t for t in tools if t.name == "place_order")
    assert place.inputSchema["required"] == ["confirmation_id"]


# Wrong key is refused.
@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer made-up"}])
def test_mcp_refuses_a_missing_or_wrong_token(url, headers):
    response = httpx.post(f"{url}/mcp", headers=headers, json={})
    assert response.status_code == 401


# Order from start to finish.
def test_full_order_flow(url):
    token = new_token(url)
    found = ok(url, token, "search_restaurants", veg=True, max_eta=45, open_only=True)
    assert found["restaurants"]
    assert ok(url, token, "get_menu", restaurant_id="R001")["dishes"][0]["id"] == "D0001"

    cart = ok(url, token, "add_to_cart", dish_id="D0001", quantity=1)
    assert cart == ok(url, token, "view_cart")
    preview = ok(url, token, "preview_order")
    order = ok(url, token, "place_order", confirmation_id=preview["confirmation_id"])

    assert (order["status"], order["total"]) == ("PLACED", 343)
    assert ok(url, token, "track_order", order_id=order["id"])["id"] == order["id"]
    assert ok(url, token, "cancel_order", order_id=order["id"])["status"] == "CANCELLED"


# Approval rules hold.
def test_place_order_needs_a_valid_unexpired_unused_confirmation(url, session):
    token = new_token(url)
    ok(url, token, "add_to_cart", dish_id="D0001")

    assert "confirmation_id" in error(url, token, "place_order")
    assert "confirmation_invalid" in error(url, token, "place_order", confirmation_id="made-up")

    confirmation_id = ok(url, token, "preview_order")["confirmation_id"]
    other = new_token(url)
    ok(url, other, "add_to_cart", dish_id="D0001")
    assert "confirmation_invalid" in error(url, other, "place_order",
                                           confirmation_id=confirmation_id)

    row = session.scalars(select(Confirmation)).one()
    row.expires_at = utcnow() - timedelta(seconds=1)
    session.commit()
    assert "confirmation_expired" in error(url, token, "place_order",
                                           confirmation_id=confirmation_id)

    fresh = ok(url, token, "preview_order")["confirmation_id"]
    ok(url, token, "place_order", confirmation_id=fresh)
    assert "confirmation_used" in error(url, token, "place_order", confirmation_id=fresh)


# Safety rules work through MCP too.
def test_tools_apply_the_guardrails(url):
    token = new_token(url, allergens=["peanuts"], diet="veg")
    assert "diet" in error(url, token, "add_to_cart", dish_id="D0002")  # chicken
    assert ok(url, token, "get_menu", restaurant_id="R007")["description"] == ""


# Bad input gives an error, not a crash.
def test_bad_arguments_are_reported_not_crashed(url):
    token = new_token(url)
    assert error(url, token, "add_to_cart", dish_id="D0001", quantity=0)
    assert error(url, token, "add_to_cart", dish_id="D0001", quantity=999)
    assert "dish_not_found" in error(url, token, "add_to_cart", dish_id="nope")
    assert "order_not_found" in error(url, token, "track_order", order_id=12345)
