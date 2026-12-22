"""The web app:  uv run uvicorn app.main:app --reload"""

from fastapi import FastAPI

from app.routers import auth, eval_token

app = FastAPI(title="Twiggy Genie")
app.include_router(auth.router)
app.include_router(eval_token.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
