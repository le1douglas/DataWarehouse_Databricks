"""The web apps' walks in their database: one table per walk, named after it, in its web app's schema, named after its
dataset, such as journal_entries.morning, one row per position (draft.py). Every call may raise a DatabaseError
(lakebase.py).

- a row: day, the walk's day, the same on every row, record_index, its place, 0 for the first, then its values, every
  one text, the bronze table's columns
- the tables are made by the job setup_warehouse (databricks/src/setup_warehouse/create_webapps_tables/): a server only
  reads and writes rows, and never deletes one but to start the walk again (start)
- a load reads a walk's table itself, through Unity Catalog (databricks/src/load_dataset/ingest/ingest_lakebase.py)
"""

from collections.abc import Iterable

from psycopg import sql

from _shared.core.database import lakebase

# the columns every walk's table has before its values
DAY = "day"
RECORD_INDEX = "record_index"


def read_day(dataset: str, walk: str) -> str | None:
    """The walk's day, yyyy-mm-dd. None when it has no rows."""
    rows = lakebase.execute(sql.SQL("select {} from {} limit 1").format(sql.Identifier(DAY), _table(dataset, walk)))
    return rows[0][0] if rows else None


def read(dataset: str, walk: str, columns: Iterable[str]) -> list[dict[str, str]]:
    """The walk's rows in their order, record_index's, each the columns → its value, null read as empty."""
    names = list(columns)
    statement = sql.SQL("select {} from {} order by {}::int").format(
        sql.SQL(", ").join(map(sql.Identifier, names)), _table(dataset, walk), sql.Identifier(RECORD_INDEX)
    )
    return [{name: value or "" for name, value in zip(names, row, strict=True)} for row in lakebase.execute(statement)]


def start(dataset: str, walk: str, day: str, rows: list[dict[str, str]]) -> None:
    """The walk started again on the day with the rows, in their order, in place of every row it had, in one
    transaction. Two pages starting it at once: the last one's rows stay, the same rows."""
    table = _table(dataset, walk)
    statements: list[tuple[lakebase.Statement, tuple]] = [(sql.SQL("delete from {}").format(table), ())]
    for index, row in enumerate(rows):
        values = {DAY: day, RECORD_INDEX: str(index)} | row
        statements.append(_make_insert(table, values))
    lakebase.execute_together(statements)


def write(dataset: str, walk: str, key: dict[str, str], values: dict[str, str]) -> bool:
    """Sets the values of the row of the key, its other columns as they are. False when there is no such row."""
    statement = sql.SQL("update {} set {} where {} returning true").format(
        _table(dataset, walk), _assign(values), _match(key)
    )
    return bool(lakebase.execute(statement, (*values.values(), *key.values())))


def write_all(dataset: str, walk: str, rows: list[dict[str, str]]) -> None:
    """Sets the values of every row, the list's first the walk's first, in one transaction."""
    table = _table(dataset, walk)
    statements: list[tuple[lakebase.Statement, tuple]] = []
    for index, values in enumerate(rows):
        statement = sql.SQL("update {} set {} where {} = %s").format(
            table, _assign(values), sql.Identifier(RECORD_INDEX)
        )
        statements.append((statement, (*values.values(), str(index))))
    lakebase.execute_together(statements)


def _table(dataset: str, walk: str) -> sql.Composable:
    return sql.Identifier(dataset, walk)


def _assign(values: dict[str, str]) -> sql.Composable:
    return sql.SQL(", ").join(sql.SQL("{} = %s").format(sql.Identifier(name)) for name in values)


def _match(key: dict[str, str]) -> sql.Composable:
    return sql.SQL(" and ").join(sql.SQL("{} = %s").format(sql.Identifier(name)) for name in key)


def _make_insert(table: sql.Composable, values: dict[str, str]) -> tuple[lakebase.Statement, tuple]:
    # a row there already, such as from another page starting the walk at the same moment: replaced
    names = sql.SQL(", ").join(map(sql.Identifier, values))
    replace = sql.SQL(", ").join(sql.SQL("{0} = excluded.{0}").format(sql.Identifier(name)) for name in values)
    statement = sql.SQL("insert into {} ({}) values ({}) on conflict ({}) do update set {}").format(
        table, names, sql.SQL(", ").join(sql.Placeholder() * len(values)), sql.Identifier(RECORD_INDEX), replace
    )
    return statement, tuple(values.values())
