"""A web app's work-in-progress csv: the draft of one unit of its dataset, such as a day or a walk, every row of the
unit from the start. The csv is the source of truth: a row object is a view of a row, read from the csv, changed and
written back to its row by its key.

Here the file's format and mechanics, the same for every dataset: the columns, its rows as objects (WorkInProgressRow,
work_in_progress_row.py), reading and writing, a row set by its key, the rows it is made with, the draft made ready for
Submit, and its submitted file of a day (its name is the shared settings'). What a dataset fills its rows with is its
subclasses': its row class and its csv class.
"""

import csv
import io
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import asdict, fields
from datetime import date, datetime

from _shared.core.database import drafts
from _shared.core.warehouse import landing_files
from _shared.core.work_in_progress_row import NOT_AVAILABLE, WorkInProgressRow
from _shared.settings import get_submitted_file_name

# the csv's last column, after ROW's fields: each row's place in the csv, 0 for the first row after the header, written
# with every write. the load sends it back with a row's failures, so the grid finds the row (its grid row id)
# - the file's, not the row's: no ROW has it, the grid does not show it, and only bronze keeps it
RECORD_INDEX = "record_index"


class WorkInProgressCsv[Row: WorkInProgressRow](ABC):
    """The draft of the dataset and the name, such as grosens_readings' grosens, each row a ROW.

    - in the web apps' database, its text in one row (core/database/drafts.py): it outlives a refresh and the server,
      and dev and prod each have their own
    - written by Submit to the landing volume, as its submitted file of the day (get_landing_file_name,
      submission.py), then deleted here
    - made when missing (_create), by a read or a write: copied back from today's file in the landing volume when
      there is one, else with one row per key of the unit (get_keys), in their order: its key,
      in_progress, every other value empty (ROW.initial)
    - today: given by the page as it makes the draft, which reads no clock
    - meant for one visitor at a time. two on different rows keep both their values, as a write changes its own row of
      the csv as it is then (drafts.change); on the same row the last one stays
    - read and written in the event loop, a few ms each (lakebase.py). DatabaseError from every call that does: the
      database not reached, nothing written
    - each subclass sets DATASET and ROW, and gives the keys of its unit (get_keys): one without them cannot be made
    - the columns ROW's fields, in their order, then RECORD_INDEX: the bronze table's columns, declared once in Python
    - every field can be set (write_row): which ones a person edits is the page's
    """

    # the dataset of the csv, its folder and the load's dataset: its bronze table is brnz_<dataset>
    DATASET: str
    # the class of its rows
    ROW: type[Row]

    def __init__(self, name: str, today: date) -> None:
        self.name = name
        self._today = today

    @classmethod
    def get_columns(cls) -> tuple[str, ...]:
        """The columns of a row, in the csv's order: ROW's fields, the ones a grid shows."""
        return tuple(field.name for field in fields(cls.ROW))

    @classmethod
    def get_file_columns(cls) -> tuple[str, ...]:
        """The columns of the csv, in its order: ROW's fields, then RECORD_INDEX, as the bronze table brnz_<dataset>
        has them.

        - a ROW that drifts from bronze is caught by the load: ingest refuses a header that is not bronze's columns,
          and the page shows why
        """
        return (*cls.get_columns(), RECORD_INDEX)

    def get_landing_file_name(self, day: date) -> str:
        """The name of the draft's submitted file of the day in the landing volume, the shared settings' rule
        (get_submitted_file_name): written by its Submit that day, copied back to make the working file again
        (_create)."""
        return get_submitted_file_name(self.name, f"{day:%Y-%m-%d}")

    @abstractmethod
    def get_keys(self) -> list[tuple[str, ...]]:
        """Every key of the unit, in the csv's order: the rows the csv is made with. The subclass's."""

    def read_rows(self) -> list[Row]:
        """Every row as it is in the database, every value as text. Made when missing.

        - ValueError: its header is not the file's columns, in their order, such as a draft written before ROW changed
        - RECORD_INDEX left out: a row's place is its place in the list
        """
        return self._parse(self._read_content())

    def read_bytes(self) -> bytes:
        """The csv as the file Submit writes to the landing volume. Made when missing."""
        return self._read_content().encode()

    def read_row(self, key: tuple[str, ...]) -> Row:
        """The row of the key, as it is in the database.

        - ValueError: none, such as a csv changed under a page left open
        """
        return self._find_row(self.read_rows(), key)

    def is_complete(self) -> bool:
        """No row is in_progress: every row is done."""
        return not any(row.is_in_progress() for row in self.read_rows())

    def write_row(self, row: Row) -> None:
        """Writes the row in place of the one of its key, as it is, by writing the csv again. The other rows as they
        were.

        - every field. nothing else of the row changes: what a value means for its row is the caller's
        - ValueError: no row of its key
        """

        def replace_row(rows: list[Row]) -> None:
            rows[rows.index(self._find_row(rows, row.get_key()))] = row

        self._change_rows(replace_row)

    def reset_row(self, key: tuple[str, ...]) -> None:
        """Sets the row of the key back to the row it is made with: its key, in_progress, every other value empty."""
        self.write_row(self.ROW.initial(key))

    def prepare_for_submit(self, moment: datetime) -> None:
        """Makes the draft ready for Submit, by writing the csv once. moment: the Submit's, taken by whoever submits,
        which also names the file.

        - first the dataset's own changes, given the rows and the moment (_prepare_for_submit_custom_rules)
        - then every value left empty n.a, in the value columns only (ROW.get_value_columns): not taken
        - again at each Submit: a value typed after one replaces its n.a, one cleared is n.a again
        """

        def prepare(rows: list[Row]) -> None:
            self._prepare_for_submit_custom_rules(rows, moment)
            for row in rows:
                for column in self.ROW.get_value_columns():
                    if getattr(row, column) == "":
                        setattr(row, column, NOT_AVAILABLE)

        self._change_rows(prepare)

    def delete(self) -> None:
        """Deletes the draft: the next read or write makes it again (_create)."""
        drafts.delete(self.DATASET, self.name)

    def _prepare_for_submit_custom_rules(self, rows: list[Row], now: datetime) -> None:
        """The dataset's changes to its rows, in place, as the draft is made ready for Submit, before n.a: none,
        unless the subclass says so."""

    def _find_row(self, rows: list[Row], key: tuple[str, ...]) -> Row:
        """The row of the key, among rows.

        - ValueError: none, such as a csv changed under a page left open
        """
        for row in rows:
            if row.get_key() == key:
                return row
        names = ", ".join(f"{column} {value}" for column, value in zip(self.ROW.KEY_COLUMNS, key, strict=True))
        raise ValueError(f"no row for {names}")

    def _change_rows(self, change: Callable[[list[Row]], None]) -> None:
        """The draft's rows changed in place by change, then written, made first when missing. change may be called
        again, with the rows as another page has written them meanwhile."""

        def make_content(content: str) -> str:
            rows = self._parse(content)
            change(rows)
            return self._format(rows)

        while not drafts.change(self.DATASET, self.name, make_content):
            self._create()

    def _read_content(self) -> str:
        """The csv as it is in the database, made first when missing."""
        while (content := drafts.read(self.DATASET, self.name)) is None:
            self._create()
        return content

    def _parse(self, content: str) -> list[Row]:
        """The rows of the csv. ValueError: its header is not the file's columns (read_rows)."""
        reader = csv.DictReader(io.StringIO(content, newline=""))
        if tuple(reader.fieldnames or ()) != self.get_file_columns():
            raise ValueError(f"header of draft {self.name} not recognized: {','.join(reader.fieldnames or ())}")
        rows = list(reader)
        for row in rows:
            del row[RECORD_INDEX]
        return [self.ROW(**row) for row in rows]

    def _format(self, rows: list[Row]) -> str:
        """The rows as the csv, in the bronze table's columns' order, each with its place, RECORD_INDEX."""
        file = io.StringIO(newline="")
        writer = csv.DictWriter(file, fieldnames=self.get_file_columns(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(asdict(row) | {RECORD_INDEX: str(index)} for index, row in enumerate(rows))
        return file.getvalue()

    def _create(self) -> None:
        """Makes the missing draft:
        - today's file in the landing volume there, such as after a Submit: copied back as it is, the rows as Submit
          made them ready
        - otherwise, such as the next day: one row per key of the unit, new

        - DatabricksApiError: the landing volume or the rooms not read, nothing made. the page fails with why, and the
          next read tries again
        """
        submitted = landing_files.read(self.DATASET, self.get_landing_file_name(self._today))
        if submitted is None:
            content = self._format([self.ROW.initial(key) for key in self.get_keys()])
        else:
            content = submitted.decode()
        drafts.add(self.DATASET, self.name, content)
