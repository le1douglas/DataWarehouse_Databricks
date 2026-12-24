"""A web app's draft: what its user sees and works on, such as journal entries' morning walk or the day's GroSens
readings, every row from the start, in a table of its own in the web apps' database (core/lakebase/draft_rows.py).
The table is the source of truth: a row object is a view of a row, read from it, changed and written back to its row by
its key.

Here the mechanics, the same for every dataset: the columns, its rows as objects (DraftRow,
draft_row.py), each row read and written, the rows it is made with, and the draft made ready for Submit.
What a dataset fills its rows with is its subclasses': its row class and its draft class.
"""

from abc import ABC, abstractmethod
from dataclasses import asdict, fields
from datetime import date, datetime

from _shared.core.draft_row import NOT_AVAILABLE, DraftRow
from _shared.core.lakebase import draft_rows


class DraftEmptiedError(ValueError):
    """The draft has no rows, such as after a reset under a page left open: nothing read or written. Only opening
    its page again makes it (Draft.open)."""


class Draft[Row: DraftRow](ABC):
    """The draft of the dataset and the name, such as grosens_readings' grosens, each row a ROW.

    - in the web apps' database, one row per key of its unit (draft_rows.py): it outlives a refresh and the server,
      and dev and prod each have their own. its table is <DATASET>.<name> (get_table_name)
    - its last Submit: the day of its latest Submit whose load started, forgotten as it starts again (draft_rows.py)
    - the draft's latest version: Submit sends it as it is, and leaves it there, what bronze got. a load reads it itself
      (submission.py)
    - started new (start), with one row per key of the unit (get_keys), in their order: its key,
      in_progress, every other value empty (ROW.initial). only by its page as it opens (open), when it has no rows or
      its last Submit was before today: a read or a write only reads or writes, and one that finds no rows raises
      DraftEmptiedError
    - meant for one visitor at a time. two on different rows keep both their values, as a write changes its own row
      only; on the same row the last one stays
    - read and written in the event loop, a few ms each (lakebase_connection.py). DatabaseError from every call that
      does: the database not reached, nothing written
    - each subclass sets DATASET and ROW, and gives the keys of its unit (get_keys): one without them cannot be made
    - the columns ROW's fields, in their order: the bronze table's columns, but record_index, its place, the table's
      own, declared once in Python
    - every field can be set (write_row): which ones a person edits is the page's
    """

    # the dataset of the draft, its schema and the load's dataset: its bronze table is brnz_<dataset>
    DATASET: str
    # the class of its rows
    ROW: type[Row]

    def __init__(self, name: str) -> None:
        self.name = name

    @classmethod
    def get_columns(cls) -> tuple[str, ...]:
        """The columns of a row, in the table's order: ROW's fields, the ones a grid shows."""
        return tuple(field.name for field in fields(cls.ROW))

    @abstractmethod
    def get_keys(self) -> list[tuple[str, ...]]:
        """Every key of the unit, in the draft's order: the rows it is made with. The subclass's."""

    def has_rows(self) -> bool:
        """Whether the draft has rows: none before its first start, or after a reset."""
        return draft_rows.has_rows(self.DATASET, self.name)

    def read_last_submitted_on(self) -> date | None:
        """The day of its latest Submit whose load started. None when it was not sent since it started."""
        return draft_rows.read_last_submitted_on(self.DATASET, self.name)

    def write_last_submitted_on(self, day: date) -> None:
        """Saves the day of the Submit whose load has just started."""
        draft_rows.write_last_submitted_on(self.DATASET, self.name, day)

    def get_table_name(self) -> str:
        """Its table in the web apps' database, <DATASET>.<name>, as people read it, such as journal_entries.morning."""
        return draft_rows.get_table_name(self.DATASET, self.name)

    def open(self, today: date) -> None:
        """Opened by its page, the one place it is made: started when it has no rows, the first time or after a
        reset, or when its last Submit was before today, in the data's timezone, its rows kept otherwise. Rows never
        sent stay, whatever their day, and the draft goes on.

        - DatabaseError: the database not reached. DatabricksApiError: the rooms not read, for a draft made new
        """
        if not self.has_rows():
            self.start()
            return
        submitted_on = self.read_last_submitted_on()
        if submitted_on is not None and submitted_on < today:
            self.start()

    def start(self) -> None:
        """Starts the draft again: one row per key of the unit, new, in place of every row it had, its last
        Submit forgotten.

        - DatabricksApiError: the rooms not read, nothing made. the page fails with why, and opening it again tries
          again
        - ValueError: no keys, such as no room of ref_rooms with the unit's stage after a seed change, nothing made
        """
        keys = self.get_keys()
        if not keys:
            raise ValueError(f"{self.DATASET}.{self.name}: no rows to make, no room of its unit in ref_rooms")
        rows = [asdict(self.ROW.initial(key)) for key in keys]
        draft_rows.start(self.DATASET, self.name, rows)

    def read_rows(self) -> list[Row]:
        """Every row as it is in the database, in its order, every value as text.

        - DraftEmptiedError: no rows, such as after a reset
        """
        rows = draft_rows.read(self.DATASET, self.name, self.get_columns())
        if not rows:
            raise self._make_emptied_error()
        return [self.ROW(**row) for row in rows]

    def read_row(self, key: tuple[str, ...]) -> Row:
        """The row of the key, as it is in the database.

        - ValueError: none, such as a draft started again under a page left open
        """
        return self._find_row(self.read_rows(), key)

    def is_complete(self) -> bool:
        """No row is in_progress: every row is done."""
        return not any(row.is_in_progress() for row in self.read_rows())

    def write_row(self, row: Row) -> None:
        """Writes the row in place of the one of its key, as it is: its row alone, the others as they were.

        - every field. nothing else of the row changes: what a value means for its row is the caller's
        - DraftEmptiedError: the draft has no rows, such as after a reset. ValueError: no row of its key
        """
        key = dict(zip(self.ROW.KEY_COLUMNS, row.get_key(), strict=True))
        if not draft_rows.write(self.DATASET, self.name, key, asdict(row)):
            if not self.has_rows():
                raise self._make_emptied_error()
            raise ValueError(f"no row for {self._describe_key(row.get_key())}")

    def reset_row(self, key: tuple[str, ...]) -> None:
        """Sets the row of the key back to the row it is made with: its key, in_progress, every other value empty."""
        self.write_row(self.ROW.initial(key))

    def prepare_for_submit(self, now: datetime) -> None:
        """Makes the draft ready for Submit, every row written once, together. now: the Submit's moment, taken by
        whoever submits.

        - first the dataset's own changes, given the rows and now (_prepare_for_submit_custom_rules)
        - then every value left empty n.a, in the value columns only (ROW.get_value_columns): not taken
        - again at each Submit: a value typed after one replaces its n.a, one cleared is n.a again
        - a write by another page in between is lost: one visitor at a time
        """
        rows = self.read_rows()
        self._prepare_for_submit_custom_rules(rows, now)
        for row in rows:
            for column in self.ROW.get_value_columns():
                if getattr(row, column) == "":
                    setattr(row, column, NOT_AVAILABLE)
        draft_rows.write_all(self.DATASET, self.name, [asdict(row) for row in rows])

    def _prepare_for_submit_custom_rules(self, rows: list[Row], now: datetime) -> None:
        """The dataset's changes to its rows, in place, as the draft is made ready for Submit, before n.a: none,
        unless the subclass says so."""

    def _find_row(self, rows: list[Row], key: tuple[str, ...]) -> Row:
        """The row of the key, among rows.

        - ValueError: none, such as a draft started again under a page left open
        """
        for row in rows:
            if row.get_key() == key:
                return row
        raise ValueError(f"no row for {self._describe_key(key)}")

    def _make_emptied_error(self) -> DraftEmptiedError:
        return DraftEmptiedError(
            f"the draft {self.get_table_name()} has no rows, such as after a reset: open its page again"
        )

    def _describe_key(self, key: tuple[str, ...]) -> str:
        """The key in words, such as room 1.30, room_side left."""
        return ", ".join(f"{column} {value}" for column, value in zip(self.ROW.KEY_COLUMNS, key, strict=True))
