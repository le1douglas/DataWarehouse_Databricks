"""The web apps' own database, Lakebase's Postgres: the one place a statement is sent from. What is kept there is
draft_rows.py's and persistent_setting.py's; the warehouse is another database (core/warehouse/databricks_api.py).

- sync: a call blocks the event loop until its answer, a few ms from an app in Databricks, about 30 ms from a local one.
  So never on a timer or in a binding, which would also keep the database awake
- the connections are kept for a while and shared by every page. One idle for IDLE_SECONDS is closed: the database goes
  to sleep once it has none, and wakes with the next one
- its tables are made by the job setup_warehouse, whose service principal owns them
  (databricks/src/setup_warehouse/create_webapps_tables/): a server only reads and writes rows
"""

from functools import cache
from typing import Any

import psycopg
from psycopg import sql
from psycopg_pool import ConnectionPool

from _shared.core.warehouse.databricks_api import DatabricksApiError, make_database_login
from _shared.settings import DATABASE_ENDPOINT

# seconds a connection is kept without use
IDLE_SECONDS = 120
# seconds a call waits for a connection, the database's wake included, before it fails: every page waits with it
CONNECT_TIMEOUT = 15


# a statement: text with %s for each parameter, or composed with psycopg's sql, for names that cannot be parameters
type Statement = str | sql.Composable


class DatabaseError(RuntimeError):
    """The database could not be reached, or refused the statement: its message says why."""


def execute(statement: Statement, parameters: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Runs one statement, committed as it ends, and returns its rows, none for one that returns none.

    - run again once when the connection is lost, such as one the database closed as it went to sleep. It may have run
      the first time: so only statements that may run twice
    """
    try:
        try:
            return _run(statement, parameters)
        except psycopg.OperationalError:
            return _run(statement, parameters)
    except (psycopg.Error, DatabricksApiError) as error:
        raise DatabaseError(str(error)) from error


def execute_together(statements: list[tuple[Statement, tuple[Any, ...]]]) -> None:
    """Runs the statements in one transaction, committed as the last ends: all of them or none.

    - run again once, from the first, when the connection is lost: so only statements that may run twice
    """
    try:
        try:
            _run_together(statements)
        except psycopg.OperationalError:
            _run_together(statements)
    except (psycopg.Error, DatabricksApiError) as error:
        raise DatabaseError(str(error)) from error


def _run(statement: Statement, parameters: tuple[Any, ...]) -> list[tuple[Any, ...]]:
    with _get_pool().connection() as connection:
        cursor = connection.execute(statement, parameters)
        return cursor.fetchall() if cursor.description else []


def _run_together(statements: list[tuple[Statement, tuple[Any, ...]]]) -> None:
    with _get_pool().connection() as connection, connection.transaction():
        for statement, parameters in statements:
            connection.execute(statement, parameters)


@cache
def _get_pool() -> ConnectionPool:
    """The connections, none until the first call. A call that fails keeps nothing: the next one starts again."""
    # the first connection outside the pool: the pool says only that it waited, this one says what went wrong
    psycopg.connect(**_make_connection_arguments()).close()
    # - the arguments made again for each connection: its password is a token of an hour
    return ConnectionPool(
        kwargs=_make_connection_arguments,
        min_size=0,
        max_size=4,
        max_idle=IDLE_SECONDS,
        timeout=CONNECT_TIMEOUT,
        open=True,
    )


def _make_connection_arguments() -> dict[str, Any]:
    login = make_database_login(DATABASE_ENDPOINT)
    return {
        "host": login.host,
        "user": login.user,
        "password": login.password,
        "dbname": "databricks_postgres",
        "sslmode": "require",
        "autocommit": True,
        "connect_timeout": CONNECT_TIMEOUT,
    }
