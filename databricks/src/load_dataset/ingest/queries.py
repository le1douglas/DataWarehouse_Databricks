# the queries of the task, each a file in sql/, run with spark.sql, and the tables' columns, read from the catalog
# - every value is bound to a named marker, :name, never pasted into the text
# - a schema is named with the parameter :schema_prefix, the catalog and the start of its schemas' names:
#   identifier(:schema_prefix || '_bronze.…'), dev.dev_bronze or prod.prod_bronze
from pathlib import Path

from pyspark.sql import SparkSession


def read_query(name: str) -> str:
    # a query from sql/<name>.sql next to this module, read once, when the module that runs it is imported
    return (Path(__file__).parent / "sql" / f"{name}.sql").read_text(encoding="utf-8")


def quote(name: str) -> str:
    # a name for a query's text, quoted: any text names one column or table, never another, a backtick in it written
    # twice
    return f"`{name.replace('`', '``')}`"


def quote_all(names: list[str]) -> str:
    # the names for a query's text, each quoted, in their order
    return ", ".join(quote(name) for name in names)


def read_columns(spark: SparkSession, catalog: str, schema: str, table: str) -> list[str] | None:
    # a table's columns, in its order, from the catalog: none when there is no such table
    # - the catalog's own answer, not a query of information_schema, which takes seconds more
    # - each name quoted: any text, such as a dataset's name from the job, names one table or none, never another
    name = ".".join(quote(part) for part in (catalog, schema, table))
    if not spark.catalog.tableExists(name):
        return None
    return spark.table(name).columns
