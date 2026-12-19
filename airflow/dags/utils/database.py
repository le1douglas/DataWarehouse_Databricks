# the warehouse as the dags see it: their connection, their queries, and the columns every bronze table shares
# - imported as utils.database: the dags folder is on the python path
import os
from pathlib import Path
from typing import Any

from airflow.providers.databricks.hooks.databricks_sql import DatabricksSqlHook
from databricks.sql.client import Connection

# the load metadata columns (docs/GLOSSARY.md): every bronze table declares them, the source never sends them
# - the same list as bronze's ddl (databricks/src/setup_warehouse/create_tables/create_tables.sql) and the
#   load_metadata_columns var (data_build_tool/dbt_project.yml)
LOAD_METADATA_COLUMNS = ("row_id", "load_id")

# the columns of a bronze table, in its order, in the connection's catalog
# - a string here, not a sql/ file: more than one goal reads it (ingestion, failures_feedback)
_BRONZE_COLUMNS = """
select columns.column_name
from information_schema.columns
where
    columns.table_schema = 'dw_bronze'
    and columns.table_name = :table_name
order by columns.ordinal_position
"""


def connect() -> Connection:
    # the sql warehouse, in the environment's catalog (DBT_CATALOG), as the service principal: airflow's connection
    # databricks_default (docker/compose.yaml)
    # - as a context manager it closes. there is no transaction: each statement is committed on its own
    return DatabricksSqlHook(catalog=os.environ["DBT_CATALOG"]).get_conn()


def query(connection: Connection, sql: str, parameters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    # runs sql and returns its rows, each a dict by column name: empty for a statement that returns none
    # - parameters: bound to the sql's named markers, :name, never pasted into its text
    with connection.cursor() as cursor:
        cursor.execute(sql, parameters or {})
        if cursor.description is None:
            return []
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def get_bronze_column_names(connection: Connection, dataset: str) -> list[str]:
    # the columns of brnz_<dataset> a file sends: without the load metadata columns
    columns = query(connection, _BRONZE_COLUMNS, {"table_name": f"brnz_{dataset}"})
    return [row["column_name"] for row in columns if row["column_name"] not in LOAD_METADATA_COLUMNS]


def read_query(module_file: str, name: str) -> str:
    # a query from sql/<name>.sql next to the module, read once, when the module is imported
    # - module_file: the module's __file__
    return (Path(module_file).parent / "sql" / f"{name}.sql").read_text(encoding="utf-8")
