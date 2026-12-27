# paths are relative to the repo root, the build context
# each venv from its own lock file only, so a change to one rebuilds only its stage

# by digest: every build gets the same base until the digest is changed here, by hand
FROM python:3.14-slim@sha256:a2b82f3c48559aa0a8446d9af49826b6e2b2016f4cd2afabfe6013ec53729170 AS base

# - UV_LINK_MODE copy: the cache mount is another file system, where uv's default hard links fail
# UV_PYTHON_DOWNLOADS never: every venv on the base image's python, but venv-databricks
ENV PATH=/opt/venvs/dbt/bin:$PATH \
    DBT_PROJECT_DIR=/usr/app/data_build_tool \
    DBT_PROFILES_DIR=/usr/app/data_build_tool \
    DBT_PACKAGES_INSTALL_PATH=/opt/dbt-packages \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

# - by digest, as the base: changed here by hand
FROM ghcr.io/astral-sh/uv:0.13.13@sha256:b22461f453ec935bce4a4c3f81f6a0b108868936a28d19ba268187a561bb27af AS uv

# dbt downloads its databricks driver from public.cdn.getdbt.com on its first run in each container: dbt system
# install-drivers takes no flags, and would download every platform's at once (534 MB, for our 32 MB)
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

# python 3.12.3, the serverless environments': the base image has 3.14 only
# its pytest in its own lock: the environment holds it to another version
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

# a stub project file: dbt reads the install path from the project file only
# copied, not bind mounted: dbt v2's deps writes package-lock.yml on every run
FROM venv-dbt AS dbt-packages
WORKDIR /tmp/dbt-packages
COPY data_build_tool/packages.yml data_build_tool/package-lock.yml ./
RUN printf 'name: data_build_tool\nversion: "1.0.0"\nprofile: data_build_tool\npackages-install-path: %s\n' \
        "$DBT_PACKAGES_INSTALL_PATH" > dbt_project.yml \
    && dbt deps --project-dir /tmp/dbt-packages

FROM base AS webapps-deps

COPY --from=venv-webapps /opt/venvs/webapps /opt/venvs/webapps

# - PYTHONPATH: the packages in python/src run without being installed, so in dev the mounted code runs
ENV PATH=/opt/venvs/webapps/bin:$PATH \
    PYTHONPATH=/usr/app/python/src \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /usr/app

ENTRYPOINT ["python", "python/src/_shared/main.py"]

# - node, Claude Code and pwsh come from the features of .devcontainer/dev/devcontainer.json
FROM base AS dev

# - libatomic1: node needs it, and the slim image lacks it
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 curl ca-certificates git \
    && rm -rf /var/lib/apt/lists/*

# no pip package: the release archive, linux amd64 only. the sha256 is the archive's line in the release's
# databricks_cli_<version>_SHA256SUMS. the same version is in .github/workflows/deploy.yml: they move together
ARG DATABRICKS_CLI_VERSION=1.31.0
ARG DATABRICKS_CLI_SHA256=995659818ef0d55b6f7727927237b7ae0eed403e1fb93e723697e28118dbc18b
RUN archive="databricks_cli_${DATABRICKS_CLI_VERSION}_linux_amd64.tar.gz" \
    && curl --fail -sSLo "/tmp/$archive" \
        "https://github.com/databricks/cli/releases/download/v${DATABRICKS_CLI_VERSION}/$archive" \
    && echo "$DATABRICKS_CLI_SHA256  /tmp/$archive" | sha256sum -c - \
    && tar -xzf "/tmp/$archive" -C /usr/local/bin databricks \
    && rm "/tmp/$archive" \
    && databricks --version

# the release archive, as the databricks cli's: its sha256 is in the release's gitleaks_<version>_checksums.txt
ARG GITLEAKS_VERSION=8.30.1
ARG GITLEAKS_SHA256=551f6fc83ea457d62a0d98237cbad105af8d557003051f41f3e7ca7b3f2470eb
RUN archive="gitleaks_${GITLEAKS_VERSION}_linux_x64.tar.gz" \
    && curl --fail -sSLo "/tmp/$archive" \
        "https://github.com/gitleaks/gitleaks/releases/download/v${GITLEAKS_VERSION}/$archive" \
    && echo "$GITLEAKS_SHA256  /tmp/$archive" | sha256sum -c - \
    && tar -xzf "/tmp/$archive" -C /usr/local/bin gitleaks \
    && rm "/tmp/$archive" \
    && gitleaks version

COPY --from=venv-dbt /opt/venvs/dbt /opt/venvs/dbt
COPY --from=venv-webapps-pytest /opt/venvs/webapps /opt/venvs/webapps
COPY --from=venv-tools /opt/venvs/tools /opt/venvs/tools
COPY --from=venv-databricks /opt/python /opt/python
COPY --from=venv-databricks /opt/venvs/databricks /opt/venvs/databricks
COPY --from=dbt-packages /opt/dbt-packages /opt/dbt-packages
COPY --from=uv /uv /uvx /usr/local/bin/

# - webapps first, so "python" and "pytest" are the web apps'. each tool still runs with its own venv's python
# - databricks last, so it shadows nothing: it is here for vs code, which lists the venvs it finds on PATH
ENV PATH=/opt/venvs/webapps/bin:/opt/venvs/tools/bin:$PATH:/opt/venvs/databricks/bin

# - LANG: the slim image sets no locale, so perl and less would fall back to ascii
ENV LANG=C.UTF-8 \
    PYTHONPATH=/usr/app/python/src \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /usr/app

CMD ["sleep", "infinity"]
