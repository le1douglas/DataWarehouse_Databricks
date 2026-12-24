import psycopg
from databricks.sdk import WorkspaceClient


def connect(client: WorkspaceClient, database_branch: str) -> psycopg.Connection:
    # database_branch: projects/<project>/branches/<branch>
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
