# Single container: Python owns the dsh child process; only port 8000 is public.
FROM node:24-bookworm-slim AS plugin-build
WORKDIR /plugin
COPY plugins/dsh-nicetool/package*.json ./
RUN npm ci
COPY plugins/dsh-nicetool/ ./
COPY plugins/nicetool/skills/nicetool/ /skills/nicetool/
# build.mjs resolves canonical skill relative to the repository layout.
WORKDIR /app/plugins/dsh-nicetool
RUN cp -a /plugin/. .
COPY plugins/nicetool/skills/nicetool/ /app/plugins/nicetool/skills/nicetool/
RUN npm run build && npm pack --pack-destination /tmp

FROM node:24-bookworm-slim AS web-build
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund

FROM node:24-bookworm-slim AS node-runtime
WORKDIR /usr/local/lib/nicetool-dsh-runtime
COPY docker/dsh-runtime/package*.json ./
# Lock the complete runtime tree; a pinned top-level version alone still floats
# AWS SDK and other transitive dependencies on every image build.
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY docker/dsh-runtime/.npmrc ./
RUN npm rebuild @deepseek-ai/dsh-subprocess-local koffi node-pty protobufjs
ENV PATH="/usr/local/lib/nicetool-dsh-runtime/node_modules/.bin:${PATH}"
RUN dsh --version && pnpm --version

FROM python:3.13-slim-bookworm AS python-runtime

FROM node-runtime AS runtime
WORKDIR /app
ENV HOST=0.0.0.0 PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app \
    DSH_HOME=/var/lib/nicetool/dsh DSH_ENABLED=false \
    NICETOOL_WORKSPACE=/var/lib/nicetool/workspace NICETOOL_PYTHON=/app/.venv/bin/python
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl git passwd acl ca-certificates libstdc++6 libbz2-1.0 libexpat1 libffi8 libgdbm6 \
    liblzma5 libncursesw6 libreadline8 libsqlite3-0 libssl3 libuuid1 zlib1g \
    && rm -rf /var/lib/apt/lists/*
COPY --from=python-runtime /usr/local /usr/local
RUN python --version && node --version && pnpm --version \
    && python -c "import ssl, sqlite3, bz2, lzma, ctypes"
COPY --from=ghcr.io/astral-sh/uv:0.11.29 /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY . ./
COPY --from=web-build /web/node_modules frontend/node_modules
COPY --from=plugin-build /tmp/nicetool-dsh-plugin-0.1.0.tgz /opt/nicetool/dsh-plugin.tgz
RUN mkdir -p /opt/nicetool/dsh-template \
    && DSH_HOME=/opt/nicetool/dsh-template dsh plugin --profile web add /opt/nicetool/dsh-plugin.tgz
# Tenant processes must not read supervisor configuration or platform logs.
RUN find /app -maxdepth 1 -type f -name '.env*' -exec chmod 600 {} + \
    && mkdir -p /app/logs && chmod 700 /app/logs
EXPOSE 8000
ENTRYPOINT []
CMD ["uv", "run", "--no-sync", "python", "main.py"]
