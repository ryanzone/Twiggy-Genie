"""Settings read from the environment (and from backend/.env if it exists)."""

# Tools for reading settings and building file paths.
import os
from pathlib import Path

# Reads the .env file.
from dotenv import load_dotenv

# The backend folder.
BACKEND_DIR = Path(__file__).resolve().parent.parent
# The folder with the food data.
DATASET_DIR = BACKEND_DIR / "data" / "twiggy_genie_v1"

# Load our secret settings from .env.
load_dotenv(BACKEND_DIR / ".env")


def normalize_database_url(url: str) -> str:
    """Hosts like Neon give "postgresql://..."; SQLAlchemy needs the driver named."""
    # Fix the database address so Python can use it.
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


# Which database to use. No setting means a simple local file.
DATABASE_URL = normalize_database_url(
    os.getenv("DATABASE_URL") or f"sqlite:///{(BACKEND_DIR / 'twiggy.db').as_posix()}"
)
# Password for the demo users.
SEED_PASSWORD = os.getenv("SEED_PASSWORD") or "twiggy-demo-123"
# The simulator moves an order to its next status this often. 0 turns it off.
ORDER_STEP_SECONDS = int(os.getenv("ORDER_STEP_SECONDS") or 30)

# The chat agent's model. Any OpenAI-compatible provider works (OpenRouter, Groq, Gemini).
# Secret key for the AI. Never write it in the code.
LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("OPENROUTER_API_KEY") or ""
# Web address of the AI company.
LLM_BASE_URL = os.getenv("LLM_BASE_URL") or "https://openrouter.ai/api/v1"
# Tried in order: free models are sometimes busy.
# List of AI models. If one is busy, try the next.
LLM_MODELS = [m.strip() for m in (os.getenv("LLM_MODELS") or (
    "nvidia/nemotron-3-ultra-550b-a55b:free,"
    "nvidia/nemotron-3.5-lightning:free,"
    "z-ai/glm-5.3:free")).split(",") if m.strip()]
# 0 means the AI gives steady answers, not random ones.
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE") or 0)
