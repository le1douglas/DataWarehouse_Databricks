# python: a sql task runs on the sql warehouse, which does not reach the web apps' database
import argparse
from typing import LiteralString, cast

import psycopg
from databricks.sdk import WorkspaceClient
from psycopg import sql

from _shared.lakebase_connection import connect
from _shared.sql_text import read_query

_CREATE_WEBAPPS_TABLES = read_query(__file__, "create_webapps_tables")


def main() -> None:
    parser = argparse.ArgumentParser()
    # projects/<project>/branches/<branch>
    parser.add_argument("--database-branch", required=True)
    parser.add_argument("--webapps-principal", required=True)
    arguments = parser.parse_args()

    with connect(WorkspaceClient(), arguments.database_branch) as connection:
        create_webapps_tables(connection, arguments.webapps_principal)
    print(f"the web apps' tables are there, in {arguments.database_branch}")


def create_webapps_tables(connection: psycopg.Connection, webapps_principal: str) -> None:
    # psycopg takes only sql written in the code: this file is ours, as safe
    statements = sql.SQL(cast(LiteralString, _CREATE_WEBAPPS_TABLES))
    connection.execute(statements.format(webapps_principal=sql.Identifier(webapps_principal)))
