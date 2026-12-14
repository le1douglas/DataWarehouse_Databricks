# column level lineage: each staging column → the file's columns it is made from
# - imported as utils.failures_feedback.lineage: the dags folder is on the python path
# - a failure's field is a staging column: absolute_position comes from room, bench and spot, local_date from
#   date_time. the user fixes the file's columns
# - from the staging sql as audit compiled it, with sqlglot. not stored in the warehouse
import os
from pathlib import Path

from sqlglot import exp, parse_one
from sqlglot.lineage import lineage

from utils.database import LOAD_METADATA_COLUMNS, connect, get_bronze_column_names
from utils.dbt_task import DBT_STATE_FOLDER_LOAD

# the compiled sql dbt wrote in the load dag's folder
# - written by audit. not compiled_code in manifest.json: publish writes the manifest again without staging
_COMPILED_STAGING = "target/compiled/data_build_tool/models/staging"


def get_staging_lineage(staging_sql: str, file_columns: list[str]) -> dict[str, tuple[str, ...]]:
    # staging_sql: stg_<dataset> compiled, selecting from its one bronze table
    # file_columns: the bronze table's columns a file sends (utils.database.get_bronze_column_names)
    # - each staging column → its file columns, in file_columns' order
    # - a column made only from the load metadata columns, such as row_id, has none
    # - the bronze table's columns come from here: select_load is a select *
    query = parse_one(staging_sql, dialect="databricks")
    (bronze,) = [table for table in query.find_all(exp.Table) if table.db == "dw_bronze"]
    table_columns = {column: "string" for column in (*LOAD_METADATA_COLUMNS, *file_columns)}
    schema = {bronze.catalog: {bronze.db: {bronze.name: table_columns}}}
    result = {}
    for select in query.selects:
        column = select.alias_or_name
        root = lineage(column, query, schema=schema, dialect="databricks")
        # the leaves: the bronze table's columns, named <table>.<column>
        leaves = {node.name.split(".")[-1] for node in root.walk() if not node.downstream}
        result[column] = tuple(name for name in file_columns if name in leaves)
    return result


def read_staging_lineage(dataset: str) -> dict[str, tuple[str, ...]]:
    # get_staging_lineage of stg_<dataset> as the last audit compiled it, with brnz_<dataset>'s columns
    folder = Path(os.path.expandvars(DBT_STATE_FOLDER_LOAD)) / _COMPILED_STAGING
    staging_sql = (folder / f"stg_{dataset}.sql").read_text(encoding="utf-8")
    with connect() as connection:
        file_columns = get_bronze_column_names(connection, dataset)
    return get_staging_lineage(staging_sql, file_columns)


def split_field(field: str) -> list[str]:
    # a failure's field (dw_control.ctl_failures__rows) → its staging columns
    # - one column, or several joined by ", ": a test's columns are plain names, so the split is exact
    return field.split(", ")


def get_field_cells(field: str | None, columns_lineage: dict[str, tuple[str, ...]]) -> tuple[str, ...] | None:
    # a failure's field → the file's columns to highlight
    # - every file column of each staging column, once
    # - none: no field, the whole row
    if field is None:
        return None
    cells = {}
    for column in split_field(field):
        if column not in columns_lineage:
            raise ValueError(f"field {field!r}: {column} is not a staging column {sorted(columns_lineage)}")
        cells.update(dict.fromkeys(columns_lineage[column]))
    return tuple(cells)
