"""What every test of the web apps shares: the drafts' tables in memory, so no test reaches Databricks."""

from dataclasses import dataclass, field
from datetime import date

import pytest

from _shared.core.lakebase import draft_rows


@dataclass
class FakeDrafts:
    """Each draft's rows by (dataset, draft), in their order, each with its record_index, and its last Submit's day:
    draft_rows.py's calls on dicts."""

    tables: dict[tuple[str, str], list[dict[str, str]]] = field(default_factory=dict)
    last_submitted_on: dict[tuple[str, str], date] = field(default_factory=dict)
    # run once, before the next write: another page's write
    before_next_write: list = field(default_factory=list)

    def has_rows(self, dataset: str, draft: str) -> bool:
        return bool(self.tables.get((dataset, draft)))

    def read_last_submitted_on(self, dataset: str, draft: str) -> date | None:
        return self.last_submitted_on.get((dataset, draft))

    def write_last_submitted_on(self, dataset: str, draft: str, day: date) -> None:
        self.last_submitted_on[dataset, draft] = day

    def read(self, dataset: str, draft: str, columns) -> list[dict[str, str]]:
        return [{name: row[name] for name in columns} for row in self.tables.get((dataset, draft), [])]

    def start(self, dataset: str, draft: str, rows: list[dict[str, str]]) -> None:
        self.tables[dataset, draft] = [{draft_rows.RECORD_INDEX: str(index)} | row for index, row in enumerate(rows)]
        self.last_submitted_on.pop((dataset, draft), None)

    def write(self, dataset: str, draft: str, key: dict[str, str], values: dict[str, str]) -> bool:
        if self.before_next_write:
            self.before_next_write.pop()()
        for row in self.tables.get((dataset, draft), []):
            if all(row[name] == value for name, value in key.items()):
                row.update(values)
                return True
        return False

    def write_all(self, dataset: str, draft: str, rows: list[dict[str, str]]) -> None:
        for row, values in zip(self.tables[dataset, draft], rows, strict=True):
            row.update(values)


@pytest.fixture(autouse=True)
def drafts(monkeypatch) -> FakeDrafts:
    drafts = FakeDrafts()
    names = ("has_rows", "read_last_submitted_on", "write_last_submitted_on", "read", "start", "write", "write_all")
    for name in names:
        monkeypatch.setattr(draft_rows, name, getattr(drafts, name))
    return drafts
