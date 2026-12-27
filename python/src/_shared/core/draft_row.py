from abc import ABC
from dataclasses import dataclass, fields
from datetime import datetime
from enum import StrEnum
from typing import ClassVar, Self


class ReadingStatus(StrEnum):
    IN_PROGRESS = "in_progress"
    MEASURED = "measured"
    SKIPPED = "skipped"


# null from staging on. in the draft, empty is not filled yet
NOT_AVAILABLE = "n.a"
STATE_COLUMNS = ("reading_status", "date_time")


def is_set(value: str) -> bool:
    return value not in ("", NOT_AVAILABLE)


@dataclass
class DraftRow(ABC):
    """One field per column of its bronze table, in its order, every one str.

    A plain dataclass, never NiceGUI's bindable_dataclass: the grid sends it to the browser as it is, and a
    bindable_dataclass is sent as {}.
    """

    KEY_COLUMNS: ClassVar[tuple[str, ...]]

    reading_status: str
    date_time: str

    @classmethod
    def initial(cls, key: tuple[str, ...]) -> Self:
        values = (
            dict.fromkeys((field.name for field in fields(cls)), "")
            | dict(zip(cls.KEY_COLUMNS, key, strict=True))
            | {"reading_status": ReadingStatus.IN_PROGRESS.value}
        )
        return cls(**values)

    @classmethod
    def get_value_columns(cls) -> tuple[str, ...]:
        return tuple(field.name for field in fields(cls) if field.name not in (*cls.KEY_COLUMNS, *STATE_COLUMNS))

    def mark(self, status: ReadingStatus, timestamp: datetime) -> None:
        """Always to the microsecond: isoformat without timespec drops them when they are 0."""
        # the value, a plain str, as every field is
        self.reading_status = status.value
        self.date_time = timestamp.isoformat(timespec="microseconds")

    def get_key(self) -> tuple[str, ...]:
        return tuple(getattr(self, column) for column in self.KEY_COLUMNS)

    def is_in_progress(self) -> bool:
        return self.reading_status == ReadingStatus.IN_PROGRESS

    def has_value(self) -> bool:
        return any(is_set(getattr(self, column)) for column in self.get_value_columns())
