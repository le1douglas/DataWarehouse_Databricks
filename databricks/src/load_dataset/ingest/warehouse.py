# the sql warehouse as the jobs' python sees it: the connection, the queries, and the columns every bronze table shares
# - every query names its schema with the parameter :schema_prefix, the catalog and the start of its schemas' names:
#   identifier(:schema_prefix || '_bronze.…'), dev.dev_bronze or prod.prod_bronze
from pathlib import Path
from typing import Any

from databricks import sql
from databricks.sdk.core import Config
from databricks.sql.client import Connection

# the load metadata columns (docs/GLOSSARY.md): every bronze table declares them, the source never sends them
# - the same list as bronze's ddl (databricks/src/setup_warehouse/create_tables/create_tables.sql) and the
#   load_metadata_columns var (data_build_tool/dbt_project.yml)
LOAD_METADATA_COLUMNS = ("row_id", "load_id")


def connect(warehouse_id: str) -> Connection:
    # - the sdk finds the sign-in: the job's own identity in a job, DATABRICKS_HOST, DATABRICKS_CLIENT_ID and
    #   DATABRICKS_CLIENT_SECRET in the dev container. it renews the token itself
    # - as a context manager it closes. there is no transaction: each statement is committed on its own
    config = Config()
    return sql.connect(
        server_hostname=config.hostname,
        http_path=f"/sql/1.0/warehouses/{warehouse_id}",
        credentials_provider=lambda: config.authenticate,
    )


def query(connection: Connection, text: str, parameters: dict[str, Any]) -> list[dict[str, Any]]:
    # runs the sql and returns its rows, each a dict by column name: empty for a statement that returns none
    # - parameters: bound to the sql's named markers, :name, never pasted into its text
    with connection.cursor() as cursor:
        cursor.execute(text, parameters)
        if cursor.description is None:
            return []
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def read_query(name: str) -> str:
    # a query from sql/<name>.sql next to this module, read once, when the module that runs it is imported
    return (Path(__file__).parent / "sql" / f"{name}.sql").read_text(encoding="utf-8")


_BRONZE_COLUMNS = read_query("bronze_columns")


def get_bronze_column_names(connection: Connection, schema_prefix: str, dataset: str) -> list[str]:
    # the columns of brnz_<dataset> a file sends: without the load metadata columns. empty when there is no such table
    columns = query(connection, _BRONZE_COLUMNS, {"schema_prefix": schema_prefix, "dataset": dataset})
    return [row["column_name"] for row in columns if row["column_name"] not in LOAD_METADATA_COLUMNS]
