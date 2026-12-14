# the warehouse as the dags see it: their connection, their queries, and the columns every bronze table shares
# - imported as utils.database: the dags folder is on the python path
import os
from pathlib import Path

import psycopg

# the load metadata columns (docs/GLOSSARY.md): every bronze table declares them, the source never sends them
# - the same list as bronze's ddl (utils/warehouse_setup/sql/create_tables.sql) and the load_metadata_columns var
#   (data_build_tool/dbt_project.yml)
LOAD_METADATA_COLUMNS = ("row_id", "load_id")

# the columns of a bronze table, in its order
# - a string here, not a sql/ file: more than one goal reads it (ingestion, failures_feedback)
_BRONZE_COLUMNS = """
select columns.column_name
from information_schema.columns
where
    columns.table_schema = 'dw_bronze'
    and columns.table_name = %(table_name)s
order by columns.ordinal_position
"""


def connect(dbname: str | None = None, autocommit: bool = False) -> psycopg.Connection:
    # dbt's connection (data_build_tool/profiles.yml), set on the scheduler (docker/compose.yaml)
    # - as a context manager it commits, or rolls back on an error, then closes
    # dbname: the warehouse when none, another database of the server otherwise, such as postgres
    # autocommit: each statement its own transaction, for what cannot run in one, such as drop database
    return psycopg.connect(
        host=os.environ["DBT_HOST"],
        port=os.environ["DBT_PORT"],
        dbname=dbname or os.environ["DBT_DBNAME"],
        user=os.environ["DBT_USER"],
        password=os.environ["DBT_ENV_SECRET_PASSWORD"],
        autocommit=autocommit,
    )


def get_bronze_column_names(connection: psycopg.Connection, dataset: str) -> list[str]:
    # the columns of brnz_<dataset> a file sends: without the load metadata columns
    columns = connection.execute(_BRONZE_COLUMNS, {"table_name": f"brnz_{dataset}"}).fetchall()
    return [name for (name,) in columns if name not in LOAD_METADATA_COLUMNS]


def read_query(module_file: str, name: str) -> str:
    # a query from sql/<name>.sql next to the module, read once, when the module is imported
    # - module_file: the module's __file__
    # - psycopg reads every % in the text, comments too, as a parameter: write %% for a literal one
    return (Path(module_file).parent / "sql" / f"{name}.sql").read_text(encoding="utf-8")
