# python: a sql task runs on the sql warehouse, which does not reach the web apps' database
import argparse

import psycopg
from databricks.sdk import WorkspaceClient
from psycopg import sql

# not drafts_metadata: a draft's last Submit goes with its rows
KEPT_TABLES = ["webapps.settings"]


def connect(client: WorkspaceClient, database_branch: str) -> psycopg.Connection:
    if database_branch != "projects/webapps-dev/branches/main":
        raise ValueError(f"database_branch {database_branch}: only dev is reset")
    endpoint = f"{database_branch}/endpoints/primary"
    status = client.postgres.get_endpoint(endpoint).status
    host = status.hosts.host if status and status.hosts else None
    if host is None:
        raise RuntimeError(f"Databricks gave no host for {endpoint}")
    return psycopg.connect(
        host=host,
        # a service principal's user name is its application id
        user=client.current_user.me().user_name,
        password=client.postgres.generate_database_credential(endpoint=endpoint).token,
        dbname="databricks_postgres",
        sslmode="require",
        connect_timeout=30,
    )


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


def main() -> None:
    parser = argparse.ArgumentParser()
    # projects/<project>/branches/<branch>
    parser.add_argument("--database-branch", required=True)
    arguments = parser.parse_args()

    with connect(WorkspaceClient(), arguments.database_branch) as connection:
        tables = empty_tables(connection)
    print(f"emptied in {arguments.database_branch}: {', '.join(tables) or 'no table'}")


if __name__ == "__main__":
    main()
