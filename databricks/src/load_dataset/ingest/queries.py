# the queries of the task, each a file in sql/, run with spark.sql
# - every value is bound to a named marker, :name, never pasted into the text
# - a schema is named with the parameter :schema_prefix, the catalog and the start of its schemas' names:
#   identifier(:schema_prefix || '_bronze.…'), dev.dev_bronze or prod.prod_bronze
from pathlib import Path


def read_query(name: str) -> str:
    # a query from sql/<name>.sql next to this module, read once, when the module that runs it is imported
    return (Path(__file__).parent / "sql" / f"{name}.sql").read_text(encoding="utf-8")
