"""The web app:  uv run uvicorn app.main:app --reload"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app import config
from app.routers import auth, commerce, eval_token
from app.services.errors import CommerceError
from app.services.simulator import run_simulator


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Runs the order simulator for as long as the server is up."""
    task = None
    if config.ORDER_STEP_SECONDS > 0:
        task = asyncio.create_task(run_simulator(config.ORDER_STEP_SECONDS))
    yield
    if task:
        task.cancel()


app = FastAPI(title="Twiggy Genie", lifespan=lifespan)
app.include_router(auth.router)
app.include_router(eval_token.router)
app.include_router(commerce.router)


@app.exception_handler(CommerceError)
def commerce_error(_request: Request, error: CommerceError) -> JSONResponse:
    return JSONResponse({"code": error.code, "detail": error.message},
                        status_code=error.status)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
