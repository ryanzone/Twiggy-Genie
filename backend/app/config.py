"""Settings read from the environment (and from backend/.env if it exists)."""

import os
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = BACKEND_DIR / "data" / "twiggy_genie_v1"

load_dotenv(BACKEND_DIR / ".env")


def normalize_database_url(url: str) -> str:
    """Hosts like Neon give "postgresql://..."; SQLAlchemy needs the driver named."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


DATABASE_URL = normalize_database_url(
    os.getenv("DATABASE_URL") or f"sqlite:///{(BACKEND_DIR / 'twiggy.db').as_posix()}"
)
SEED_PASSWORD = os.getenv("SEED_PASSWORD") or "twiggy-demo-123"
# The simulator moves an order to its next status this often. 0 turns it off.
ORDER_STEP_SECONDS = int(os.getenv("ORDER_STEP_SECONDS") or 30)
