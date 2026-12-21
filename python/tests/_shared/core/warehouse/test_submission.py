import asyncio
from dataclasses import dataclass
from datetime import date
from typing import ClassVar

import pytest

from _shared.core.draft import Draft
from _shared.core.warehouse import submission
from _shared.core.warehouse.databricks_api import DatabricksApiError, JobRun
from _shared.core.work_in_progress_row import WorkInProgressRow

TODAY = date(2026, 12, 21)
ENDED = JobRun(run_id=1, state="TERMINATED", task_states={}, task_run_ids={})
RUNNING = JobRun(run_id=2, state="RUNNING", task_states={}, task_run_ids={})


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


def _with_rows_of(walks, day: str) -> ReadingsDraft:
    walks.start("readings", "morning", day, [{"reading_status": "measured", "date_time": "", "room": "1.1", "ph": "6"}])
    return ReadingsDraft("morning", TODAY)


def _answer_runs(monkeypatch, run_or_error) -> list:
    asked = []

    async def find_latest_run(dataset, walk, since):
        asked.append((dataset, walk, since.date()))
        if isinstance(run_or_error, Exception):
            raise run_or_error
        return run_or_error

    monkeypatch.setattr(submission.load_dataset, "find_latest_run", find_latest_run)
    return asked


def test_a_draft_without_rows_is_started_today_without_asking_databricks(walks, monkeypatch):
    asked = _answer_runs(monkeypatch, None)
    draft = ReadingsDraft("morning", TODAY)
    asyncio.run(submission.open_draft(draft, TODAY))
    assert draft.get_day() == TODAY
    assert asked == []


def test_todays_rows_are_kept_without_asking_databricks(walks, monkeypatch):
    asked = _answer_runs(monkeypatch, ENDED)
    draft = _with_rows_of(walks, "2026-12-21")
    asyncio.run(submission.open_draft(draft, TODAY))
    assert draft.read_row(("1.1",)).ph == "6"
    assert asked == []


def test_rows_of_an_earlier_day_that_were_sent_are_started_again(walks, monkeypatch):
    asked = _answer_runs(monkeypatch, ENDED)
    draft = _with_rows_of(walks, "2026-12-19")
    asyncio.run(submission.open_draft(draft, TODAY))
    assert draft.get_day() == TODAY
    assert draft.read_row(("1.1",)).ph == ""
    assert asked == [("readings", "morning", date(2026, 12, 19))]


@pytest.mark.parametrize(
    "run_or_error", [None, RUNNING, DatabricksApiError("not reached")], ids=["never sent", "loading", "not reached"]
)
def test_rows_of_an_earlier_day_stay_unless_a_load_of_them_ended(walks, monkeypatch, run_or_error):
    _answer_runs(monkeypatch, run_or_error)
    draft = _with_rows_of(walks, "2026-12-19")
    asyncio.run(submission.open_draft(draft, TODAY))
    assert draft.get_day() == date(2026, 12, 19)
    assert draft.read_row(("1.1",)).ph == "6"
