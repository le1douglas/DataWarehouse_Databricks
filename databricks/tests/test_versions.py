# the versions written in more than one file, which move together
import re
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
BUNDLE = "databricks/databricks.yml"
DATABRICKS_LOCK = "docker/pipeline/requirements-databricks.txt"
DBT_LOCK = "docker/pipeline/requirements-dbt.txt"
DOCKERFILE = "docker/Dockerfile"
WORKFLOWS = [".github/workflows/ci.yml", ".github/workflows/deploy.yml"]


def find_version(file: str, pattern: str) -> str:
    found = re.findall(pattern, (REPO / file).read_text(encoding="utf-8"), re.MULTILINE)
    assert len(found) == 1, f"{file}: {len(found)} matches of {pattern}, one expected"
    return found[0]


@pytest.mark.parametrize(
    ("variable", "lock", "package"),
    [
        ("dbt_version", DBT_LOCK, "dbt"),
        ("databricks_sdk_version", DATABRICKS_LOCK, "databricks-sdk"),
        ("psycopg_version", DATABRICKS_LOCK, "psycopg"),
    ],
)
def test_the_jobs_install_the_locks_versions(variable, lock, package):
    in_bundle = find_version(BUNDLE, rf"^  {variable}:\n    description: .*\n    default: (\S+)$")
    assert in_bundle == find_version(lock, rf"^{package}==(\S+)$")


def test_the_jobs_psycopg_is_the_web_apps():
    in_web_apps = find_version("python/uv.lock", r'^name = "psycopg"\nversion = "(.+)"$')
    assert find_version(DATABRICKS_LOCK, r"^psycopg==(\S+)$") == in_web_apps


@pytest.mark.parametrize("workflow", WORKFLOWS)
def test_github_runs_the_dev_containers_databricks_cli(workflow):
    in_image = find_version(DOCKERFILE, r"^ARG DATABRICKS_CLI_VERSION=(\S+)$")
    assert find_version(workflow, r"databricks/setup-cli@\w+ # v(\S+)$") == in_image
    assert find_version(workflow, r"^ +version: (\S+)$") == in_image


def test_ci_checks_the_diagram_with_the_viewers_version():
    image = r"structurizr/structurizr:([\d.]+)"
    assert find_version(".github/workflows/ci.yml", image) == find_version("docker/compose.yaml", image)
