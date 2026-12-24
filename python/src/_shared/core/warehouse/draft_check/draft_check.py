"""A draft checked at Submit, before anything is sent: every data test of its dataset's staging
(compiled_draft_tests.py), run on the draft's rows in one query on the SQL warehouse, the warehouse's own rules on its
own engine. Only a draft that passes is loaded; the load judges it again with the same rules.

- one statement: each test's compiled sql as it is, each row it returns as one json value, beside the test's place,
  all of them joined with union all. the same shape for every test, whatever it selects
- the draft's rows as the page reads them, given as the parameter :draft, json (make_draft_parameter): the warehouse
  reads no table of the web apps, and the check judges the rows the page holds
- each row a test returns that carries a row_id of the draft, its record_index: a failure of that row, on the cells
  its columns come from (FailuresFeedbackRow). any other row, such as a row count's: a failure of the draft as a whole
- the rows warn_overwritten_rows returns are not failures: the rows the load would replace in silver, whose question
  Submit asks
- DraftCheckError when it cannot run: Databricks not reached, the compiled tests not read, a test that errors. Submit
  then sends nothing
"""

import asyncio
import json
from dataclasses import asdict, dataclass, field
from typing import Any

from _shared.core import databricks_api
from _shared.core.databricks_api import DatabricksApiError
from _shared.core.draft import Draft, DraftEmptiedError
from _shared.core.lakebase.draft_rows import RECORD_INDEX
from _shared.core.lakebase.lakebase_connection import DatabaseError
from _shared.core.warehouse.draft_check import compiled_draft_tests
from _shared.core.warehouse.draft_check.compiled_draft_tests import (
    CompiledDraftTest,
    CompiledDraftTests,
    CompiledDraftTestsError,
)
from _shared.core.warehouse.draft_check.failure_status import FailureStatus
from _shared.core.warehouse.draft_check.failures_feedback_draft import FailuresFeedbackDraft
from _shared.core.warehouse.draft_check.failures_feedback_lineage import FailuresFeedbackLineage
from _shared.core.warehouse.draft_check.failures_feedback_row import FailuresFeedbackRow

# the test of the rows silver has for the same business key: their replacement is the load's allow_overwrite,
# Submit's question (data_build_tool/tests/generic/warn_overwritten_rows.sql)
OVERWRITE_TEST = "warn_overwritten_rows"
# the column of a row the test returned that names it: staging's row_id, a draft row's record_index
_ROW_ID = "row_id"
# the column of the day of a row, in staging: the days a load would overwrite
_LOCAL_DATE = "local_date"
# a test's severity that refuses a load
_ERROR = "error"


class DraftCheckError(RuntimeError):
    """The draft could not be checked: its message says why."""


@dataclass
class DraftCheck:
    """What the check of a draft found.

    - failures_rows: each failure on a row of the draft
    - failures_draft: each failure of the draft as a whole
    - overwritten: the record_index of each row the load would replace in silver, and its day
    """

    failures_rows: list[FailuresFeedbackRow] = field(default_factory=list)
    failures_draft: list[FailuresFeedbackDraft] = field(default_factory=list)
    overwritten: dict[int, str | None] = field(default_factory=dict)

    def passes(self) -> bool:
        """No test of severity error failed: the draft may be sent."""
        return not any(failure.status == FailureStatus.FAIL for failure in [*self.failures_rows, *self.failures_draft])

    def get_overwritten_days(self) -> list[str]:
        """The days of the rows the load would replace, each once, in order."""
        return sorted({day for day in self.overwritten.values() if day})


async def check_draft(draft: Draft) -> DraftCheck:
    """The draft as it is in the web apps' database, judged by its dataset's tests, its rows read once and sent with
    the statement, the calls to Databricks in a thread each, as the client blocks.

    - DraftCheckError: it could not be checked
    """
    try:
        compiled_tests = await asyncio.to_thread(compiled_draft_tests.get_compiled_draft_tests, draft.DATASET)
        # a row's place in the draft is its record_index (Draft.read_rows)
        draft_rows = {index: asdict(row) for index, row in enumerate(draft.read_rows())}
        parameters = {"draft": make_draft_parameter(draft_rows)}
        rows = await asyncio.to_thread(databricks_api.query, make_statement(compiled_tests), None, parameters)
    except (DatabricksApiError, CompiledDraftTestsError, DatabaseError, DraftEmptiedError) as error:
        raise DraftCheckError(str(error)) from error
    return read_check(compiled_tests, rows, draft_rows)


