# Development toolchain for Indica: Node.js + pnpm for the web UIs,
# Python + uv for the backend. Debian 13 (Trixie), the base of current Pi OS.
FROM node:24-trixie-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 python3-venv ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

# uv (Python package manager), pinned by image tag.
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /uvx /usr/local/bin/

# pnpm through corepack; the exact version comes from package.json "packageManager".
RUN corepack enable

ENV UV_PROJECT_ENVIRONMENT=/venv \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PNPM_HOME=/pnpm \
    npm_config_store_dir=/pnpm/store \
    npm_config_package_import_method=copy \
    COREPACK_ENABLE_DOWNLOAD_PROMPT=0

WORKDIR /work
