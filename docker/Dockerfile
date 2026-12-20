# every image of the repo: the web apps and the dev container. the pipeline has none: it runs in databricks' jobs
# (databricks/). paths are relative to the repo root, the build context. the stages:
# - base: python and the env every stage shares
# - uv: the installer of every venv, and a tool of the dev container
# - venv-<name>: one venv each, from its own lock file only, so a change to one rebuilds only its stage
#   - the lock files: requirements-<name>.txt, every package pinned, compiled by uv from requirements-<name>.in
#     (the command is in each lock file's header). the web apps' is python/uv.lock, from python/pyproject.toml: the one
#     databricks installs for their app
#   - made and filled by uv, mounted for the install only: no pip in the venvs
#   - uv's cache is a cache mount: kept by the builder between builds, never in the image
#   - the lock file is a bind mount: read by the install, never in a layer
# - venv-databricks: the databricks jobs' python, its pytest included, on a python 3.12 of its own. dev only
# - venv-webapps-pytest: pytest on top of the web apps' venv, whose code it tests. dev only
# - dbt-packages: the dbt packages, from packages.yml and package-lock.yml only. dev only
# - webapps-deps: the webapps venv, no code. dev's web apps, with the repo mounted
# - webapps: webapps-deps plus the web apps' code. prod's
# - dev: every venv, the dbt packages, the dev tools, git and the databricks cli. the dev container only
# - no sqlfluff: dbt v2 lints with dbt lint, in its own binary

# one base for every image. its env is dbt's, which the web apps ignore
# - by digest, the multi-platform index: every build gets the same base until the digest is changed here, by hand
FROM python:3.14-slim@sha256:a2b82f3c48559aa0a8446d9af49826b6e2b2016f4cd2afabfe6013ec53729170 AS base

# - PATH: dbt from any folder, with the python of its own venv
# - UV_COMPILE_BYTECODE: the .pyc files written at install, as pip did, so the tools start without compiling
# - UV_LINK_MODE copy: the cache mount is another file system, where uv's default hard links fail
# - UV_PYTHON_DOWNLOADS never: every venv on the base image's python, never one uv downloads, but venv-databricks
ENV PATH=/opt/venvs/dbt/bin:$PATH \
    DBT_PROJECT_DIR=/usr/app/data_build_tool \
    DBT_PROFILES_DIR=/usr/app/data_build_tool \
    DBT_PACKAGES_INSTALL_PATH=/opt/dbt-packages \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

# uv: its binary only, mounted by each install and copied into the dev container
# - by digest, as the base: changed here by hand
FROM ghcr.io/astral-sh/uv:0.13.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af AS uv

# the databricks driver is not in the image: dbt downloads it from public.cdn.getdbt.com on its first run in each
# container, into ~/.cache/com.getdbt/adbc/, so a new container needs that host. the documented way to install
# drivers at build time, dbt system install-drivers, takes no flags and downloads every platform's at once (12, 534 MB)
# for the one we use (32 MB). each dbt version names the one driver it fetches, so the driver moves only with the lock
FROM base AS venv-dbt
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=docker/pipeline/requirements-dbt.txt,target=/tmp/requirements.txt \
    --mount=type=cache,target=/root/.cache/uv \
    uv venv --python /usr/local/bin/python /opt/venvs/dbt \
    && uv pip install --python /opt/venvs/dbt/bin/python -r /tmp/requirements.txt

FROM base AS venv-webapps
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=python/pyproject.toml,target=/tmp/webapps/pyproject.toml \
    --mount=type=bind,source=python/uv.lock,target=/tmp/webapps/uv.lock \
    --mount=type=cache,target=/root/.cache/uv \
    UV_PROJECT_ENVIRONMENT=/opt/venvs/webapps uv sync --project /tmp/webapps --locked --python /usr/local/bin/python

FROM base AS venv-tools
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=docker/pipeline/requirements-tools.txt,target=/tmp/requirements.txt \
    --mount=type=cache,target=/root/.cache/uv \
    uv venv --python /usr/local/bin/python /opt/venvs/tools \
    && uv pip install --python /opt/venvs/tools/bin/python -r /tmp/requirements.txt

# the databricks jobs' python (databricks/src/), to run and test it in the dev container as a job does
# - python 3.12.3, the one of databricks' serverless environments: the base image has 3.14 only. uv downloads it, checked
#   against the sha256 uv carries. the dev stage copies it to the same path, where the venv looks for it
# - its pytest is in its own lock: the environment holds it to another version than the other venvs'
FROM base AS venv-databricks
ENV UV_PYTHON_DOWNLOADS=manual \
    UV_PYTHON_INSTALL_DIR=/opt/python
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=docker/pipeline/requirements-databricks.txt,target=/tmp/requirements.txt \
    --mount=type=cache,target=/root/.cache/uv \
    uv python install --no-bin 3.12.3 \
    && uv venv --managed-python --python 3.12.3 /opt/venvs/databricks \
    && uv pip install --python /opt/venvs/databricks/bin/python -r /tmp/requirements.txt

