# the web apps' tables in their own database, lakebase's postgres, made when missing, and their app's grants on them
# (create_webapps_tables.sql)
# - a module apart from the task's script: on databricks a script has no __file__, a module it imports has
from pathlib import Path

import psycopg
from databricks.sdk import WorkspaceClient
from psycopg import sql


def create_webapps_tables(client: WorkspaceClient, database_branch: str, webapps_principal: str) -> None:
    # primary: the compute that comes with the branch
    endpoint = f"{database_branch}/endpoints/primary"
    statements = sql.SQL((Path(__file__).parent / "create_webapps_tables.sql").read_text(encoding="utf-8"))
    # one transaction: all of the file or nothing
    with psycopg.connect(
        host=client.postgres.get_endpoint(endpoint).status.hosts.host,
        # a service principal's user name is its application id, which its role is named after
        user=client.current_user.me().user_name,
        password=client.postgres.generate_database_credential(endpoint=endpoint).token,
        dbname="databricks_postgres",
        sslmode="require",
        connect_timeout=30,
    ) as connection:
        connection.execute(statements.format(webapps_principal=sql.Identifier(webapps_principal)))
