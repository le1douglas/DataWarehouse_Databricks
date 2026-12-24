from dataclasses import dataclass
from datetime import date, datetime
from typing import ClassVar

import pytest

from _shared.core.draft import Draft, DraftEmptiedError
from _shared.core.draft_row import DraftRow
from _shared.settings import TIMEZONE

TODAY = date(2026, 12, 21)
YESTERDAY = date(2026, 12, 20)

NEW = [
    {
        "record_index": "0",
        "reading_status": "in_progress",
        "date_time": "",
        "room": "1.1",
        "ph": "",
    },
    {
        "record_index": "1",
        "reading_status": "in_progress",
        "date_time": "",
        "room": "1.2",
        "ph": "",
    },
]


@dataclass
class Reading(DraftRow):
    KEY_COLUMNS: ClassVar[tuple[str, ...]] = ("room",)

    room: str
    ph: str


class ReadingsDraft(Draft[Reading]):
    DATASET = "readings"
    ROW = Reading

    def get_keys(self):
        return [("1.1",), ("1.2",)]


@pytest.fixture
def draft(drafts):
    opened = ReadingsDraft("morning")
    opened.open(TODAY)
    return opened


def set_ph(draft, room, ph):
    row = draft.read_row((room,))
    row.ph = ph
    draft.write_row(row)


def test_open_makes_a_draft_without_rows(drafts):
    draft = ReadingsDraft("morning")
    assert not draft.has_rows()
    draft.open(TODAY)
    assert [row.room for row in draft.read_rows()] == ["1.1", "1.2"]
    assert drafts.tables["readings", "morning"] == NEW


def test_a_read_of_a_draft_without_rows_makes_nothing(drafts):
    draft = ReadingsDraft("morning")
    with pytest.raises(DraftEmptiedError, match="readings.morning has no rows"):
        draft.read_rows()
    assert not draft.has_rows()


def test_a_draft_keeps_its_rows(draft, drafts):
    drafts.start("readings", "morning", [{"reading_status": "measured", "date_time": "", "room": "1.1", "ph": "5.8"}])
    assert draft.read_row(("1.1",)).ph == "5.8"


def test_start_replaces_every_row_and_forgets_the_last_submit(draft, drafts):
    set_ph(draft, "1.2", "5.8")
    draft.write_last_submitted_on(date(2026, 12, 21))
    draft.start()
    assert drafts.tables["readings", "morning"] == NEW
    assert draft.read_last_submitted_on() is None


def test_a_written_row_is_read_back_by_another_page(draft):
    set_ph(draft, "1.2", 'a "quoted", text\nof two lines')
    other_page = ReadingsDraft("morning")
    assert other_page.read_row(("1.2",)).ph == 'a "quoted", text\nof two lines'
    assert other_page.read_row(("1.1",)).ph == ""


def test_a_write_keeps_what_another_page_wrote_meanwhile(draft, drafts):
    draft.read_rows()
    drafts.before_next_write.append(lambda: drafts.write("readings", "morning", {"room": "1.1"}, {"ph": "6.1"}))
    set_ph(draft, "1.2", "5.8")
    assert [row.ph for row in draft.read_rows()] == ["6.1", "5.8"]


def test_a_write_to_a_draft_emptied_meanwhile_makes_nothing(draft, drafts):
    row = draft.read_row(("1.2",))
    row.ph = "5.8"
    drafts.tables.clear()
    with pytest.raises(DraftEmptiedError):
        draft.write_row(row)
    assert not draft.has_rows()


def test_a_write_of_an_unknown_row_changes_nothing(draft, drafts):
    draft.read_rows()
    with pytest.raises(ValueError, match="no row for room 9.9"):
        draft.write_row(Reading.initial(("9.9",)))
    assert drafts.tables["readings", "morning"] == NEW


class KeylessDraft(ReadingsDraft):
    def get_keys(self):
        return []


def test_a_draft_without_keys_is_not_made(drafts):
    draft = KeylessDraft("morning")
    with pytest.raises(ValueError, match="no rows to make"):
        draft.open(TODAY)
    assert not draft.has_rows()


def test_prepare_for_submit_sets_empty_values_not_available(draft):
    set_ph(draft, "1.1", "5.8")
    draft.prepare_for_submit(datetime(2026, 12, 20, 10, tzinfo=TIMEZONE))
    assert [row.ph for row in draft.read_rows()] == ["5.8", "n.a"]


def _opened(draft, drafts, submitted_on: date | None) -> ReadingsDraft:
    set_ph(draft, "1.1", "6")
    if submitted_on is not None:
        drafts.write_last_submitted_on("readings", "morning", submitted_on)
    draft.open(TODAY)
    return draft


def test_open_leaves_rows_never_sent(draft, drafts):
    assert _opened(draft, drafts, None).read_row(("1.1",)).ph == "6"


def test_open_starts_rows_sent_before_today_again(draft, drafts):
    opened = _opened(draft, drafts, YESTERDAY)
    assert opened.read_row(("1.1",)).ph == ""
    assert opened.read_last_submitted_on() is None


def test_open_leaves_rows_sent_today(draft, drafts):
    opened = _opened(draft, drafts, TODAY)
    assert opened.read_row(("1.1",)).ph == "6"
    assert opened.read_last_submitted_on() == TODAY
