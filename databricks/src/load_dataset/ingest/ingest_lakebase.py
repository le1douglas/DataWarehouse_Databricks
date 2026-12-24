import re

from pyspark.sql import DataFrame, SparkSession

from delivery import Delivery, RefusedAtIngest
from queries import quote_all, read_columns, read_query

_TABLE_CONTENT_HASH = read_query("table_content_hash")
_READ_TABLE_ROWS = read_query("read_table_rows")

RECORD_INDEX = "record_index"

# as postgres keeps an unquoted name: never a path to another schema
_TABLE_NAME = re.compile(r"[a-z][a-z0-9_]*")


def read_delivery(spark: SparkSession, webapps_catalog: str, dataset: str, name: str) -> Delivery:
    table = get_table(webapps_catalog, dataset, name)
    columns = read_columns(spark, webapps_catalog, dataset, name)
    if not columns:
        raise RefusedAtIngest(f"no table {table}", uri=table)
    # the rows' hash needs their order
    if RECORD_INDEX not in columns:
        raise RefusedAtIngest(f"the table {table} has no {RECORD_INDEX}", uri=table)
    (result,) = spark.sql(_TABLE_CONTENT_HASH.format(columns=quote_all(columns)), args={"table": table}).collect()
    sent = [column for column in columns if column != RECORD_INDEX]

    def make_rows() -> DataFrame:
        return spark.sql(_READ_TABLE_ROWS.format(columns=quote_all(sent)), args={"table": table})

    return Delivery(uri=table, content_hash=result["content_hash"], columns=sent, make_rows=make_rows)


def get_table(webapps_catalog: str, dataset: str, name: str) -> str:
    if not _TABLE_NAME.fullmatch(name):
        raise RefusedAtIngest(f"{name!r} is not a table's name: lowercase letters, digits and _")
    return f"{webapps_catalog}.{dataset}.{name}"
