FROM node:24-bookworm-slim AS web
WORKDIR /build/frontend
COPY frontend/package*.json ./
RUN npm ci --ignore-scripts
COPY frontend/ ./
RUN npm run build

FROM ghcr.io/astral-sh/uv:0.12.2 AS uv
FROM python:3.11-slim-bookworm AS build
COPY --from=uv /uv /bin/uv
WORKDIR /opt/backend
COPY backend/uv.lock backend/pyproject.toml ./
RUN uv sync --frozen --no-dev --no-install-project --no-cache

FROM python:3.11-slim-bookworm
WORKDIR /opt/backend
ENV PATH="/opt/backend/.venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 RS_STORAGE=/var/roadsense RS_DIST=/opt/frontend/dist
RUN useradd -u 10001 --create-home app && mkdir /var/roadsense && chown app /var/roadsense
COPY --from=build /opt/backend/.venv .venv
COPY --from=web /build/frontend/dist /opt/frontend/dist
COPY backend/*.py backend/alembic.ini backend/private.html backend/private.js ./
COPY backend/migrations migrations
USER app
CMD ["uvicorn","main:app","--host","0.0.0.0","--no-access-log","--no-proxy-headers","--limit-concurrency","48","--timeout-graceful-shutdown","20"]
