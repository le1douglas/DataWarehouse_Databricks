from pathlib import Path

from pyspark.sql import SparkSession


def read_query(name: str) -> str:
    return (Path(__file__).parent / "sql" / f"{name}.sql").read_text(encoding="utf-8")


def quote(name: str) -> str:
    return f"`{name.replace('`', '``')}`"


def quote_all(names: list[str]) -> str:
    return ", ".join(quote(name) for name in names)


def read_columns(spark: SparkSession, catalog: str, schema: str, table: str) -> list[str] | None:
    # the catalog's own answer, not information_schema, which takes seconds more
    name = ".".join(quote(part) for part in (catalog, schema, table))
    if not spark.catalog.tableExists(name):
        return None
    return spark.table(name).columns
