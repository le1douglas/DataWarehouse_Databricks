"""A web app's work-in-progress csv: the draft of one unit of its dataset, such as a day or a walk, every row of the
unit from the start. The csv is the source of truth: a row object is a view of a row, read from the csv, changed and
written back to its row by its key.

Here the file's format and mechanics, the same for every dataset: the columns, its rows as objects (WorkInProgressRow,
work_in_progress_row.py), reading and writing, a row set by its key, the rows it is made with, the draft made ready for
Submit, and its submitted file of a day (its name is the shared settings'). What a dataset fills its rows with is its
subclasses': its row class and its csv class.
"""

import csv
from abc import ABC, abstractmethod
from dataclasses import asdict, fields
from datetime import date, datetime

from _shared.core.warehouse import landing_files
from _shared.core.work_in_progress_row import NOT_AVAILABLE, WorkInProgressRow
from _shared.settings import WORK_IN_PROGRESS_MOUNT, get_submitted_file_name

# the csv's last column, after ROW's fields: each row's place in the csv, 0 for the first row after the header, written
# with every write. the load sends it back with a row's failures, so the grid finds the row (its grid row id)
# - the file's, not the row's: no ROW has it, the grid does not show it, and only bronze keeps it
RECORD_INDEX = "record_index"


class WorkInProgressCsv[Row: WorkInProgressRow](ABC):
    """The draft of the name, its working file <WORK_IN_PROGRESS_MOUNT>/<dataset>/<name>.csv, such as
    grosens_readings/grosens.csv, each row a ROW.

    - in the work-in-progress volume: it outlives a refresh and the container, and dev and prod each have their own
    - moved by Submit's load to the landing volume, as its submitted file of the day (get_landing_file_name,
      submission.py): Airflow copies it there, then deletes it here
    - made when missing (_create), by a read or a write: copied back by Airflow from today's file in the landing
      volume when there is one, else with one row per key of the unit (get_keys), in their order: its key,
      in_progress, every other value empty (ROW.initial)
    - today: given by the page as it makes the draft, which reads no clock
    - only the web app works on it, one visitor at a time, so nothing guards against another program or writer. a few
      rows on a local disk, so it is read and written in the event loop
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
        self.path = WORK_IN_PROGRESS_MOUNT / self.DATASET / f"{name}.csv"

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
        """Every row as it is on disk, every value as text. Made when missing.

        - ValueError: its header is not the file's columns, in their order, such as a working file written before ROW
          changed
        - RECORD_INDEX left out: a row's place is its place in the list
        """
        self._create()
        with self.path.open(newline="") as file:
            reader = csv.DictReader(file)
            if tuple(reader.fieldnames or ()) != self.get_file_columns():
                raise ValueError(f"header of {self.path.name} not recognized: {','.join(reader.fieldnames or ())}")
            rows = list(reader)
        for row in rows:
            del row[RECORD_INDEX]
        return [self.ROW(**row) for row in rows]

    def read_row(self, key: tuple[str, ...]) -> Row:
        """The row of the key, as it is on disk.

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
        rows = self.read_rows()
        rows[rows.index(self._find_row(rows, row.get_key()))] = row
        self._write_rows(rows)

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
        rows = self.read_rows()
        self._prepare_for_submit_custom_rules(rows, moment)
        value_columns = self.ROW.get_value_columns()
        for row in rows:
            for column in value_columns:
                if getattr(row, column) == "":
                    setattr(row, column, NOT_AVAILABLE)
        self._write_rows(rows)

    def delete(self) -> None:
        """Removes the working file: the next read or write makes it again (_create)."""
        self.path.unlink(missing_ok=True)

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

    def _write_rows(self, rows: list[Row]) -> None:
        """The rows as the csv, in the bronze table's columns' order, each with its place, RECORD_INDEX."""
        with self.path.open("w", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=self.get_file_columns(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(asdict(row) | {RECORD_INDEX: str(index)} for index, row in enumerate(rows))

    def _create(self) -> None:
        """Makes the working file when missing:
        - today's file in the landing volume there, such as after a Submit: copied back by Airflow as it is, the rows
          as Submit made them ready (restore_draft, a run waited for: a few seconds)
        - otherwise, such as the next day: one row per key of the unit, new

        - RuntimeError, TimeoutError, httpx.HTTPError: Airflow could not say, nothing made. the page fails with why, and
          the next read tries again
        """
        if self.path.exists():
            return
        landing_file_name = self.get_landing_file_name(self._today)
        if landing_files.restore_draft(self.DATASET, self.name, landing_file_name):
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._write_rows([self.ROW.initial(key) for key in self.get_keys()])
