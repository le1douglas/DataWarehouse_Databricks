# what a load sends back to the webapp that sent its file: the json of load_dataset's task report_failures, its xcom
# - imported as utils.failures_feedback.failures_report: the dags folder is on the python path
# - a failing record is named by its row_id, and placed by its record_index: its place in the web app's draft, the
#   source's to give. none for a file placed by hand, as bronze does not number a file's rows
# - audit's failures only: the queries keep the tests of stg_<dataset>
import json
from itertools import groupby
from operator import itemgetter
from typing import Any, TypedDict

from utils.control.load_descriptions import read_audit_results
from utils.database import connect, query, read_query
from utils.failures_feedback.lineage import get_field_cells, read_staging_lineage, split_field

# the queries, in sql/ next to this file
_LOAD_STATE = read_query(__file__, "load_state")
_FAILURES_LOAD = read_query(__file__, "failures_load")
_FAILURES_ROWS = read_query(__file__, "failures_rows")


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
    sent: dict[str, str]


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
    # the load's rows that replace a silver row with the same unique_key: the count state_description gives too, from
    # the same query (read_audit_results). 0 when no test ran
    replaced_rows: int
    # when the state was written to ctl_loads, iso 8601 with its offset: text, as json has no time type
    recorded_at: str
    failures_load: list[LoadFailure]
    failures_rows: list[RecordFailures]


def _get_values(row: dict[str, Any], columns: list[str] | tuple[str, ...], row_name: str) -> dict[str, Any]:
    # each column → its value in row, in the columns' order
    # - strict: a missing column raises, so a null in the json is always a real null
    missing = [column for column in columns if column not in row]
    if missing:
        raise KeyError(f"{row_name} has no {missing}: a test that does not return its fields")
    return {column: row[column] for column in columns}


def _make_load_failure(failure: dict[str, Any]) -> LoadFailure:
    return LoadFailure(status=failure["test_status"], description=failure["test_description"])


def _make_field(failure: dict[str, Any], column: str, lineage: dict[str, tuple[str, ...]]) -> FailureField:
    (value,) = _get_values(failure["failing_row"], [column], "failing_row").values()
    sent = _get_values(failure["source_row"], get_field_cells(column, lineage), "source_row")
    return FailureField(value=value, sent=sent)


def _make_row_failure(failure: dict[str, Any], lineage: dict[str, tuple[str, ...]]) -> RowFailure:
    fields = None
    if failure["field"] is not None:
        fields = {column: _make_field(failure, column, lineage) for column in split_field(failure["field"])}
    return RowFailure(status=failure["test_status"], description=failure["test_description"], fields=fields)


def _group_by_record(row_failures: list[dict[str, Any]], lineage: dict[str, tuple[str, ...]]) -> list[RecordFailures]:
    # one element per record, its failures inside
    # - groupby needs the rows sorted by record: the query orders them, fail before warn within one
    records = []
    for (row_id, record_index), failures in groupby(row_failures, key=itemgetter("row_id", "record_index")):
        failures_of_record = [_make_row_failure(failure, lineage) for failure in failures]
        records.append(RecordFailures(row_id=row_id, record_index=record_index, failures=failures_of_record))
    return records


def make_report(load_id: str) -> FailuresReport:
    # the load's state when the run ends, and what audit found in it
    # - a load not in ctl_loads raises: ingest broke before recording it, there is nothing to report
    parameters = {"load_id": load_id}
    with connect() as connection:
        loads = query(connection, _LOAD_STATE, parameters)
        load_failures = query(connection, _FAILURES_LOAD, parameters)
        row_failures = query(connection, _FAILURES_ROWS, parameters)
        audit_results = read_audit_results(connection, load_id)
    if not loads:
        raise RuntimeError(f"load {load_id}: not in ctl_loads, nothing to report")
    (load,) = loads
    # the rows as json objects, stored as text in the warehouse. source_row is null for a row not in bronze
    for failure in row_failures:
        for row_name in ("failing_row", "source_row"):
            if failure[row_name] is not None:
                failure[row_name] = json.loads(failure[row_name])

    # the lineage only when a failure names a field: it reads the compiled staging sql and the database
    lineage = {}
    if any(failure["field"] is not None for failure in row_failures):
        lineage = read_staging_lineage(load["dataset"])

    report = FailuresReport(
        load_id=load["load_id"],
        dataset=load["dataset"],
        state=load["state"],
        state_description=load["state_description"],
        replaced_rows=audit_results["replaced_rows"],
        recorded_at=load["recorded_at"].isoformat(),
        failures_load=[_make_load_failure(failure) for failure in load_failures],
        failures_rows=_group_by_record(row_failures, lineage),
    )
    print(
        f"load {load_id}: {report['state']}, {len(report['failures_load'])} load failures, "
        f"{len(report['failures_rows'])} records with failures"
    )
    return report
