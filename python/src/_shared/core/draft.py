from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import asdict, fields
from datetime import date, datetime

from _shared.core.draft_row import NOT_AVAILABLE, DraftRow
from _shared.core.lakebase import draft_rows


class DraftEmptiedError(ValueError):
    """Such as after a reset under a page left open: only opening its page again makes it (Draft.open)."""


class Draft[Row: DraftRow](ABC):
    """Meant for one visitor at a time: two on the same row, the last write stays."""

    DATASET: str
    ROW: type[Row]

    def __init__(self, name: str) -> None:
        self.name = name

    @classmethod
    def get_columns(cls) -> tuple[str, ...]:
        return tuple(field.name for field in fields(cls.ROW))

    @abstractmethod
    def get_keys(self) -> Sequence[tuple[str, ...]]: ...

    def has_rows(self) -> bool:
        return draft_rows.has_rows(self.DATASET, self.name)

    def read_last_submitted_on(self) -> date | None:
        return draft_rows.read_last_submitted_on(self.DATASET, self.name)

    def write_last_submitted_on(self, day: date) -> None:
        draft_rows.write_last_submitted_on(self.DATASET, self.name, day)

    def get_table_name(self) -> str:
        return draft_rows.get_table_name(self.DATASET, self.name)

    def open(self, today: date) -> None:
        """Started when it has no rows or its last Submit was before today. Rows never sent go on, whatever the day."""
        if not self.has_rows():
            self.start()
            return
        submitted_on = self.read_last_submitted_on()
        if submitted_on is not None and submitted_on < today:
            self.start()

    def start(self) -> None:
        keys = self.get_keys()
        if not keys:
            raise ValueError(f"{self.DATASET}.{self.name}: no rows to make, no room of its unit in ref_rooms")
        rows = [asdict(self.ROW.initial(key)) for key in keys]
        draft_rows.start(self.DATASET, self.name, rows)

    def read_rows(self) -> list[Row]:
        rows = draft_rows.read(self.DATASET, self.name, self.get_columns())
        if not rows:
            raise self._make_emptied_error()
        return [self.ROW(**row) for row in rows]

    def read_row(self, key: tuple[str, ...]) -> Row:
        return self._find_row(self.read_rows(), key)

    def is_complete(self) -> bool:
        return not any(row.is_in_progress() for row in self.read_rows())

    def write_row(self, row: Row) -> None:
        key = dict(zip(self.ROW.KEY_COLUMNS, row.get_key(), strict=True))
        if not draft_rows.write(self.DATASET, self.name, key, asdict(row)):
            if not self.has_rows():
                raise self._make_emptied_error()
            raise ValueError(f"no row for {self._describe_key(row.get_key())}")

    def reset_row(self, key: tuple[str, ...]) -> None:
        self.write_row(self.ROW.initial(key))

    def prepare_for_submit(self, now: datetime) -> None:
        """Again at each Submit: a value typed after one replaces its n.a. A write by another page meanwhile is lost."""
        rows = self.read_rows()
        self._prepare_for_submit_custom_rules(rows, now)
        for row in rows:
            for column in self.ROW.get_value_columns():
                if getattr(row, column) == "":
                    setattr(row, column, NOT_AVAILABLE)
        draft_rows.write_all(self.DATASET, self.name, [asdict(row) for row in rows])

    # empty, not abstract: a dataset overrides it only when it has rules of its own, and ruff cannot tell
    def _prepare_for_submit_custom_rules(self, rows: list[Row], now: datetime) -> None: ...  # noqa: B027

    def _find_row(self, rows: list[Row], key: tuple[str, ...]) -> Row:
        for row in rows:
            if row.get_key() == key:
                return row
        raise ValueError(f"no row for {self._describe_key(key)}")

    def _make_emptied_error(self) -> DraftEmptiedError:
        return DraftEmptiedError(
            f"the draft {self.get_table_name()} has no rows, such as after a reset: open its page again"
        )

    def _describe_key(self, key: tuple[str, ...]) -> str:
        return ", ".join(f"{column} {value}" for column, value in zip(self.ROW.KEY_COLUMNS, key, strict=True))
