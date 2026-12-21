"""What every test of the web apps shares: the walks' tables in memory, so no test reaches Databricks."""

from dataclasses import dataclass, field

import pytest

from _shared.core.database import walk_rows


@dataclass
class FakeWalks:
    """Each walk's rows by (dataset, walk), in their order, each with its day and its record_index: walk_rows.py's
    calls on a dict."""

    tables: dict[tuple[str, str], list[dict[str, str]]] = field(default_factory=dict)
    # run once, before the next write: another page's write
    before_next_write: list = field(default_factory=list)

    def read_day(self, dataset: str, walk: str) -> str | None:
        rows = self.tables.get((dataset, walk))
        return rows[0][walk_rows.DAY] if rows else None

    def read(self, dataset: str, walk: str, columns) -> list[dict[str, str]]:
        return [{name: row[name] for name in columns} for row in self.tables.get((dataset, walk), [])]

    def start(self, dataset: str, walk: str, day: str, rows: list[dict[str, str]]) -> None:
        self.tables[dataset, walk] = [
            {walk_rows.DAY: day, walk_rows.RECORD_INDEX: str(index)} | row for index, row in enumerate(rows)
        ]

    def write(self, dataset: str, walk: str, key: dict[str, str], values: dict[str, str]) -> bool:
        if self.before_next_write:
            self.before_next_write.pop()()
        for row in self.tables.get((dataset, walk), []):
            if all(row[name] == value for name, value in key.items()):
                row.update(values)
                return True
        return False

    def write_all(self, dataset: str, walk: str, rows: list[dict[str, str]]) -> None:
        for row, values in zip(self.tables[dataset, walk], rows, strict=True):
            row.update(values)


@pytest.fixture(autouse=True)
def walks(monkeypatch) -> FakeWalks:
    walks = FakeWalks()
    for name in ("read_day", "read", "start", "write", "write_all"):
        monkeypatch.setattr(walk_rows, name, getattr(walks, name))
    return walks
