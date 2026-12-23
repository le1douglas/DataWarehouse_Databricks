"""What every test of the web apps shares: the walks' tables in memory, so no test reaches Databricks."""

from dataclasses import dataclass, field

import pytest

from _shared.core.database import walk_rows


@dataclass
class FakeWalks:
    """Each walk's rows by (dataset, walk), in their order, each with its record_index, and its last run's id:
    walk_rows.py's calls on dicts."""

    tables: dict[tuple[str, str], list[dict[str, str]]] = field(default_factory=dict)
    last_run_ids: dict[tuple[str, str], int] = field(default_factory=dict)
    # run once, before the next write: another page's write
    before_next_write: list = field(default_factory=list)

    def has_rows(self, dataset: str, walk: str) -> bool:
        return bool(self.tables.get((dataset, walk)))

    def read_last_run_id(self, dataset: str, walk: str) -> int | None:
        return self.last_run_ids.get((dataset, walk))

    def write_last_run_id(self, dataset: str, walk: str, run_id: int) -> None:
        self.last_run_ids[dataset, walk] = run_id

    def read(self, dataset: str, walk: str, columns) -> list[dict[str, str]]:
        return [{name: row[name] for name in columns} for row in self.tables.get((dataset, walk), [])]

    def start(self, dataset: str, walk: str, rows: list[dict[str, str]]) -> None:
        self.tables[dataset, walk] = [{walk_rows.RECORD_INDEX: str(index)} | row for index, row in enumerate(rows)]
        self.last_run_ids.pop((dataset, walk), None)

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
    for name in ("has_rows", "read_last_run_id", "write_last_run_id", "read", "start", "write", "write_all"):
        monkeypatch.setattr(walk_rows, name, getattr(walks, name))
    return walks
