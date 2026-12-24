# a module apart from the task's script: on databricks a script has no __file__, a module it imports has
from pathlib import Path
from typing import LiteralString, cast

import psycopg
from databricks.sdk import WorkspaceClient
from psycopg import sql


def create_webapps_tables(client: WorkspaceClient, database_branch: str, webapps_principal: str) -> None:
    endpoint = f"{database_branch}/endpoints/primary"
    status = client.postgres.get_endpoint(endpoint).status
    host = status.hosts.host if status and status.hosts else None
    if host is None:
        raise RuntimeError(f"Databricks gave no host for {endpoint}")
    text = (Path(__file__).parent / "create_webapps_tables.sql").read_text(encoding="utf-8")
    # psycopg takes only sql written in the code: this file is ours, as safe
    statements = sql.SQL(cast(LiteralString, text))
    with psycopg.connect(
        host=host,
        # a service principal's user name is its application id
        user=client.current_user.me().user_name,
        password=client.postgres.generate_database_credential(endpoint=endpoint).token,
        dbname="databricks_postgres",
        sslmode="require",
        connect_timeout=30,
    ) as connection:
        connection.execute(statements.format(webapps_principal=sql.Identifier(webapps_principal)))
