from pyspark.sql import SparkSession

from _shared.sql_text import quote


def read_columns(spark: SparkSession, catalog: str, schema: str, table: str) -> list[str] | None:
    # the catalog's own answer, not information_schema, which takes seconds more
    name = ".".join(quote(part) for part in (catalog, schema, table))
    if not spark.catalog.tableExists(name):
        return None
    return spark.table(name).columns
