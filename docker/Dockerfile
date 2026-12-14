# every image of the repo: the pipeline (airflow and dbt), the web apps and the dev container. paths are relative to
# the repo root, the build context. the stages:
# - base: python and the env every stage shares
# - uv: the installer of every venv, and a tool of the dev container
# - venv-<name>: one venv each, from its own lock file only, so a change to one rebuilds only its stage
#   - the lock files: requirements-<name>.txt, every package pinned, compiled by uv from requirements-<name>.in
#     (the command is in each lock file's header)
#   - made and filled by uv, mounted for the install only: no pip in the venvs
#   - uv's cache is a cache mount: kept by the builder between builds, never in the image
#   - the lock file is a bind mount: read by the install, never in a layer
# - venv-<name>-pytest: pytest on top of a venv whose code it tests. dev only
# - venv-dbt-sqlfluff: sqlfluff on top of the dbt venv. dev only
# - dbt-packages: the dbt packages, from packages.yml and package-lock.yml only
# - pipeline-deps: the airflow and dbt venvs and the dbt packages, no code. dev's airflow services, with the repo mounted
# - runtime: pipeline-deps plus the projects. prod's
# - webapps-deps: the webapps venv, no code. dev's web apps, with the repo mounted
# - webapps: webapps-deps plus the web apps' code. prod's
# - dev: every venv, the dbt packages, the dev tools, git and psql. the dev container only

# one base for every image. its env is the pipeline's, which the web apps ignore
# - by digest, the multi-platform index: every build gets the same base until the digest is changed here.
#   dependabot proposes each new one (.github/dependabot.yml)
FROM python:3.14-slim@sha256:a2b82f3c48559aa0a8446d9af49826b6e2b2016f4cd2afabfe6013ec53729170 AS base

# - PATH: airflow and dbt from any folder, each with the python of its own venv
# - UV_COMPILE_BYTECODE: the .pyc files written at install, as pip did, so airflow and dbt start without compiling
# - UV_LINK_MODE copy: the cache mount is another file system, where uv's default hard links fail
# - UV_PYTHON_DOWNLOADS never: every venv on the base image's python, never one uv downloads
ENV PATH=/opt/venvs/airflow/bin:/opt/venvs/dbt/bin:$PATH \
    AIRFLOW_HOME=/opt/airflow \
    DBT_PROJECT_DIR=/usr/app/data_build_tool \
    DBT_PROFILES_DIR=/usr/app/data_build_tool \
    DBT_PACKAGES_INSTALL_PATH=/opt/dbt-packages \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

# uv: its binary only, mounted by each install and copied into the dev container
# - by digest, as the base: dependabot proposes each new one
FROM ghcr.io/astral-sh/uv:0.13.15@sha256:9e1afff0fa28872489c48436636abdb8b81f1a7cb4ad2052e73cb28b834f0027 AS uv

# one venv each: airflow's constraints would otherwise force their versions on dbt
FROM base AS venv-airflow
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=docker/pipeline/requirements-airflow.txt,target=/tmp/requirements.txt \
    --mount=type=cache,target=/root/.cache/uv \
    uv venv --python /usr/local/bin/python /opt/venvs/airflow \
    && uv pip install --python /opt/venvs/airflow/bin/python -r /tmp/requirements.txt

FROM base AS venv-dbt
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=docker/pipeline/requirements-dbt.txt,target=/tmp/requirements.txt \
    --mount=type=cache,target=/root/.cache/uv \
    uv venv --python /usr/local/bin/python /opt/venvs/dbt \
    && uv pip install --python /opt/venvs/dbt/bin/python -r /tmp/requirements.txt

FROM base AS venv-webapps
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=docker/webapps/requirements-webapps.txt,target=/tmp/requirements.txt \
    --mount=type=cache,target=/root/.cache/uv \
    uv venv --python /usr/local/bin/python /opt/venvs/webapps \
    && uv pip install --python /opt/venvs/webapps/bin/python -r /tmp/requirements.txt

