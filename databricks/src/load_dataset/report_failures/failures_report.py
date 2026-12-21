# what a load sends back to the webapp that sent its file: its state, and what audit found in it
# - a failing record is named by its row_id, and placed by its record_index: its place in the web app's draft, the
#   source's to give. none for a file placed by hand, as bronze does not number a file's rows
# - audit's failures only: the queries keep the tests of stg_<dataset>
import json
from itertools import groupby
from operator import itemgetter
from pathlib import Path
from typing import Any, TypedDict

from pyspark.sql import SparkSession

from staging_lineage import get_staging_lineage


def _read_query(name: str) -> str:
    # a query from sql/<name>.sql next to this module
    return (Path(__file__).parent / "sql" / f"{name}.sql").read_text(encoding="utf-8")


_LOAD_STATE = _read_query("load_state")
_FAILURES_LOAD = _read_query("failures_load")
_FAILURES_ROWS = _read_query("failures_rows")
_STAGING_VIEW = _read_query("staging_view")

# the load metadata columns (docs/GLOSSARY.md): every bronze table declares them, the source never sends them
# - the same list as ingest's (ingest_delivery.py) and the load_metadata_columns var (data_build_tool/dbt_project.yml)
_LOAD_METADATA_COLUMNS = ("row_id", "load_id")

# the test that warns on a row replacing a silver row with the same unique_key
_OVERWRITTEN_ROWS_TEST = "warn_overwritten_rows"


# the json, outside in: a report holds the load's failures and its records, a record holds its row failures, a row
# failure its fields


class LoadFailure(TypedDict):
    # a test of the load as a whole (ctl_failures__load): nothing to highlight
    status: str
    description: str


class FailureField(TypedDict):
    # a staging column a test names, in one record
    # - value: as staging judged it, after the cast
    # - sent: each file column it comes from (the lineage) → the text the file sent, empty for one made from no file
    #   column
    value: Any
    sent: dict[str, str | None]


class RowFailure(TypedDict):
    # a test that failed or warned on one record (ctl_failures__rows)
    # - fields: each staging column the test names → its value and the text it comes from
    # - fields none: the test names no column, the whole row
    status: str
    description: str
    fields: dict[str, FailureField] | None


class RecordFailures(TypedDict):
    # one record of the file and every test that failed or warned on it
    # - record_index: its place in the web app's draft, 0 for the first: the grid row it shows on. none for a file
    #   placed by hand
    row_id: str
    record_index: int | None
    failures: list[RowFailure]


class FailuresReport(TypedDict):
    load_id: str
    dataset: str
    state: str
    state_description: str | None
    # the load's rows that replace a silver row with the same unique_key. 0 when no test ran
    replaced_rows: int
    # when the state was written to ctl_loads, iso 8601 with its offset: text, as json has no time type
    recorded_at: str
    failures_load: list[LoadFailure]
    failures_rows: list[RecordFailures]


def _get_values(row: dict[str, Any] | None, columns: list[str], row_name: str) -> dict[str, Any]:
    # each column → its value in row, in the columns' order
    # - strict: a missing column raises, so a null in the json is always a real null
    missing = [column for column in columns if column not in (row or {})]
    if missing:
        raise KeyError(f"{row_name} has no {missing}: a test that does not return its fields")
    return {column: row[column] for column in columns}


def _make_field(failure: dict[str, Any], column: str, lineage: dict[str, list[str]]) -> FailureField:
    if column not in lineage:
        raise ValueError(f"field {failure['field']!r}: {column} is not a staging column {sorted(lineage)}")
    return FailureField(
        value=_get_values(failure["failing_row"], [column], "failing_row")[column],
        sent=_get_values(failure["source_row"], lineage[column], "source_row"),
    )


def _make_row_failure(failure: dict[str, Any], lineage: dict[str, list[str]]) -> RowFailure:
    # field: one staging column, or several joined by ", ". a test's columns are plain names, so the split is exact
    fields = None
    if failure["field"] is not None:
        fields = {column: _make_field(failure, column, lineage) for column in failure["field"].split(", ")}
    return RowFailure(status=failure["test_status"], description=failure["test_description"], fields=fields)


def group_by_record(row_failures: list[dict[str, Any]], lineage: dict[str, list[str]]) -> list[RecordFailures]:
    # one element per record, its failures inside
    # - groupby needs the rows sorted by record: the query orders them, fail before warn within one
    records = []
    for (row_id, record_index), failures in groupby(row_failures, key=itemgetter("row_id", "record_index")):
        failures_of_record = [_make_row_failure(failure, lineage) for failure in failures]
        records.append(RecordFailures(row_id=row_id, record_index=record_index, failures=failures_of_record))
    return records


def count_replaced_rows(row_failures: list[dict[str, Any]]) -> int:
    return len({failure["row_id"] for failure in row_failures if failure["test_name"] == _OVERWRITTEN_ROWS_TEST})


def _query(spark: SparkSession, text: str, parameters: dict[str, str]) -> list[dict[str, Any]]:
    return [row.asDict() for row in spark.sql(text, args=parameters).collect()]


def _read_lineage(spark: SparkSession, schema_prefix: str, dataset: str) -> dict[str, list[str]]:
    # - the view is the load's: one load runs at a time, and audit made it
    found = _query(spark, _STAGING_VIEW, {"schema_prefix": schema_prefix, "dataset": dataset})
    if not found or found[0]["view_definition"] is None:
        raise RuntimeError(f"no text of the view stg_{dataset}: only its owner can read it")
    (view,) = found
    file_columns = [column for column in view["bronze_columns"] if column not in _LOAD_METADATA_COLUMNS]
    return get_staging_lineage(view["view_definition"], view["bronze_columns"], file_columns)


def make_report(spark: SparkSession, schema_prefix: str, load_id: str) -> FailuresReport:
    # the load's state when the run ends, and what audit found in it
    # - a load not in ctl_loads raises: ingest broke before recording it, there is nothing to report
    parameters = {"schema_prefix": schema_prefix, "load_id": load_id}
    loads = _query(spark, _LOAD_STATE, parameters)
    if not loads:
        raise RuntimeError(f"load {load_id}: not in ctl_loads, nothing to report")
    (load,) = loads
    load_failures = _query(spark, _FAILURES_LOAD, parameters)
    row_failures = _query(spark, _FAILURES_ROWS, parameters)
    # the rows as json objects, stored as text in the warehouse. source_row is null for a row not in bronze
    for failure in row_failures:
        for row_name in ("failing_row", "source_row"):
            if failure[row_name] is not None:
                failure[row_name] = json.loads(failure[row_name])

    # the lineage only when a failure names a field
    lineage = {}
    if any(failure["field"] is not None for failure in row_failures):
        lineage = _read_lineage(spark, schema_prefix, load["dataset"])

    report = FailuresReport(
        load_id=load["load_id"],
        dataset=load["dataset"],
        state=load["state"],
        state_description=load["state_description"],
        replaced_rows=count_replaced_rows(row_failures),
        recorded_at=load["recorded_at"],
        failures_load=[
            LoadFailure(status=failure["test_status"], description=failure["test_description"])
            for failure in load_failures
        ],
        failures_rows=group_by_record(row_failures, lineage),
    )
    print(
        f"load {load_id}: {report['state']}, {len(report['failures_load'])} load failures, "
        f"{len(report['failures_rows'])} records with failures"
    )
    return report
