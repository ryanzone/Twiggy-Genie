"""The agent's way to the tools: a real MCP client talking to our own /mcp.

The requests go straight into this app in memory (no network), but use the same
protocol, bearer token and checks as any outside MCP client.
"""

import json
from contextlib import asynccontextmanager

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


# The agent's way to use the 8 tools.
class McpTools:
    def __init__(self, session: ClientSession):
        self.session = session

    # List the tools for the AI, hiding some.
    async def definitions(self, exclude: set[str]) -> list[dict]:
        """The MCP tool list, rewritten in the format the model expects."""
        listed = await self.session.list_tools()
        return [
            {"type": "function", "function": {
                "name": t.name, "description": t.description, "parameters": t.inputSchema}}
            for t in listed.tools if t.name not in exclude
        ]

    # Use one tool.
    async def call(self, name: str, arguments: dict) -> tuple[bool, dict | str]:
        """(True, result data) or (False, error message)."""
        result = await self.session.call_tool(name, arguments)
        if result.isError:
            text = result.content[0].text
            return False, text.removeprefix(f"Error executing tool {name}: ")
        return True, result.structuredContent


# Connect to our own MCP server.
@asynccontextmanager
async def connect(app, token: str):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://genie.internal",
        headers={"Authorization": f"Bearer {token}"}, timeout=60,
    ) as http:
        async with streamable_http_client("http://genie.internal/mcp",
                                          http_client=http) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield McpTools(session)


# Make results shorter to save AI usage.
def compact(data: dict | str) -> str:
    """A tool result as short JSON: empty fields cost tokens and say nothing."""
    def strip(value):
        if isinstance(value, dict):
            return {k: strip(v) for k, v in value.items() if v not in (None, "", [])}
        if isinstance(value, list):
            return [strip(v) for v in value]
        return value
    return json.dumps(strip(data), ensure_ascii=False, separators=(",", ":"))
