"""The web apps' drafts in their database: one table per draft, named after it, in its web app's schema, named after its
dataset, such as journal_entries.morning, one row per key of its unit (draft.py). Every call may raise a DatabaseError
(lakebase_connection.py).

- a row: record_index, its place, 0 for the first, then its values, every one text, the bronze table's columns. the
  table is what a load sends, nothing of the draft's own
- the day of the draft's last Submit: in webapps.drafts_metadata, a row per draft, saved by Submit once its load has
  started, deleted as the draft starts again (start), in the same transaction as its new rows: new rows never
  meet an old Submit
- the tables are made by the job setup_warehouse (databricks/src/setup_warehouse/create_webapps_tables/): a server only
  reads and writes rows, and never deletes one but to start the draft again (start)
- a load reads a draft's table itself, through Unity Catalog (databricks/src/load_dataset/ingest/ingest_lakebase.py)
"""

from collections.abc import Iterable
from datetime import date

from psycopg import sql

from _shared.core.lakebase import lakebase_connection

# the column every draft's table has before its values
RECORD_INDEX = "record_index"


def get_table_name(dataset: str, draft: str) -> str:
    """The draft's table as people read it, <dataset>.<draft>: what _table names in a statement."""
    return f"{dataset}.{draft}"


def has_rows(dataset: str, draft: str) -> bool:
    """Whether the draft has rows: none before its first start, or after a reset."""
    return bool(lakebase_connection.execute(sql.SQL("select 1 from {} limit 1").format(_table(dataset, draft))))


def read_last_submitted_on(dataset: str, draft: str) -> date | None:
    """The day of the draft's last Submit whose load started. None when it was not sent since it started."""
    rows = lakebase_connection.execute(
        "select last_submitted_on from webapps.drafts_metadata where dataset = %s and draft = %s", (dataset, draft)
    )
    return rows[0][0] if rows else None


def write_last_submitted_on(dataset: str, draft: str, day: date) -> None:
    """Saves the day of the Submit whose load has just started, in place of the one before."""
    lakebase_connection.execute(
        "insert into webapps.drafts_metadata (dataset, draft, last_submitted_on) values (%s, %s, %s) "
        "on conflict (dataset, draft) do update set last_submitted_on = excluded.last_submitted_on, saved_at = now()",
        (dataset, draft, day),
    )


def read(dataset: str, draft: str, columns: Iterable[str]) -> list[dict[str, str]]:
    """The draft's rows in their order, record_index's, each the columns → its value, null read as empty."""
    names = list(columns)
    statement = sql.SQL("select {} from {} order by {}::int").format(
        sql.SQL(", ").join(map(sql.Identifier, names)), _table(dataset, draft), sql.Identifier(RECORD_INDEX)
    )
    return [
        {name: value or "" for name, value in zip(names, row, strict=True)}
        for row in lakebase_connection.execute(statement)
    ]


def start(dataset: str, draft: str, rows: list[dict[str, str]]) -> None:
    """The draft started again with the rows, in their order, in place of every row it had, its last Submit forgotten,
    in one transaction. Two pages starting it at once: the last one's rows stay, the same rows."""
    table = _table(dataset, draft)
    statements: list[tuple[lakebase_connection.Statement, tuple]] = [
        (sql.SQL("delete from {}").format(table), ()),
        ("delete from webapps.drafts_metadata where dataset = %s and draft = %s", (dataset, draft)),
    ]
    for index, row in enumerate(rows):
        values = {RECORD_INDEX: str(index)} | row
        statements.append(_make_insert(table, values))
    lakebase_connection.execute_together(statements)


def write(dataset: str, draft: str, key: dict[str, str], values: dict[str, str]) -> bool:
    """Sets the values of the row of the key, its other columns as they are. False when there is no such row."""
    statement = sql.SQL("update {} set {} where {} returning true").format(
        _table(dataset, draft), _assign(values), _match(key)
    )
    return bool(lakebase_connection.execute(statement, (*values.values(), *key.values())))


def write_all(dataset: str, draft: str, rows: list[dict[str, str]]) -> None:
    """Sets the values of every row, the list's first the draft's first, in one transaction."""
    table = _table(dataset, draft)
    statements: list[tuple[lakebase_connection.Statement, tuple]] = []
    for index, values in enumerate(rows):
        statement = sql.SQL("update {} set {} where {} = %s").format(
            table, _assign(values), sql.Identifier(RECORD_INDEX)
        )
        statements.append((statement, (*values.values(), str(index))))
    lakebase_connection.execute_together(statements)


def _table(dataset: str, draft: str) -> sql.Composable:
    return sql.Identifier(dataset, draft)


def _assign(values: dict[str, str]) -> sql.Composable:
    return sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(name)) for name in values)


def _match(key: dict[str, str]) -> sql.Composable:
    return sql.SQL(" and ").join(sql.SQL("{} = %s").format(sql.Identifier(name)) for name in key)


def _make_insert(table: sql.Composable, values: dict[str, str]) -> tuple[lakebase_connection.Statement, tuple]:
    # a row there already, such as from another page starting the draft at the same moment: replaced
    names = sql.SQL(", ").join(map(sql.Identifier, values))
    replace = sql.SQL(", ").join(sql.SQL("{0} = excluded.{0}").format(sql.Identifier(name)) for name in values)
    statement = sql.SQL("insert into {} ({}) values ({}) on conflict ({}) do update set {}").format(
        table, names, sql.SQL(", ").join(sql.Placeholder() * len(values)), sql.Identifier(RECORD_INDEX), replace
    )
    return statement, tuple(values.values())
