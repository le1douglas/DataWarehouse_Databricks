from dataclasses import dataclass
from datetime import date, datetime
from typing import ClassVar

import pytest

from _shared.core.work_in_progress_csv import WorkInProgressCsv
from _shared.core.work_in_progress_row import WorkInProgressRow
from _shared.settings import TIMEZONE

TODAY = date(2026, 12, 20)
NEW = "reading_status,date_time,room,ph,record_index\nin_progress,,1.1,,0\nin_progress,,1.2,,1\n"


@dataclass
class Reading(WorkInProgressRow):
    KEY_COLUMNS: ClassVar[tuple[str, ...]] = ("room",)

    room: str
    ph: str


class ReadingsCsv(WorkInProgressCsv[Reading]):
    DATASET = "readings"
    ROW = Reading

    def get_keys(self):
        return [("1.1",), ("1.2",)]


@pytest.fixture
def draft():
    return ReadingsCsv("morning", TODAY)


def set_ph(draft, room, ph):
    row = draft.read_row((room,))
    row.ph = ph
    draft.write_row(row)


def test_a_missing_draft_is_made_new(draft, stores):
    assert [row.room for row in draft.read_rows()] == ["1.1", "1.2"]
    assert stores.drafts["readings", "morning"] == NEW


def test_a_missing_draft_is_copied_back_from_todays_submission(draft, stores):
    submitted = NEW.replace("1.2,,", "1.2,5.8,").encode()
    stores.landing["readings", "2026-12-20-morning.csv"] = submitted
    assert draft.read_row(("1.2",)).ph == "5.8"
    assert draft.read_bytes() == submitted


def test_a_written_row_is_read_back_by_another_page(draft):
    set_ph(draft, "1.2", 'a "quoted", text\nof two lines')
    other_page = ReadingsCsv("morning", TODAY)
    assert other_page.read_row(("1.2",)).ph == 'a "quoted", text\nof two lines'
    assert other_page.read_row(("1.1",)).ph == ""


def test_a_write_keeps_what_another_page_wrote_meanwhile(draft, stores):
    draft.read_rows()
    stores.before_next_write.append(lambda: set_ph(ReadingsCsv("morning", TODAY), "1.1", "6.1"))
    set_ph(draft, "1.2", "5.8")
    assert [row.ph for row in draft.read_rows()] == ["6.1", "5.8"]


def test_a_write_to_a_draft_deleted_meanwhile_makes_it_again(draft, stores):
    row = draft.read_row(("1.2",))
    row.ph = "5.8"
    draft.delete()
    draft.write_row(row)
    assert [row.ph for row in draft.read_rows()] == ["", "5.8"]


def test_a_write_of_an_unknown_row_changes_nothing(draft, stores):
    draft.read_rows()
    with pytest.raises(ValueError, match="no row for room 9.9"):
        draft.write_row(Reading.initial(("9.9",)))
    assert stores.drafts["readings", "morning"] == NEW


def test_a_draft_of_other_columns_is_refused(draft, stores):
    stores.drafts["readings", "morning"] = "room,ph\n1.1,5.8\n"
    with pytest.raises(ValueError, match="header of draft morning not recognized: room,ph"):
        draft.read_rows()


def test_prepare_for_submit_sets_empty_values_not_available(draft):
    set_ph(draft, "1.1", "5.8")
    draft.prepare_for_submit(datetime(2026, 12, 20, 10, tzinfo=TIMEZONE))
    assert [row.ph for row in draft.read_rows()] == ["5.8", "n.a"]
