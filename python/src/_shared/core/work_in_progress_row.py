"""One row of a web app's draft as an object, every field text: what every row shares, and the values every web app's
rows hold. The draft, its rows together, is draft.py."""

from abc import ABC
from dataclasses import dataclass, fields
from datetime import datetime
from typing import ClassVar, Self

# the reading_status of a row not done yet: every row is made with it. every dataset of a web app has reading_status
IN_PROGRESS = "in_progress"
# a row's reading_status once done, of those staging accepts: taken, or skipped on purpose
MEASURED = "measured"
SKIPPED = "skipped"
# a value not taken: written in every value left empty as the draft is made ready (prepare_for_submit), or set by an
# act, such as a skip. null from staging on, why in reading_status. in the draft, empty is not filled yet
NOT_AVAILABLE = "n.a"
# a row's state and when it was set, in every dataset of a web app: set by the app, never a value of the row
STATE_COLUMNS = ("reading_status", "date_time")


def is_set(value: str) -> bool:
    """A value is set: neither empty, not filled yet, nor n.a, not taken."""
    return value not in ("", NOT_AVAILABLE)


@dataclass
class WorkInProgressRow(ABC):
    """One row of a draft, every field text, as in its table: the table's row is ROW(**row), the object's row
    asdict(row), nothing converted. What every row shares is here, a dataset's rules are its subclass's methods.

    - a subclass per dataset, a dataclass: one field per column of its bronze table, the same names, in its order,
      but record_index, the table's own, every field str. the draft's columns (Draft.get_columns): its walk's table
      has the same (databricks/src/setup_warehouse/create_webapps_tables/), and a load refuses one that differs from
      bronze, at ingest
    - reading_status and date_time its own fields, first, as in the bronze table: every web app's dataset has them,
      the state columns, set by the app, never a value of the row, and always together (mark)
    - "" not filled yet, n.a not taken (NOT_AVAILABLE): no None
    - a plain dataclass, never NiceGUI's bindable_dataclass: the grid sends it to the browser as it is, and a
      bindable_dataclass is sent as {}
    - each subclass sets KEY_COLUMNS
    """

    # the columns that find a row, such as room and room_side
    KEY_COLUMNS: ClassVar[tuple[str, ...]]

    reading_status: str
    date_time: str

    @classmethod
    def initial(cls, key: tuple[str, ...]) -> Self:
        """The row a key is made with, not done yet: its key, in_progress, every other value empty."""
        values = (
            dict.fromkeys((field.name for field in fields(cls)), "")
            | dict(zip(cls.KEY_COLUMNS, key, strict=True))
            | {"reading_status": IN_PROGRESS}
        )
        return cls(**values)

    @classmethod
    def get_value_columns(cls) -> tuple[str, ...]:
        """The columns of a row's values, in the fields' order: every field but its key and the state columns. Each
        empty in a new row (initial), so a row holds a value when one of them is set."""
        return tuple(field.name for field in fields(cls) if field.name not in (*cls.KEY_COLUMNS, *STATE_COLUMNS))

    def mark(self, status: str, timestamp: datetime) -> None:
        """Sets the state columns together, never one alone: reading_status to the status, date_time to the
        timestamp, as every web app's draft writes it: ISO 8601 to the microsecond, with its offset, such as +01:00,
        TIMEZONE's when it was set, summer time included.

        - every row alike: isoformat without timespec drops the microseconds when they are 0
        - staging casts it to the microsecond, and takes local_date from the start of its text
        """
        self.reading_status = status
        self.date_time = timestamp.isoformat(timespec="microseconds")

    def get_key(self) -> tuple[str, ...]:
        """The key of the row, its KEY_COLUMNS' values, the key that finds it."""
        return tuple(getattr(self, column) for column in self.KEY_COLUMNS)

    def is_in_progress(self) -> bool:
        """Not done yet: its reading_status in_progress."""
        return self.reading_status == IN_PROGRESS

    def has_value(self) -> bool:
        """A value of it is set (is_set), in its value columns (get_value_columns)."""
        return any(is_set(getattr(self, column)) for column in self.get_value_columns())
