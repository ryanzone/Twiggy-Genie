# The same image runs locally and on the host.
# Build it from the repository root: docker build -f backend/Dockerfile .

# First stage: build the Next.js page into plain files.
FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ .
RUN npm run build

# Start from a small Python system.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv

WORKDIR /app
# Dependencies first, so a code change does not reinstall them.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev
COPY backend/ .
COPY --from=web /web/out ./web

# Run as a normal user, for safety.
RUN useradd --create-home app
USER app
ENV PATH="/app/.venv/bin:$PATH" PORT=8000 WEB_DIR=/app/web

# On every start: bring the database up to date, load the data, serve.
CMD ["sh", "-c", "alembic upgrade head && python -m scripts.seed && exec uvicorn app.main:app --host 0.0.0.0 --port $PORT --proxy-headers --forwarded-allow-ips='*'"]
