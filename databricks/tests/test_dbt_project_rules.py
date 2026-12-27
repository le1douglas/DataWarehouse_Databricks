# the dbt project's rules (docs/CODING_STANDARDS.md) that dbt itself does not check, read from the project as dbt
# parses it, without a connection. not a dbt check: those run in every dbt build too, so one could stop a load
import json
import re
import subprocess
from pathlib import Path

import pytest

from check_table_columns import DDL, read_ddl_tables
from load_dataset.ingest.s1_check_request.check_request import LOAD_METADATA_COLUMNS

REPO = Path(__file__).parents[2]
PROJECT = "data_build_tool"

# what each folder of models may read
PARENTS_ALLOWED = {
    "staging": {"source bronze"},
    "silver": {"staging"},
    "ref": {"seeds", "ref"},
    "gold": {"silver", "ref", "gold"},
    "control": {"source control"},
}


@pytest.fixture(scope="module")
def manifest(tmp_path_factory) -> dict:
    target = tmp_path_factory.mktemp("dbt")
    parse = subprocess.run(
        ["dbt", "parse", "--target-path", str(target), "--log-path", str(target / "logs")],
        capture_output=True,
        text=True,
    )
    assert parse.returncode == 0, parse.stdout + parse.stderr
    return json.loads((target / "manifest.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def nodes(manifest) -> dict[str, dict]:
    return {key: node for key, node in manifest["nodes"].items() if node["package_name"] == PROJECT}


def list_models(nodes: dict[str, dict], folder: str) -> dict[str, dict]:
    models = {
        key: node
        for key, node in nodes.items()
        if node["resource_type"] == "model" and node["original_file_path"].startswith(f"models/{folder}/")
    }
    assert models, f"no model in models/{folder}: these tests would check nothing"
    return models


def list_data_tests(nodes: dict[str, dict]) -> list[dict]:
    data_tests = [node for node in nodes.values() if node["resource_type"] == "test"]
    assert data_tests, "no data test in the project: these tests would check nothing"
    return data_tests


def read_bronze_tables() -> dict[str, list[str]]:
    """Each dataset's columns, as bronze's DDL creates them."""
    bronze = "_bronze.brnz_"
    tables = read_ddl_tables(DDL.read_text(encoding="utf-8"))
    return {name.removeprefix(bronze): columns for name, columns in tables.items() if name.startswith(bronze)}


def remove_comments(sql: str) -> str:
    return re.sub(r"--.*", "", sql)


def list_keys(model: dict, key_type: str) -> list[dict]:
    return [constraint for constraint in model["constraints"] if constraint["type"] == key_type]


def test_every_gold_model_has_one_primary_key(nodes):
    wrong = [
        model["name"] for model in list_models(nodes, "gold").values() if len(list_keys(model, "primary_key")) != 1
    ]
    assert not wrong


def test_every_gold_foreign_key_has_a_relationships_test(nodes):
    # the same column, the same dim and the same column of it
    tested = {
        (
            data_test["attached_node"],
            data_test["column_name"],
            data_test["test_metadata"]["kwargs"]["to"].replace('"', "'"),
            data_test["test_metadata"]["kwargs"]["field"],
        )
        for data_test in list_data_tests(nodes)
        if data_test.get("test_metadata", {}).get("name") == "relationships_with_context"
    }
    foreign_keys = {
        (key, column, constraint["to"].replace('"', "'"), to_column)
        for key, model in list_models(nodes, "gold").items()
        for constraint in list_keys(model, "foreign_key")
        for column, to_column in zip(constraint["columns"], constraint["to_columns"], strict=True)
    }
    assert foreign_keys, "no foreign key in gold: this test would check nothing"
    assert not foreign_keys - tested


def test_every_staging_model_tests_that_row_id_is_unique(nodes):
    tested = {
        data_test["attached_node"]
        for data_test in list_data_tests(nodes)
        if data_test.get("column_name") == "row_id" and data_test["test_metadata"]["name"] == "unique_with_context"
    }
    assert not set(list_models(nodes, "staging")) - tested


def test_every_data_test_has_a_message(nodes):
    wrong = [
        data_test["name"]
        for data_test in list_data_tests(nodes)
        if not (data_test["config"].get("meta") or {}).get("description")
    ]
    assert not wrong


def test_every_dataset_has_all_its_parts(manifest, nodes):
    volumes = (REPO / "databricks/resources/warehouse.volumes.yml").read_text(encoding="utf-8")
    landing = r"^      name: (\w+)\n      catalog_name: .*\n      schema_name: \$\{resources\.schemas\.landing\.name\}$"
    datasets = {
        "bronze's DDL": set(read_bronze_tables()),
        "dbt's sources": {
            source["name"].removeprefix("brnz_")
            for source in manifest["sources"].values()
            if source["source_name"] == "bronze"
        },
        "landing volumes": set(re.findall(landing, volumes, re.MULTILINE)),
        "staging": {model["name"].removeprefix("stg_") for model in list_models(nodes, "staging").values()},
        "silver": {model["name"].removeprefix("slvr_") for model in list_models(nodes, "silver").values()},
    }
    every_dataset = set().union(*datasets.values())
    missing = {part: every_dataset - present for part, present in datasets.items() if every_dataset - present}
    assert not missing


def test_every_bronze_table_starts_with_the_load_metadata_columns():
    first = {dataset: tuple(columns[: len(LOAD_METADATA_COLUMNS)]) for dataset, columns in read_bronze_tables().items()}
    assert first == dict.fromkeys(first, LOAD_METADATA_COLUMNS)


def test_dbt_names_the_same_load_metadata_columns_as_ingest():
    project = (REPO / PROJECT / "dbt_project.yml").read_text(encoding="utf-8")
    [columns] = re.findall(r"^  load_metadata_columns: (\[.*\])$", project, re.MULTILINE)
    assert tuple(json.loads(columns)) == LOAD_METADATA_COLUMNS


@pytest.mark.parametrize("name", ["unique_business_key_in_load_and_silver", "warn_overwritten_rows"])
def test_every_staging_model_judges_the_load_against_silver(nodes, name):
    tested = {
        data_test["attached_node"]
        for data_test in list_data_tests(nodes)
        if data_test.get("test_metadata", {}).get("name") == name
    }
    assert not set(list_models(nodes, "staging")) - tested


# dbt itself refuses only a circle and a model that does not exist
@pytest.mark.parametrize("folder", PARENTS_ALLOWED)
def test_a_model_reads_only_the_layers_before_it(nodes, folder):
    wrong = []
    for model in list_models(nodes, folder).values():
        for parent in model["depends_on"]["nodes"]:
            if parent.startswith("source."):
                layer = f"source {parent.split('.')[2]}"
            else:
                path = nodes[parent]["original_file_path"].split("/")
                layer = path[1] if path[0] == "models" else path[0]
            if layer not in PARENTS_ALLOWED[folder]:
                wrong.append(f"{model['name']} reads {parent}")
    assert not wrong


def test_every_folder_of_models_has_its_rule():
    assert {path.name for path in (REPO / PROJECT / "models").iterdir() if path.is_dir()} == set(PARENTS_ALLOWED)


def test_silver_is_stagings_rows_unchanged():
    wrong = []
    for path in (REPO / PROJECT / "models/silver").glob("*.sql"):
        staging = path.stem.replace("slvr_", "stg_", 1)
        sql = remove_comments(path.read_text(encoding="utf-8"))
        if sql.split() != f'select * from {{{{ ref("{staging}") }}}}'.split():
            wrong.append(path.name)
    assert not wrong


# silver has no contract, so only this compares its yml with its columns, staging's
def test_every_silver_column_is_in_its_yml(nodes):
    staging = {
        model["name"].removeprefix("stg_"): set(model["columns"]) for model in list_models(nodes, "staging").values()
    }
    silver = {
        model["name"].removeprefix("slvr_"): set(model["columns"]) for model in list_models(nodes, "silver").values()
    }
    assert silver == staging


@pytest.mark.parametrize("folder", ["silver", "gold"])
def test_every_column_has_a_description(nodes, folder):
    wrong = [
        f"{model['name']}.{name}"
        for model in list_models(nodes, folder).values()
        for name, column in model["columns"].items()
        if not column["description"]
    ]
    assert not wrong


# databricks reads a bare decimal as decimal(10, 0): whole numbers, without an error
def test_every_decimal_has_its_size():
    bare_decimal = re.compile(
        r"(::\s*|\bas\s+|data_type:\s*|^\s+\w+:\s*)(decimal|numeric|dec)\b(?!\s*\()", re.IGNORECASE
    )
    wrong = [
        f"{path.relative_to(REPO)}:{number}"
        for path in sorted((REPO / PROJECT).rglob("*"))
        if path.suffix in (".sql", ".yml") and not {"target", "dbt_packages"} & set(path.relative_to(REPO).parts)
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if bare_decimal.search(re.sub(r"(--|#).*", "", line))
    ]
    assert not wrong


# utc's day, not the data's: gold's today converts current_timestamp() to the timezone var
def test_nothing_uses_current_date():
    wrong = [
        str(path.relative_to(REPO))
        for folder in ("models", "macros", "tests")
        for path in (REPO / PROJECT / folder).rglob("*.sql")
        if re.search(r"\b(current_date|curdate)\b", remove_comments(path.read_text(encoding="utf-8")), re.IGNORECASE)
    ]
    assert not wrong


# a power bi project is its .pbip file: the folders next to it are its parts
def test_every_report_is_an_exposure(manifest):
    files = [path for path in (REPO / "analytics").iterdir() if path.is_file() and path.name[0] not in "~."]
    reports = {path.relative_to(REPO).as_posix() for path in files}
    exposed = {exposure["config"].get("meta", {}).get("file") for exposure in manifest["exposures"].values()}
    assert reports == exposed