def make_draft_parameter(draft_rows: dict[int, dict[str, str]]) -> str:
    """The draft's rows as staging reads them with the var draft (data_build_tool/macros/select_staging_input.sql): a
    json array, each row its record_index, as text, then its columns, every value text."""
    return json.dumps([{RECORD_INDEX: str(index)} | row for index, row in draft_rows.items()])


def make_statement(compiled_tests: CompiledDraftTests) -> str:
    """Every test's sql, each row it returns as json beside the test's place in compiled_tests.tests, joined with
    union all.

    - a null kept as null in the json: a missing value is what most tests judge
    - the test's sql as dbt compiled it, in a subquery: it may start with its own with, staging's
    """
    return "\nunion all\n".join(
        f"select {place} as test_place, to_json(struct(*), map('ignoreNullFields', 'false')) as failing_row\n"
        f"from (\n{test.sql}\n) as test_{place}"
        for place, test in enumerate(compiled_tests.tests)
    )


def read_check(
    compiled_tests: CompiledDraftTests, rows: list[dict[str, str | None]], draft_rows: dict[int, dict[str, str]]
) -> DraftCheck:
    """The check from the statement's rows (make_statement) and the draft's rows by record_index, each its draft
    columns → its text.

    - a test that returned no row passed: it is not here
    - a row with a row_id that is a draft row's: on that row. any other: the draft as a whole, once per test
    - DraftCheckError: a row not shaped as make_statement makes it
    """
    check = DraftCheck()
    whole: set[int] = set()
    try:
        for row in rows:
            place = int(row["test_place"])
            test = compiled_tests.tests[place]
            values = json.loads(row["failing_row"])
            record_index = _read_record_index(values, draft_rows)
            if test.name == OVERWRITE_TEST and record_index is not None:
                check.overwritten[record_index] = values.get(_LOCAL_DATE)
            elif record_index is not None:
                check.failures_rows.append(
                    _make_row_failure(test, compiled_tests, values, draft_rows[record_index], record_index)
                )
            elif place not in whole:
                whole.add(place)
                check.failures_draft.append(
                    FailuresFeedbackDraft(status=_read_status(test), description=test.description)
                )
    except (KeyError, IndexError, TypeError, ValueError) as error:
        raise DraftCheckError(f"the check's result could not be read: {error!r}") from error
    check.failures_rows.sort(key=lambda failure: failure.record_index)
    return check


def _read_record_index(values: dict[str, Any], draft_rows: dict[int, dict[str, str]]) -> int | None:
    """The draft row a test's row names by its row_id, or None for a row that names none, such as a row count's."""
    row_id = values.get(_ROW_ID)
    if not isinstance(row_id, str) or not row_id.isdigit() or int(row_id) not in draft_rows:
        return None
    return int(row_id)


def _make_row_failure(
    test: CompiledDraftTest,
    compiled_tests: CompiledDraftTests,
    values: dict[str, Any],
    draft_row: dict[str, str],
    record_index: int,
) -> FailuresFeedbackRow:
    """A failure of the row: each staging column the test names, its value as staging judged it and the draft's
    cells it comes from, the draft's own columns only, in the draft's order."""
    return FailuresFeedbackRow(
        record_index=record_index,
        status=_read_status(test),
        description=test.description,
        fields={
            column: FailuresFeedbackLineage(
                value=values.get(column),
                sent={
                    source: text
                    for source, text in draft_row.items()
                    if source in compiled_tests.lineage.get(column, ())
                },
            )
            for column in test.columns
        },
    )


def _read_status(test: CompiledDraftTest) -> FailureStatus:
    """A failure's status: fail for a test that refuses a load, warn for one that only warns."""
    return FailureStatus.FAIL if test.severity == _ERROR else FailureStatus.WARN