FROM base AS venv-tools
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=docker/pipeline/requirements-tools.txt,target=/tmp/requirements.txt \
    --mount=type=cache,target=/root/.cache/uv \
    uv venv --python /usr/local/bin/python /opt/venvs/tools \
    && uv pip install --python /opt/venvs/tools/bin/python -r /tmp/requirements.txt

# pytest goes into each venv whose code it tests, so it can import that code: the web apps, and the dags' utils
# - one lock per venv, compiled against that venv's lock
# - the venv's lock as constraints: a stale pytest lock fails the build instead of moving the venv's versions
FROM venv-airflow AS venv-airflow-pytest
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=docker/pipeline/requirements-pytest-airflow.txt,target=/tmp/requirements.txt \
    --mount=type=bind,source=docker/pipeline/requirements-airflow.txt,target=/tmp/constraints.txt \
    --mount=type=cache,target=/root/.cache/uv \
    uv pip install --python /opt/venvs/airflow/bin/python -r /tmp/requirements.txt -c /tmp/constraints.txt

FROM venv-webapps AS venv-webapps-pytest
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=docker/pipeline/requirements-pytest-webapps.txt,target=/tmp/requirements.txt \
    --mount=type=bind,source=docker/webapps/requirements-webapps.txt,target=/tmp/constraints.txt \
    --mount=type=cache,target=/root/.cache/uv \
    uv pip install --python /opt/venvs/webapps/bin/python -r /tmp/requirements.txt -c /tmp/constraints.txt

# sqlfluff in the dbt venv: its dbt templater imports dbt, so it uses this one instead of a second copy
# - its lock is compiled against dbt's, and dbt's lock is its constraints: a stale sqlfluff lock fails the build
#   instead of moving dbt's versions
FROM venv-dbt AS venv-dbt-sqlfluff
RUN --mount=from=uv,source=/uv,target=/bin/uv \
    --mount=type=bind,source=docker/pipeline/requirements-sqlfluff.txt,target=/tmp/requirements.txt \
    --mount=type=bind,source=docker/pipeline/requirements-dbt.txt,target=/tmp/constraints.txt \
    --mount=type=cache,target=/root/.cache/uv \
    uv pip install --python /opt/venvs/dbt/bin/python -r /tmp/requirements.txt -c /tmp/constraints.txt

# the dbt packages, at DBT_PACKAGES_INSTALL_PATH: from packages.yml and package-lock.yml only, so a change to the
# project does not download them again
# - a stub project file: its name, and the install path, which dbt reads from the project file only
# - --project-dir: DBT_PROJECT_DIR (base) names the real project
FROM venv-dbt AS dbt-packages
WORKDIR /tmp/dbt-packages
RUN --mount=type=bind,source=data_build_tool/packages.yml,target=/tmp/dbt-packages/packages.yml \
    --mount=type=bind,source=data_build_tool/package-lock.yml,target=/tmp/dbt-packages/package-lock.yml \
    printf 'name: data_build_tool\nversion: "1.0.0"\nprofile: data_build_tool\npackages-install-path: %s\n' \
        "$DBT_PACKAGES_INSTALL_PATH" > dbt_project.yml \
    && dbt deps --project-dir /tmp/dbt-packages

# what airflow and dbt need, without the code: dev's airflow services run it with the repo mounted, so an edit to a
# model or a dag changes no image and recreates no container
FROM base AS pipeline-deps

COPY --from=venv-airflow /opt/venvs/airflow /opt/venvs/airflow
COPY --from=venv-dbt /opt/venvs/dbt /opt/venvs/dbt
COPY --from=dbt-packages /opt/dbt-packages /opt/dbt-packages

WORKDIR /usr/app

# compose gives the component, such as "scheduler" or "api-server"
ENTRYPOINT ["airflow"]

# prod's: pipeline-deps plus the code, the one copy of it
FROM pipeline-deps AS runtime

# at the paths the repo is mounted at in dev
COPY data_build_tool/ /usr/app/data_build_tool/
COPY airflow/ /usr/app/airflow/

