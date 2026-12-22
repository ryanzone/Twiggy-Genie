"""The web app:  uv run uvicorn app.main:app --reload"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.routing import Route

from app import config
from app.agent.llm import LLM
from app.mcp_server import McpEndpoint, build_server
from app.routers import auth, chat, commerce, eval_token
from app.services.errors import CommerceError
from app.services.simulator import run_simulator


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs the MCP server and the order simulator while the web server is up."""
    task = None
    if config.ORDER_STEP_SECONDS > 0:
        task = asyncio.create_task(run_simulator(config.ORDER_STEP_SECONDS))
    app.state.llm = (LLM(config.LLM_API_KEY, config.LLM_BASE_URL, config.LLM_MODELS,
                         config.LLM_TEMPERATURE) if config.LLM_API_KEY else None)
    app.state.conversations = {}
    app.state.mcp = build_server()
    async with app.state.mcp.session_manager.run():
        yield
    if task:
        task.cancel()


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(eval_token.router)
app.include_router(commerce.router)
app.include_router(chat.router)
# A plain route, not a mounted sub-app, so the URL is exactly /mcp with no redirect.
app.router.routes.append(Route("/mcp", endpoint=McpEndpoint()))


@app.exception_handler(CommerceError)
def commerce_error(_request: Request, error: CommerceError) -> JSONResponse:
    return JSONResponse({"code": error.code, "detail": error.message},
                        status_code=error.status)


STATIC = config.BACKEND_DIR / "app" / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
