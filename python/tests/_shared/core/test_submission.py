import asyncio
from dataclasses import dataclass
from datetime import date
from typing import ClassVar

import pytest

from _shared.core import submission
from _shared.core.databricks_api import DatabricksApiError
from _shared.core.draft import Draft
from _shared.core.draft_row import DraftRow
from _shared.core.lakebase.lakebase_connection import DatabaseError

TODAY = date(2026, 12, 21)
YESTERDAY = date(2026, 12, 20)


@dataclass
class Reading(DraftRow):
    KEY_COLUMNS: ClassVar[tuple[str, ...]] = ("room",)

    room: str
    ph: str


class ReadingsDraft(Draft[Reading]):
    DATASET = "readings"
    ROW = Reading

    def get_keys(self):
        return [("1.1",)]


def _with_rows(drafts, submitted_on: date | None = None) -> ReadingsDraft:
    drafts.start("readings", "morning", [{"reading_status": "measured", "date_time": "", "room": "1.1", "ph": "6"}])
    if submitted_on is not None:
        drafts.write_last_submitted_on("readings", "morning", submitted_on)
    return ReadingsDraft("morning")


def _start_runs(monkeypatch) -> list:
    started = []

    def start_job(name, parameters):
        started.append((name, parameters))
        return 42

    monkeypatch.setattr(submission.databricks_api, "start_job", start_job)
    return started


def test_a_started_load_saves_the_day_of_its_submit(drafts, monkeypatch):
    started = _start_runs(monkeypatch)
    draft = _with_rows(drafts, submitted_on=YESTERDAY)
    assert asyncio.run(submission.start_load(draft, allow_overwrite=True, today=TODAY)) == 42
    assert started == [
        (
            "load_dataset",
            {"dataset": "readings", "source": "lakebase", "source_name": "morning", "allow_overwrite": "true"},
        )
    ]
    assert draft.read_last_submitted_on() == TODAY


def test_a_day_not_saved_leaves_the_load_started(drafts, monkeypatch):
    _start_runs(monkeypatch)
    draft = _with_rows(drafts)

    def write_last_submitted_on(*_):
        raise DatabaseError("not reached")

    monkeypatch.setattr(submission.Draft, "write_last_submitted_on", write_last_submitted_on)
    assert asyncio.run(submission.start_load(draft, allow_overwrite=False, today=TODAY)) == 42


def test_a_load_not_started_saves_no_day(drafts, monkeypatch):
    def start_job(*_):
        raise DatabricksApiError("refused")

    monkeypatch.setattr(submission.databricks_api, "start_job", start_job)
    draft = _with_rows(drafts)
    with pytest.raises(DatabricksApiError):
        asyncio.run(submission.start_load(draft, allow_overwrite=False, today=TODAY))
    assert draft.read_last_submitted_on() is None
