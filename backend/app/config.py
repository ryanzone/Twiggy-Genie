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

# The built Next.js page ("npm run build" in frontend/).
WEB_DIR = Path(os.getenv("WEB_DIR") or BACKEND_DIR.parent / "frontend" / "out")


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

# The chat agent's model. Any OpenAI-compatible provider works.
# Models are tried in order: free ones are sometimes busy or rate limited.
GEMINI = ("https://generativelanguage.googleapis.com/v1beta/openai/",
          "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-flash-lite-latest")
GROQ = ("https://api.groq.com/openai/v1",
        "openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b")
OPENROUTER = ("https://openrouter.ai/api/v1",
              "nvidia/nemotron-3.5-lightning:free,z-ai/glm-5.3:free,"
              "nvidia/nemotron-3-ultra-550b-a55b:free")


# Pick the key, web address and models from the settings.
def llm_settings(env) -> tuple[str, str, list[str]]:
    """Gemini, then Groq, then OpenRouter. LLM_API_KEY, LLM_BASE_URL and LLM_MODELS win."""
    key = env.get("LLM_API_KEY") or ""
    base_url, models = OPENROUTER
    if not key:
        automatic = [("GEMINI_API_KEY", GEMINI), ("GROQ_API_KEY", GROQ)]
        name = "OPENROUTER_API_KEY"
        if not env.get("LLM_BASE_URL"):
            for candidate, provider in automatic:
                if env.get(candidate):
                    name, (base_url, models) = candidate, provider
                    break
        key = env.get(name) or ""
    names = (env.get("LLM_MODELS") or models).split(",")
    return (key, env.get("LLM_BASE_URL") or base_url,
            [m.strip() for m in names if m.strip()])


# The secret key: only ever read from the environment, never written in code.
LLM_API_KEY, LLM_BASE_URL, LLM_MODELS = llm_settings(os.environ)
# 0 means the AI gives steady answers, not random ones.
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE") or 0)

# Speech to text on the mic button. Empty means the browser does it instead.
WHISPER_API_KEY = os.getenv("GROQ_WHISPER_API_KEY") or ""

# How many proxies in front of the app add the caller to X-Forwarded-For. 0 means none:
# the header is then ignored, because anyone can write whatever they like in it.
TRUSTED_PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS") or 0)

# Weather on the chat screen and in suggestions. Set WEATHER=off to never call out.
WEATHER_ON = (os.getenv("WEATHER") or "on").lower() != "off"
