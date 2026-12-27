"""The rows warn_overwritten_rows returns are not failures: they are the rows the load would replace, whose question
Submit asks."""

import asyncio
import json
from collections.abc import Mapping, Sequence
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
    Severity,
)
from _shared.core.warehouse.draft_check.failure_status import FailureStatus
from _shared.core.warehouse.draft_check.failures_feedback_draft import FailuresFeedbackDraft
from _shared.core.warehouse.draft_check.failures_feedback_lineage import FailuresFeedbackLineage
from _shared.core.warehouse.draft_check.failures_feedback_row import FailuresFeedbackRow

OVERWRITE_TEST = "warn_overwritten_rows"
# a draft row's record_index, as staging reads a draft
_ROW_ID = "row_id"
_LOCAL_DATE = "local_date"


class DraftCheckError(RuntimeError): ...


@dataclass
class DraftCheck:
    failures_rows: list[FailuresFeedbackRow] = field(default_factory=list)
    failures_draft: list[FailuresFeedbackDraft] = field(default_factory=list)
    overwritten: dict[int, str | None] = field(default_factory=dict)

    def passes(self) -> bool:
        return not any(failure.status == FailureStatus.FAIL for failure in [*self.failures_rows, *self.failures_draft])

    def get_overwritten_days(self) -> list[str]:
        return sorted({day for day in self.overwritten.values() if day})


async def check_draft(draft: Draft) -> DraftCheck:
    try:
        compiled_tests = await asyncio.to_thread(compiled_draft_tests.get_compiled_draft_tests, draft.DATASET)
        draft_rows = {index: asdict(row) for index, row in enumerate(draft.read_rows())}
        parameters = {"draft": make_draft_parameter(draft_rows)}
        rows = await asyncio.to_thread(databricks_api.query, make_statement(compiled_tests), None, parameters)
    except (DatabricksApiError, CompiledDraftTestsError, DatabaseError, DraftEmptiedError) as error:
        raise DraftCheckError(str(error)) from error
    return read_check(compiled_tests, rows, draft_rows)


def make_draft_parameter(draft_rows: dict[int, dict[str, str]]) -> str:
    """As staging reads it with the var draft (data_build_tool/macros/select_staging_input.sql)."""
    return json.dumps([{RECORD_INDEX: str(index)} | row for index, row in draft_rows.items()])


def make_statement(compiled_tests: CompiledDraftTests) -> str:
    """A null kept in the json: a missing value is what most tests judge. Each test in a subquery: it may start with
    its own with."""
    return "\nunion all\n".join(
        f"select {place} as test_place, to_json(struct(*), map('ignoreNullFields', 'false')) as failing_row\n"
        f"from (\n{test.sql}\n) as test_{place}"
        for place, test in enumerate(compiled_tests.tests)
    )


def read_check(
    compiled_tests: CompiledDraftTests,
    rows: Sequence[Mapping[str, str | None]],
    draft_rows: dict[int, dict[str, str]],
) -> DraftCheck:
    check = DraftCheck()
    whole: set[int] = set()
    try:
        for row in rows:
            test_place, failing_row = row["test_place"], row["failing_row"]
            if test_place is None or failing_row is None:
                raise ValueError("a null test_place or failing_row")
            place = int(test_place)
            test = compiled_tests.tests[place]
            values = json.loads(failing_row)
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
    """None for a row that names no row of the draft, such as a row count's."""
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
    return FailureStatus.FAIL if test.severity == Severity.ERROR else FailureStatus.WARN