# pytest goes into the venv whose code it tests, so it can import that code: the group test of the same lock
FROM venv-webapps AS venv-webapps-pytest
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=python/pyproject.toml,target=/tmp/webapps/pyproject.toml \
    --mount=type=bind,source=python/uv.lock,target=/tmp/webapps/uv.lock \
    --mount=type=cache,target=/root/.cache/uv \
    UV_PROJECT_ENVIRONMENT=/opt/venvs/webapps uv sync --project /tmp/webapps --locked --group test \
        --python /usr/local/bin/python

# the dbt packages, at DBT_PACKAGES_INSTALL_PATH: from packages.yml and package-lock.yml only, so a change to the
# project does not download them again
# - a stub project file: its name, and the install path, which dbt reads from the project file only
# - --project-dir: DBT_PROJECT_DIR (base) names the real project
# - copied, not bind mounted: dbt v2's deps writes package-lock.yml on every run, and a bind mount is read only. only
#   DBT_PACKAGES_INSTALL_PATH leaves this stage
FROM venv-dbt AS dbt-packages
WORKDIR /tmp/dbt-packages
COPY data_build_tool/packages.yml data_build_tool/package-lock.yml ./
RUN printf 'name: data_build_tool\nversion: "1.0.0"\nprofile: data_build_tool\npackages-install-path: %s\n' \
        "$DBT_PACKAGES_INSTALL_PATH" > dbt_project.yml \
    && dbt deps --project-dir /tmp/dbt-packages

# the web apps: the NiceGUI pages of the warehouse, without the code. dev's, with the repo mounted
FROM base AS webapps-deps

COPY --from=venv-webapps /opt/venvs/webapps /opt/venvs/webapps

# - PATH: python is the venv's
# - PYTHONPATH: the packages in python/src run without being installed, so in dev the mounted code runs
# - no __pycache__ in the mounted repo
ENV PATH=/opt/venvs/webapps/bin:$PATH \
    PYTHONPATH=/usr/app/python/src \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /usr/app

# serves on 0.0.0.0:8080, ui.run's defaults
ENTRYPOINT ["python", "python/src/_shared/main.py"]

# prod's: webapps-deps plus the code
FROM webapps-deps AS webapps

COPY python/src/ ./python/src/

# dev: the dev container, every venv of the stages above, the web apps' with pytest
# - node, Claude Code and pwsh come from the features of .devcontainer/dev/devcontainer.json
FROM base AS dev

# the system tools, in one layer:
# - libatomic1: node needs it, and the slim image lacks it
# - curl and ca-certificates: to fetch the databricks cli below
# - git: the dev container's
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 curl ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

# the databricks cli, for bundles and checks against the workspace. it signs in as the service principal from
# DATABRICKS_HOST, DATABRICKS_CLIENT_ID and DATABRICKS_CLIENT_SECRET
# - no pip package: the release archive (https://github.com/databricks/cli/releases), linux amd64 only
# - pinned by version and sha256, both changed here by hand: the sha256 is the archive's line in the release's
#   databricks_cli_<version>_SHA256SUMS
# - the same version is in .github/workflows/deploy.yml: they move together
ARG DATABRICKS_CLI_VERSION=1.31.0
ARG DATABRICKS_CLI_SHA256=995659818ef0d55b6f7727927237b7ae0eed403e1fb93e723697e28118dbc18b
RUN archive="databricks_cli_${DATABRICKS_CLI_VERSION}_linux_amd64.tar.gz" \
    && curl --fail -sSLo "/tmp/$archive" \
        "https://github.com/databricks/cli/releases/download/v${DATABRICKS_CLI_VERSION}/$archive" \
    && echo "$DATABRICKS_CLI_SHA256  /tmp/$archive" | sha256sum -c - \
    && tar -xzf "/tmp/$archive" -C /usr/local/bin databricks \
    && rm "/tmp/$archive" \
    && databricks --version

COPY --from=venv-dbt /opt/venvs/dbt /opt/venvs/dbt
COPY --from=venv-webapps-pytest /opt/venvs/webapps /opt/venvs/webapps
COPY --from=venv-tools /opt/venvs/tools /opt/venvs/tools
# the databricks venv and its python. its tests: /opt/venvs/databricks/bin/python -m pytest
COPY --from=venv-databricks /opt/python /opt/python
COPY --from=venv-databricks /opt/venvs/databricks /opt/venvs/databricks
COPY --from=dbt-packages /opt/dbt-packages /opt/dbt-packages
# uv: compiles the requirements files into their lock files, and inspects a venv (uv pip list --python ...)
COPY --from=uv /uv /uvx /usr/local/bin/

# - webapps first, so "python" and "pytest" are the web apps'. each tool still runs with its own venv's python
# - databricks last, so it shadows nothing: it is here for vs code, which lists the venvs it finds on PATH
ENV PATH=/opt/venvs/webapps/bin:/opt/venvs/tools/bin:$PATH:/opt/venvs/databricks/bin

# - LANG: the slim image sets no locale, so perl and less would fall back to ascii
# - PYTHONPATH: the packages in python/src run without being installed
# - no __pycache__ in the mounted repo
ENV LANG=C.UTF-8 \
    PYTHONPATH=/usr/app/python/src \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /usr/app

# nothing to run: the container stays up while the dev container is open
CMD ["sleep", "infinity"]
