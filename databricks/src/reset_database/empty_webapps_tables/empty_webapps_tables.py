# python: a sql task runs on the sql warehouse, which does not reach the web apps' database
import argparse

import psycopg
from databricks.sdk import WorkspaceClient
from psycopg import sql

from _shared.lakebase_connection import connect
from reset_database._shared.only_dev import refuse_unless_dev

# not drafts_metadata: a draft's last Submit goes with its rows
KEPT_TABLES = ["webapps.settings"]


def main() -> None:
    parser = argparse.ArgumentParser()
    # projects/<project>/branches/<branch>
    parser.add_argument("--database-branch", required=True)
    arguments = parser.parse_args()

    with connect_to_dev(WorkspaceClient(), arguments.database_branch) as connection:
        tables = empty_tables(connection)
    print(f"emptied in {arguments.database_branch}: {', '.join(tables) or 'no table'}")


def connect_to_dev(client: WorkspaceClient, database_branch: str) -> psycopg.Connection:
    refuse_unless_dev("database_branch", database_branch, "projects/webapps-dev/branches/main")
    return connect(client, database_branch)


def empty_tables(connection: psycopg.Connection) -> list[str]:
    rows = connection.execute(
        "select schemaname, tablename from pg_tables "
        "where tableowner = current_user and schemaname || '.' || tablename <> all(%s) "
        "order by schemaname, tablename",
        (KEPT_TABLES,),
    ).fetchall()
    if rows:
        names = sql.SQL(", ").join(sql.Identifier(schema, table) for schema, table in rows)
        connection.execute(sql.SQL("truncate {}").format(names))
    return [f"{schema}.{table}" for schema, table in rows]
