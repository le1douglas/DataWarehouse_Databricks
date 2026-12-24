"""The compiled tests of a dataset's draft: the warehouse's own data tests of staging, as setup_warehouse compiled
them for a draft into the volume webapps_tests (databricks/resources/setup_warehouse.job.yml), the web apps holding no
rule of their own. What draft_check.py runs at Submit.

- dbt's manifest (target/manifest.json): every test of stg_<dataset>, its compiled sql, staging inlined in it with the
  draft's rows a parameter, :draft, as json (data_build_tool/macros/select_staging_input.sql), its message
  (meta.description), its severity, and the staging columns it names
- dbt's column lineage of staging (info_schema/): each staging column → the bronze columns it is made from, which are
  the draft's, by name. read with a query on the SQL warehouse, which reads parquet itself
- read once per process, kept until the server stops: started in the background as the server starts (read_ahead).
  a setup_warehouse that compiled them again is read at the server's next start
- read failed: the call raises and nothing is kept, so the next call tries again. at the start, a warning logged
- nothing here names a test, a column or a dataset: each is read from the artifacts
"""

import asyncio
import json
import logging
from dataclasses import dataclass
from functools import cache
from typing import Any

from _shared.core import databricks_api
from _shared.core.databricks_api import DatabricksApiError
from _shared.settings import CATALOG

logger = logging.getLogger(__name__)

# the volume of the web apps' artifacts, the bundle's (databricks/databricks.yml)
_VOLUME = f"/Volumes/{CATALOG}/{CATALOG}_control/webapps_tests"
_MANIFEST = f"{_VOLUME}/target/manifest.json"
_LINEAGE = f"{_VOLUME}/info_schema/v1/dbt.column_lineage.parquet"
# each staging column → a bronze column it is made from: from a source's column only, as bronze is staging's source
_LINEAGE_QUERY = """
select
    lineage.child_node_unique_id,
    lineage.child_column_name,
    lineage.parent_column_name
from read_files(:path, format => 'parquet') as lineage
where lineage.parent_node_unique_id like 'source.%'
"""


class CompiledDraftTestsError(RuntimeError):
    """The compiled tests could not be read, or a dataset has none: its message says why."""


@dataclass(frozen=True)
class CompiledDraftTest:
    """A data test of staging, as compiled for a draft.

    - name: the test's own name, such as not_null_with_context or warn_overwritten_rows
    - sql: its compiled sql, staging inlined, :draft the draft's rows as json. returns the rows that fail it
    - description: its message, meta.description
    - severity: error or warn
    - columns: the staging columns it names, its column and any argument that is one, in staging's order
    """

    name: str
    sql: str
    description: str
    severity: str
    columns: tuple[str, ...]


@dataclass(frozen=True)
class CompiledDraftTests:
    """A dataset's compiled tests.

    - tests: every data test of stg_<dataset>
    - lineage: each staging column → the draft's columns it is made from, in no order. a column made from none, such
      as one ingest gives, is not in it
    """

    tests: tuple[CompiledDraftTest, ...]
    lineage: dict[str, tuple[str, ...]]


def get_compiled_draft_tests(dataset: str) -> CompiledDraftTests:
    """The compiled tests of the dataset's draft.

    - DatabricksApiError: the artifacts could not be read. CompiledDraftTestsError: not shaped as dbt writes them,
      or no test of stg_<dataset> in them
    """
    manifest, lineage = _read_artifacts()
    return read_compiled_draft_tests(manifest, lineage, dataset)


async def read_ahead() -> None:
    """The artifacts read and kept, in a thread, so no Submit waits for them. Not read: a warning logged, and the
    first Submit tries again."""
    try:
        await asyncio.to_thread(_read_artifacts)
    except (DatabricksApiError, CompiledDraftTestsError) as error:
        logger.warning("the compiled tests of a draft not read at the start, read again at Submit: %r", error)


def read_compiled_draft_tests(
    manifest: dict[str, Any], lineage: list[dict[str, str | None]], dataset: str
) -> CompiledDraftTests:
    """The compiled tests of the dataset, from dbt's manifest and the rows of its column lineage (_LINEAGE_QUERY).

    - a test of stg_<dataset>: one that depends on its node, whatever else it reads, such as ref_rooms
    - CompiledDraftTestsError: no such node, or no test of it, such as artifacts compiled before the dataset existed
    """
    try:
        staging_id = next(
            unique_id
            for unique_id, node in manifest["nodes"].items()
            if node["resource_type"] == "model" and node["name"] == f"stg_{dataset}"
        )
        staging_columns = tuple(manifest["nodes"][staging_id]["columns"])
        tests = tuple(
            _read_test(node, staging_columns)
            for node in manifest["nodes"].values()
            if node["resource_type"] == "test" and staging_id in node["depends_on"]["nodes"]
        )
    except (KeyError, StopIteration, TypeError) as error:
        raise CompiledDraftTestsError(f"no compiled tests of {dataset} in {_MANIFEST}: {error!r}") from error
    if not tests:
        raise CompiledDraftTestsError(f"no compiled tests of {dataset} in {_MANIFEST}")
    sources: dict[str, list[str]] = {}
    for row in lineage:
        if row["child_node_unique_id"] == staging_id:
            sources.setdefault(row["child_column_name"], []).append(row["parent_column_name"])
    return CompiledDraftTests(tests=tests, lineage={column: tuple(names) for column, names in sources.items()})


def _read_test(node: dict[str, Any], staging_columns: tuple[str, ...]) -> CompiledDraftTest:
    """A test's node of the manifest as a CompiledDraftTest.

    - its columns: its column_name, and every argument whose value is a staging column, or a list of them, such as
      column_A and column_B of a pair test, read from the test's own arguments, never from a list of tests
    - its sql: compiled_code, which dbt writes only for a compiled node: none for one compile skipped. a KeyError then
    """
    arguments = node.get("test_metadata", {}).get("kwargs", {})
    named = {node.get("column_name")}
    for value in arguments.values():
        named.update(item for item in (value if isinstance(value, list) else [value]) if isinstance(item, str))
    return CompiledDraftTest(
        name=node.get("test_metadata", {}).get("name", node["name"]),
        sql=node["compiled_code"],
        description=node["config"].get("meta", {}).get("description") or node["name"],
        severity=str(node["config"].get("severity", "error")).lower(),
        columns=tuple(column for column in staging_columns if column in named),
    )


@cache
def _read_artifacts() -> tuple[dict[str, Any], list[dict[str, str | None]]]:
    """The manifest and the lineage's rows, read at the first call of the process, kept after."""
    try:
        manifest = json.loads(databricks_api.read_file(_MANIFEST))
    except ValueError as error:
        raise CompiledDraftTestsError(f"{_MANIFEST} is not json: {error}") from error
    lineage = databricks_api.query(_LINEAGE_QUERY, None, {"path": _LINEAGE})
    return manifest, lineage
