# a task of the job reset_database (databricks/resources/reset_database.job.yml): every table of dev's web apps'
# database emptied, the drafts' rows and what is kept of each draft, but the settings
# - the tables stay, with their grants: they are made by setup_warehouse (create_webapps_tables.sql). found by their
#   owner, the pipeline's service principal, in any schema, so a new web app's or draft's table is emptied too
# - for good: postgres keeps nothing of a truncated table
# - in python: a sql task runs on the sql warehouse, which does not reach that database
# - signs in as whoever runs the job, the pipeline's service principal, which owns the tables
import argparse

import psycopg
from databricks.sdk import WorkspaceClient
from psycopg import sql

# what a person chose in the settings dialog, not data: schema.table
# - webapps.drafts_metadata is emptied with the drafts: a draft's last Submit goes with its rows
KEPT_TABLES = ["webapps.settings"]


def connect(client: WorkspaceClient, database_branch: str) -> psycopg.Connection:
    # to dev's project, its only branch. refused for any other: webapps-prod has prod's drafts
    if database_branch != "projects/webapps-dev/branches/main":
        raise ValueError(f"database_branch {database_branch}: only dev is reset")
    # primary: the compute that comes with the branch
    endpoint = f"{database_branch}/endpoints/primary"
    return psycopg.connect(
        host=client.postgres.get_endpoint(endpoint).status.hosts.host,
        # a service principal's user name is its application id, which its role is named after
        user=client.current_user.me().user_name,
        password=client.postgres.generate_database_credential(endpoint=endpoint).token,
        dbname="databricks_postgres",
        sslmode="require",
        connect_timeout=30,
    )


def empty_tables(connection: psycopg.Connection) -> list[str]:
    # every table the signed-in role owns but the kept ones, in one statement: all of them or none. returns their
    # names, schema.table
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
    # the environment's branch, projects/<project>/branches/<branch>
    parser.add_argument("--database-branch", required=True)
    arguments = parser.parse_args()

    # one transaction, committed as the block ends
    with connect(WorkspaceClient(), arguments.database_branch) as connection:
        tables = empty_tables(connection)
    print(f"emptied in {arguments.database_branch}: {', '.join(tables) or 'no table'}")


if __name__ == "__main__":
    main()
