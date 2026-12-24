from datetime import date

import pytest

from _shared.core.lakebase import draft_rows
from journal_entries.core.journal_entry import journal_entry_draft
from journal_entries.core.journal_entry.journal_entry_draft import JournalEntryDraft
from journal_entries.core.walk.walk import Walk

PEN_VALUES = {"ph": 5.8, "ec": 2.1, "temperature": 21.0}


@pytest.fixture
def walk(monkeypatch):
    monkeypatch.setattr(journal_entry_draft, "get_room_names", lambda *_: ["1.1", "1.2"])
    draft = JournalEntryDraft("morning")
    draft.open(date(2026, 12, 21))
    return Walk(draft)


def measure(walk):
    """The ml typed and a value of each metric from the pen."""
    entry = walk.get_selected_entry()
    entry.ml = "40"
    walk.write(entry)
    for metric, value in PEN_VALUES.items():
        walk.receive_live_value(metric, value)


def test_confirm_is_allowed_once_the_ml_and_every_live_value_are_there(walk):
    assert not walk.is_confirm_allowed()
    measure(walk)
    assert walk.is_confirm_allowed()


def test_what_the_buttons_ask_all_the_time_never_reads_the_database(walk, monkeypatch):
    measure(walk)
    monkeypatch.setattr(draft_rows.lakebase_connection, "execute", lambda *_: pytest.fail("the database was read"))
    for name in ("has_rows", "read_last_submitted_on", "read", "write"):
        monkeypatch.setattr(draft_rows, name, lambda *_: pytest.fail("the database was read"))
    assert walk.is_confirm_allowed()
    assert walk.has_room(1) and not walk.has_room(-1)


def test_the_entry_after_a_confirmed_one_is_not_ready(walk):
    measure(walk)
    first = walk.selected
    walk.confirm("ONE-A1F0")
    assert walk.selected != first
    assert not walk.is_confirm_allowed()
    assert walk.draft.read_row(first).ph == "5.80"


def test_a_confirm_of_an_entry_emptied_by_another_page_is_refused(walk):
    measure(walk)
    walk.draft.reset_row(walk.selected)
    with pytest.raises(ValueError, match="not ready"):
        walk.confirm("ONE-A1F0")


def test_a_walk_with_every_entry_skipped_is_complete(walk):
    while walk.selected is not None:
        walk.skip()
    assert walk.is_complete()
