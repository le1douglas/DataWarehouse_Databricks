from dataclasses import dataclass
from datetime import date, datetime
from typing import ClassVar

import pytest

from _shared.core.draft import Draft
from _shared.core.work_in_progress_row import WorkInProgressRow
from _shared.settings import TIMEZONE

TODAY = date(2026, 12, 20)
NEW = [
    {
        "day": "2026-12-20",
        "record_index": "0",
        "reading_status": "in_progress",
        "date_time": "",
        "room": "1.1",
        "ph": "",
    },
    {
        "day": "2026-12-20",
        "record_index": "1",
        "reading_status": "in_progress",
        "date_time": "",
        "room": "1.2",
        "ph": "",
    },
]


@dataclass
class Reading(WorkInProgressRow):
    KEY_COLUMNS: ClassVar[tuple[str, ...]] = ("room",)

    room: str
    ph: str


class ReadingsDraft(Draft[Reading]):
    DATASET = "readings"
    ROW = Reading

    def get_keys(self):
        return [("1.1",), ("1.2",)]


@pytest.fixture
def draft():
    return ReadingsDraft("morning", TODAY)


def set_ph(draft, room, ph):
    row = draft.read_row((room,))
    row.ph = ph
    draft.write_row(row)


def test_a_draft_without_rows_is_made_new_on_today(draft, walks):
    assert [row.room for row in draft.read_rows()] == ["1.1", "1.2"]
    assert walks.tables["readings", "morning"] == NEW
    assert draft.get_day() == TODAY


def test_a_draft_keeps_its_day(draft, walks):
    walks.start(
        "readings",
        "morning",
        "2026-12-19",
        [{"reading_status": "measured", "date_time": "", "room": "1.1", "ph": "5.8"}],
    )
    assert draft.get_day() == date(2026, 12, 19)
    assert draft.read_row(("1.1",)).ph == "5.8"


def test_start_replaces_every_row(draft, walks):
    set_ph(draft, "1.2", "5.8")
    draft.start()
    assert walks.tables["readings", "morning"] == NEW


def test_a_written_row_is_read_back_by_another_page(draft):
    set_ph(draft, "1.2", 'a "quoted", text\nof two lines')
    other_page = ReadingsDraft("morning", TODAY)
    assert other_page.read_row(("1.2",)).ph == 'a "quoted", text\nof two lines'
    assert other_page.read_row(("1.1",)).ph == ""


def test_a_write_keeps_what_another_page_wrote_meanwhile(draft, walks):
    draft.read_rows()
    walks.before_next_write.append(lambda: walks.write("readings", "morning", {"room": "1.1"}, {"ph": "6.1"}))
    set_ph(draft, "1.2", "5.8")
    assert [row.ph for row in draft.read_rows()] == ["6.1", "5.8"]


def test_a_write_to_a_draft_emptied_meanwhile_makes_it_again(draft, walks):
    row = draft.read_row(("1.2",))
    row.ph = "5.8"
    walks.tables.clear()
    draft.write_row(row)
    assert [row.ph for row in draft.read_rows()] == ["", "5.8"]


def test_a_write_of_an_unknown_row_changes_nothing(draft, walks):
    draft.read_rows()
    with pytest.raises(ValueError, match="no row for room 9.9"):
        draft.write_row(Reading.initial(("9.9",)))
    assert walks.tables["readings", "morning"] == NEW


def test_prepare_for_submit_sets_empty_values_not_available(draft):
    set_ph(draft, "1.1", "5.8")
    draft.prepare_for_submit(datetime(2026, 12, 20, 10, tzinfo=TIMEZONE))
    assert [row.ph for row in draft.read_rows()] == ["5.8", "n.a"]
