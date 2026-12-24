"""Read once per process: a setup_warehouse that compiled them again is read at the server's next start."""

import asyncio
import json
import logging
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from functools import cache
from typing import Any

from _shared.core import databricks_api
from _shared.core.databricks_api import DatabricksApiError
from _shared.settings import CATALOG

logger = logging.getLogger(__name__)

_VOLUME = f"/Volumes/{CATALOG}/{CATALOG}_control/webapps_tests"
_MANIFEST = f"{_VOLUME}/target/manifest.json"
_LINEAGE = f"{_VOLUME}/info_schema/v1/dbt.column_lineage.parquet"
# from a source's column only, as bronze is staging's source
_LINEAGE_QUERY = """
select
    lineage.child_node_unique_id,
    lineage.child_column_name,
    lineage.parent_column_name
from read_files(:path, format => 'parquet') as lineage
where lineage.parent_node_unique_id like 'source.%'
"""


class CompiledDraftTestsError(RuntimeError): ...


class Severity(StrEnum):
    ERROR = "error"
    WARN = "warn"


@dataclass(frozen=True)
class CompiledDraftTest:
    """columns: the staging columns it names, its column and any argument that is one, in staging's order."""

    name: str
    sql: str
    description: str
    severity: Severity
    columns: tuple[str, ...]


@dataclass(frozen=True)
class CompiledDraftTests:
    """lineage: a column made from none, such as one ingest gives, is not in it."""

    tests: tuple[CompiledDraftTest, ...]
    lineage: dict[str, tuple[str, ...]]


def get_compiled_draft_tests(dataset: str) -> CompiledDraftTests:
    manifest, lineage = _read_artifacts()
    return read_compiled_draft_tests(manifest, lineage, dataset)


async def read_ahead() -> None:
    try:
        await asyncio.to_thread(_read_artifacts)
    except (DatabricksApiError, CompiledDraftTestsError) as error:
        logger.warning("the compiled tests of a draft not read at the start, read again at Submit: %r", error)


def read_compiled_draft_tests(
    manifest: dict[str, Any], lineage: Sequence[Mapping[str, str | None]], dataset: str
) -> CompiledDraftTests:
    """A test of stg_<dataset> is one that depends on its node, whatever else it reads, such as ref_rooms."""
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
    # ValueError: a severity dbt does not write
    except (KeyError, StopIteration, TypeError, ValueError) as error:
        raise CompiledDraftTestsError(f"no compiled tests of {dataset} in {_MANIFEST}: {error!r}") from error
    if not tests:
        raise CompiledDraftTestsError(f"no compiled tests of {dataset} in {_MANIFEST}")
    sources: dict[str, list[str]] = {}
    for row in lineage:
        if row["child_node_unique_id"] == staging_id:
            column, source = row["child_column_name"], row["parent_column_name"]
            if column is None or source is None:
                raise CompiledDraftTestsError(f"a column without a name in the lineage of {dataset} in {_LINEAGE}")
            sources.setdefault(column, []).append(source)
    return CompiledDraftTests(tests=tests, lineage={column: tuple(names) for column, names in sources.items()})


def _read_test(node: dict[str, Any], staging_columns: tuple[str, ...]) -> CompiledDraftTest:
    """compiled_code exists only for a node that compiled: a KeyError for one skipped."""
    arguments = node.get("test_metadata", {}).get("kwargs", {})
    named = {node.get("column_name")}
    for value in arguments.values():
        named.update(item for item in (value if isinstance(value, list) else [value]) if isinstance(item, str))
    return CompiledDraftTest(
        name=node.get("test_metadata", {}).get("name", node["name"]),
        sql=node["compiled_code"],
        description=node["config"].get("meta", {}).get("description") or node["name"],
        severity=Severity(str(node["config"].get("severity", "error")).lower()),
        columns=tuple(column for column in staging_columns if column in named),
    )


@cache
def _read_artifacts() -> tuple[dict[str, Any], list[dict[str, str | None]]]:
    try:
        manifest = json.loads(databricks_api.read_file(_MANIFEST))
    except ValueError as error:
        raise CompiledDraftTestsError(f"{_MANIFEST} is not json: {error}") from error
    lineage = databricks_api.query(_LINEAGE_QUERY, None, {"path": _LINEAGE})
    return manifest, lineage
