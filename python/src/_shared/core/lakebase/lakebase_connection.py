"""A call blocks the event loop, a few ms from an app in Databricks, about 30 ms locally: so never on a timer or in
a binding, which would also keep the database awake."""

from functools import cache
from typing import Any, LiteralString

import psycopg
from psycopg import sql
from psycopg_pool import ConnectionPool

from _shared.core.databricks_api import DatabricksApiError, make_database_login
from _shared.settings import DATABASE_ENDPOINT

IDLE_SECONDS = 120
# the database's wake included: every page waits with it
CONNECT_TIMEOUT = 15


type Statement = LiteralString | sql.SQL | sql.Composed


class DatabaseError(RuntimeError): ...


def execute(statement: Statement, parameters: tuple[Any, ...] = ()) -> list[tuple[Any, ...]]:
    """Run again once when the connection is lost, such as one the database closed as it went to sleep: so only
    statements that may run twice."""
    try:
        try:
            return _run(statement, parameters)
        except psycopg.OperationalError:
            return _run(statement, parameters)
    except (psycopg.Error, DatabricksApiError) as error:
        raise DatabaseError(str(error)) from error


def execute_together(statements: list[tuple[Statement, tuple[Any, ...]]]) -> None:
    """Run again once, from the first, when the connection is lost: so only statements that may run twice."""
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
    # the first connection outside the pool: the pool says only that it waited, this one says what went wrong
    psycopg.connect(**_make_connection_arguments()).close()
    # the arguments made again for each connection: its password is a token of an hour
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
