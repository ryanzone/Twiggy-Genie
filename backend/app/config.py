"""Settings read from the environment (and from backend/.env if it exists)."""

# os reads environment variables; Path builds file paths that work on any system.
import os
from pathlib import Path

# load_dotenv copies the lines of a .env file into environment variables.
from dotenv import load_dotenv

# This file is backend/app/config.py, so two parents up is backend/.
BACKEND_DIR = Path(__file__).resolve().parent.parent
# Where the restaurant and dish JSON files live.
DATASET_DIR = BACKEND_DIR / "data" / "twiggy_genie_v1"

# Read backend/.env if present. A variable already set on the machine wins.
load_dotenv(BACKEND_DIR / ".env")


def normalize_database_url(url: str) -> str:
    """Hosts like Neon give "postgresql://..."; SQLAlchemy needs the driver named."""
    # Two spellings exist; rewrite either one to name the psycopg driver.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


# Use DATABASE_URL if set. If not, fall back to a SQLite file, so the app
# runs with no database server at all.
DATABASE_URL = normalize_database_url(
    os.getenv("DATABASE_URL") or f"sqlite:///{(BACKEND_DIR / 'twiggy.db').as_posix()}"
)
# Password given to the demo accounts. Public on purpose: they are for judges.
SEED_PASSWORD = os.getenv("SEED_PASSWORD") or "twiggy-demo-123"
# The simulator moves an order to its next status this often. 0 turns it off.
ORDER_STEP_SECONDS = int(os.getenv("ORDER_STEP_SECONDS") or 30)

# The chat agent's model. Any OpenAI-compatible provider works (OpenRouter, Groq, Gemini).
# The secret key: only ever read from the environment, never written in code.
LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("OPENROUTER_API_KEY") or ""
# The provider's web address. Changing it switches provider.
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or "https://openrouter.ai/api/v1"
# Tried in order: free models are sometimes busy.
# A comma separated string becomes a list; strip() removes stray spaces.
LLM_MODELS = [m.strip() for m in (os.getenv("LLM_MODELS") or (
    "nvidia/nemotron-3-ultra-550b-a55b:free,"
    "nvidia/nemotron-3.5-lightning:free,"
    "z-ai/glm-5.3:free")).split(",") if m.strip()]
# 0 means the model picks its most likely answer: steadier, easier to test.
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE") or 0)