# - dbt parse checks the project, so a release that does not parse never becomes an image. it connects to nothing,
#   but the profile needs every env var: placeholders, for this command only
# - its target and logs go to a folder removed at once: nothing reads them, each role writes its own (x-dbt-env)
RUN DBT_HOST=build DBT_PORT=0 DBT_DBNAME=build DBT_USER=build DBT_ENV_SECRET_PASSWORD=build TZ=Europe/Amsterdam \
        dbt parse --target-path /tmp/dbt-parse/target --log-path /tmp/dbt-parse/logs \
    && rm -rf /tmp/dbt-parse

# the web apps: the NiceGUI pages of the warehouse, without the code. dev's, with the repo mounted
FROM base AS webapps-deps

COPY --from=venv-webapps /opt/venvs/webapps /opt/venvs/webapps

# - PATH: python is the venv's
# - PYTHONPATH: the package in python/src runs without being installed, so in dev the mounted code runs
# - no __pycache__ in the mounted repo
ENV PATH=/opt/venvs/webapps/bin:$PATH \
    PYTHONPATH=/usr/app/python/src \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /usr/app

# serves on 0.0.0.0:8080, ui.run's defaults
ENTRYPOINT ["python", "python/src/webapps/main.py"]

# prod's: webapps-deps plus the code
FROM webapps-deps AS webapps

COPY python/src/webapps/ ./python/src/webapps/

# dev: the dev container, from the same venv stages as the other images, plus pytest and sqlfluff
# - not from pipeline-deps: its venvs come from the stages with the dev tools
# - node, Claude Code and pwsh come from the features of .devcontainer/dev/devcontainer.json
FROM base AS dev

# the postgres image compose runs, such as postgres:18@sha256:...: x-postgres-image in docker/compose.yaml, the one
# place its version is written. the client below takes its major version from it, between postgres: and the digest
ARG POSTGRES_IMAGE

# the system tools, in one layer:
# - libatomic1: node needs it, and the slim image lacks it
# - curl and ca-certificates: to fetch the signing key of postgresql's package source
# - git: the dev container's
# - psql, pg_dump and pg_restore at the server's major version, from postgresql's package source: debian has only 17
RUN test -n "$POSTGRES_IMAGE" || { echo "build arg POSTGRES_IMAGE missing: build through compose"; exit 1; } \
    && postgres_major="${POSTGRES_IMAGE#postgres:}" \
    && postgres_major="${postgres_major%%@*}" \
    && apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 curl ca-certificates git \
    && install -d /usr/share/postgresql-common/pgdg \
    && curl --fail -sSo /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc https://www.postgresql.org/media/keys/ACCC4CF8.asc \
    && . /etc/os-release \
    && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt $VERSION_CODENAME-pgdg main" \
        > /etc/apt/sources.list.d/pgdg.list \
    && apt-get update \
    && apt-get install -y --no-install-recommends "postgresql-client-${postgres_major}" \
    && rm -rf /var/lib/apt/lists/*

COPY --from=venv-airflow-pytest /opt/venvs/airflow /opt/venvs/airflow
COPY --from=venv-dbt-sqlfluff /opt/venvs/dbt /opt/venvs/dbt
COPY --from=venv-webapps-pytest /opt/venvs/webapps /opt/venvs/webapps
COPY --from=venv-tools /opt/venvs/tools /opt/venvs/tools
COPY --from=dbt-packages /opt/dbt-packages /opt/dbt-packages
# uv: compiles the requirements files into their lock files, and inspects a venv (uv pip list --python ...)
COPY --from=uv /uv /uvx /usr/local/bin/

# webapps first, so "python" and "pytest" are the web apps'. each tool still runs with its own venv's python
ENV PATH=/opt/venvs/webapps/bin:/opt/venvs/tools/bin:$PATH

# - LANG: the slim image sets no locale, so psql, perl and less would fall back to ascii
# - PYTHONPATH: the packages in python/src run without being installed
# - no __pycache__ in the mounted repo
ENV LANG=C.UTF-8 \
    PYTHONPATH=/usr/app/python/src \
    PYTHONDONTWRITEBYTECODE=1

WORKDIR /usr/app

# nothing to run: the container stays up while the dev container is open
CMD ["sleep", "infinity"]
