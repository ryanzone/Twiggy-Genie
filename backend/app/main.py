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
from app.ratelimit import RateLimiter
from app.routers import auth, chat, commerce, eval_token, speech
from app.services.errors import CommerceError
from app.services.simulator import run_simulator


# Things to start with the app and stop with it.
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Runs the MCP server and the order simulator while the web server is up."""
    task = None
    if config.ORDER_STEP_SECONDS > 0:
        task = asyncio.create_task(run_simulator(config.ORDER_STEP_SECONDS))
    app.state.llm = (LLM(config.LLM_API_KEY, config.LLM_BASE_URL, config.LLM_MODELS,
                         config.LLM_TEMPERATURE) if config.LLM_API_KEY else None)
    app.state.conversations = {}
    app.state.limiter = RateLimiter()
    app.state.mcp = build_server()
    async with app.state.mcp.session_manager.run():
        yield
    if task:
        task.cancel()


# The web app.
app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
# Connect the web addresses.
app.include_router(auth.router)
app.include_router(eval_token.router)
app.include_router(commerce.router)
app.include_router(chat.router)
app.include_router(speech.router)
# A plain route, not a mounted sub-app, so the URL is exactly /mcp with no redirect.
# Connect the MCP door.
app.router.routes.append(Route("/mcp", endpoint=McpEndpoint()))


# Turn our errors into clear replies.
@app.exception_handler(CommerceError)
def commerce_error(_request: Request, error: CommerceError) -> JSONResponse:
    return JSONResponse({"code": error.code, "detail": error.message},
                        status_code=error.status)


# The web page files.
STATIC = config.BACKEND_DIR / "app" / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")
# The Next.js build, when there is one. Without it the plain page is served.
WEB = config.WEB_DIR
if (WEB / "_next").is_dir():
    app.mount("/_next", StaticFiles(directory=WEB / "_next"), name="next")


def home_page():
    built = WEB / "index.html"
    return built if built.is_file() else STATIC / "index.html"


# The home page.
@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(home_page())


# A quick "I am alive" check.
@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
