import asyncio
from dataclasses import dataclass
from datetime import date
from typing import ClassVar

import pytest

from _shared.core.database.lakebase import DatabaseError
from _shared.core.draft import Draft
from _shared.core.warehouse import submission
from _shared.core.warehouse.databricks_api import DatabricksApiError
from _shared.core.work_in_progress_row import WorkInProgressRow

TODAY = date(2026, 12, 21)
YESTERDAY = date(2026, 12, 20)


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


def _with_rows(walks, submitted_on: date | None = None) -> ReadingsDraft:
    walks.start("readings", "morning", [{"reading_status": "measured", "date_time": "", "room": "1.1", "ph": "6"}])
    if submitted_on is not None:
        walks.write_last_submitted_on("readings", "morning", submitted_on)
    return ReadingsDraft("morning")


def _start_runs(monkeypatch) -> list:
    started = []

    async def start_run(dataset, walk, allow_overwrite):
        started.append((dataset, walk, allow_overwrite))
        return 42

    monkeypatch.setattr(submission.load_dataset, "start_run", start_run)
    return started


def test_a_draft_without_rows_is_started(walks):
    draft = ReadingsDraft("morning")
    submission.open_draft(draft, TODAY)
    assert draft.read_row(("1.1",)).ph == ""


def test_rows_never_sent_are_kept(walks):
    draft = _with_rows(walks)
    submission.open_draft(draft, TODAY)
    assert draft.read_row(("1.1",)).ph == "6"


def test_rows_sent_before_today_are_started_again(walks):
    draft = _with_rows(walks, submitted_on=YESTERDAY)
    submission.open_draft(draft, TODAY)
    assert draft.read_row(("1.1",)).ph == ""
    assert draft.read_last_submitted_on() is None


def test_rows_sent_today_are_kept(walks):
    draft = _with_rows(walks, submitted_on=TODAY)
    submission.open_draft(draft, TODAY)
    assert draft.read_row(("1.1",)).ph == "6"
    assert draft.read_last_submitted_on() == TODAY


def test_a_started_load_saves_the_day_of_its_submit(walks, monkeypatch):
    started = _start_runs(monkeypatch)
    draft = _with_rows(walks, submitted_on=YESTERDAY)
    assert asyncio.run(submission.start_load(draft, allow_overwrite=True, today=TODAY)) == 42
    assert started == [("readings", "morning", True)]
    assert draft.read_last_submitted_on() == TODAY


def test_a_day_not_saved_leaves_the_load_started(walks, monkeypatch):
    _start_runs(monkeypatch)
    draft = _with_rows(walks)

    def write_last_submitted_on(*_):
        raise DatabaseError("not reached")

    monkeypatch.setattr(submission.Draft, "write_last_submitted_on", write_last_submitted_on)
    assert asyncio.run(submission.start_load(draft, allow_overwrite=False, today=TODAY)) == 42


def test_a_load_not_started_saves_no_day(walks, monkeypatch):
    async def start_run(*_):
        raise DatabricksApiError("refused")

    monkeypatch.setattr(submission.load_dataset, "start_run", start_run)
    draft = _with_rows(walks)
    with pytest.raises(DatabricksApiError):
        asyncio.run(submission.start_load(draft, allow_overwrite=False, today=TODAY))
    assert draft.read_last_submitted_on() is None
