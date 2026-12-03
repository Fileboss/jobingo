# The app as one image: the client built to static files, served by the API.
# Build: docker build -t jobingo .   Run: see deploy/compose.example.yml.

# --- The client ----------------------------------------------------------------------
FROM node:24-bookworm-slim AS client
WORKDIR /src
RUN corepack enable
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json apps/web/
RUN pnpm install --frozen-lockfile --filter @jobingo/web
COPY apps/web apps/web
RUN pnpm --filter @jobingo/web run build

# --- The server ----------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS server
# WeasyPrint renders the PDFs with Pango. The CV embeds its own font, so no font package.
# antiword reads an offer dropped as an old Word file (.doc).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpango-1.0-0 libpangoft2-1.0-0 antiword \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.13.8 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependencies first, so that a code change does not reinstall them.
COPY pyproject.toml uv.lock ./
COPY packages/core/pyproject.toml packages/core/
COPY apps/api/pyproject.toml apps/api/
RUN uv sync --frozen --no-dev --no-install-workspace
COPY packages/core packages/core
COPY apps/api apps/api
RUN uv sync --frozen --no-dev --no-editable
# The committed eval results, which the observability page shows.
COPY evals/results evals/results
COPY --from=client /src/apps/web/build apps/web/build

RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin jobingo
USER jobingo
# The hosted release's defaults: no mail, and the session cookie over HTTPS only.
# X-Forwarded-For is read from private addresses only: the proxy reaches the container
# through Docker's gateway. Uvicorn takes the last address that is not private, the one
# the proxy appended, so a client cannot choose it to dodge the login throttle.
ENV PATH="/app/.venv/bin:$PATH" \
    MAIL_ENABLED=false \
    SESSION_COOKIE_SECURE=true \
    FORWARDED_ALLOW_IPS="127.0.0.1,::1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7"
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health', timeout=2)"]
# All interfaces inside the container: the compose file publishes the port on
# 127.0.0.1 only, for the reverse proxy. No access log: a query string can carry what
# the user typed.
CMD ["uvicorn", "--factory", "jobingo_api.main:create_app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
