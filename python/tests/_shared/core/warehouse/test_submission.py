import asyncio
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import ClassVar

import pytest

from _shared.core.draft import Draft
from _shared.core.warehouse import submission
from _shared.core.warehouse.databricks_api import DatabricksApiError, JobRun
from _shared.core.work_in_progress_row import WorkInProgressRow

TODAY = date(2026, 12, 21)
# a run started yesterday evening, in the data's timezone: 2026-12-20 23:30 in Amsterdam
YESTERDAY_EVENING = datetime(2026, 12, 20, 22, 30, tzinfo=UTC)
# a run started early today, in the data's timezone, though still yesterday in UTC: 2026-12-21 00:30 in Amsterdam
EARLY_TODAY = datetime(2026, 12, 20, 23, 30, tzinfo=UTC)


@dataclass
class Reading(WorkInProgressRow):
    KEY_COLUMNS: ClassVar[tuple[str, ...]] = ("room",)

    room: str
    ph: str


class ReadingsDraft(Draft[Reading]):
    DATASET = "readings"
    ROW = Reading

    def get_keys(self):
        return [("1.1",)]


def _with_rows(walks, last_run_id: int | None = None) -> ReadingsDraft:
    walks.start("readings", "morning", [{"reading_status": "measured", "date_time": "", "room": "1.1", "ph": "6"}])
    if last_run_id is not None:
        walks.write_last_run_id("readings", "morning", last_run_id)
    return ReadingsDraft("morning")


def _answer_runs(monkeypatch, run_or_error) -> list:
    asked = []

    async def get_run(run_id):
        asked.append(run_id)
        if isinstance(run_or_error, Exception):
            raise run_or_error
        return run_or_error

    monkeypatch.setattr(submission.load_dataset, "get_run", get_run)
    return asked


def _run(state: str, start_time: datetime) -> JobRun:
    return JobRun(run_id=1, state=state, task_states={}, start_time=start_time)


def test_a_draft_without_rows_is_started_without_asking_databricks(walks, monkeypatch):
    asked = _answer_runs(monkeypatch, None)
    draft = ReadingsDraft("morning")
    asyncio.run(submission.open_draft(draft, TODAY))
    assert draft.read_row(("1.1",)).ph == ""
    assert asked == []


def test_rows_never_sent_are_kept_without_asking_databricks(walks, monkeypatch):
    asked = _answer_runs(monkeypatch, None)
    draft = _with_rows(walks)
    asyncio.run(submission.open_draft(draft, TODAY))
    assert draft.read_row(("1.1",)).ph == "6"
    assert asked == []


def test_rows_whose_run_ended_and_started_before_today_are_started_again(walks, monkeypatch):
    asked = _answer_runs(monkeypatch, _run("TERMINATED", YESTERDAY_EVENING))
    draft = _with_rows(walks, last_run_id=1)
    asyncio.run(submission.open_draft(draft, TODAY))
    assert draft.read_row(("1.1",)).ph == ""
    assert draft.read_last_run_id() is None
    assert asked == [1]


@pytest.mark.parametrize(
    "run_or_error",
    [
        _run("TERMINATED", EARLY_TODAY),
        _run("RUNNING", YESTERDAY_EVENING),
        DatabricksApiError("not reached"),
    ],
    ids=["sent today", "loading", "not reached"],
)
def test_sent_rows_stay_unless_their_run_ended_and_started_before_today(walks, monkeypatch, run_or_error):
    _answer_runs(monkeypatch, run_or_error)
    draft = _with_rows(walks, last_run_id=1)
    asyncio.run(submission.open_draft(draft, TODAY))
    assert draft.read_row(("1.1",)).ph == "6"
    assert draft.read_last_run_id() == 1


def test_a_started_load_saves_its_run_id(walks, monkeypatch):
    async def start_run(dataset, walk, allow_overwrite):
        return 42

    monkeypatch.setattr(submission.load_dataset, "start_run", start_run)
    draft = _with_rows(walks)
    assert asyncio.run(submission.start_load(draft, allow_overwrite=False)) == 42
    assert draft.read_last_run_id() == 42
