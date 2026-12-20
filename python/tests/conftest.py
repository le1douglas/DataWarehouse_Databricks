"""What every test of the web apps shares: a database and a landing volume in memory, so no test reaches Databricks."""

from dataclasses import dataclass, field

import pytest

from _shared.core.database import drafts
from _shared.core.warehouse import landing_files


@dataclass
class FakeStores:
    """The drafts by (dataset, name), and the landing volumes' files by (dataset, file name)."""

    drafts: dict[tuple[str, str], str] = field(default_factory=dict)
    landing: dict[tuple[str, str], bytes] = field(default_factory=dict)
    # run once, between the read and the write of the next change: another page's write
    before_next_write: list = field(default_factory=list)

    def execute(self, statement: str, parameters: tuple = ()) -> list[tuple]:
        """The statements of drafts.py, on the dict."""
        verb = statement.split()[0]
        if verb == "select":
            content = self.drafts.get(parameters)
            return [] if content is None else [(content,)]
        if verb == "insert":
            self.drafts.setdefault(parameters[:2], parameters[2])
            return []
        if verb == "delete":
            self.drafts.pop(parameters, None)
            return []
        content, dataset, name, read_content = parameters
        if self.before_next_write:
            self.before_next_write.pop()()
        if self.drafts.get((dataset, name)) != read_content:
            return []
        self.drafts[dataset, name] = content
        return [(True,)]


@pytest.fixture(autouse=True)
def stores(monkeypatch) -> FakeStores:
    stores = FakeStores()
    monkeypatch.setattr(drafts.lakebase, "execute", stores.execute)
    monkeypatch.setattr(landing_files, "read", lambda dataset, file_name: stores.landing.get((dataset, file_name)))
    return stores
