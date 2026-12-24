# the source of a table in the web apps' database, read through unity catalog, where it is the read-only catalog
# webapps_<catalog>: one schema per web app, named after its dataset, its tables in it, such as a draft's
# - the table's rows as they are when the load reads them: its web app sends none while its load runs
# - every column is sent but record_index: they are bronze's, as a file's (ingest_delivery.check_columns)
# - record_index, which every web app's table has: its key, the order of its rows, which its web app decides. not
#   bronze's: its web app checks the draft at Submit and places a failure on its row itself, by its record_index
# - its content_hash: the sha256 of its rows' text, record_index included, in record_index order
#   (table_content_hash.sql)
# - its refusals: a bad table name, no such table, one without record_index
import re

from pyspark.sql import DataFrame, SparkSession

from delivery import Delivery, RefusedAtIngest
from queries import read_columns, read_query

_TABLE_CONTENT_HASH = read_query("table_content_hash")
_READ_TABLE_ROWS = read_query("read_table_rows")

# the column that orders a table's rows
RECORD_INDEX = "record_index"

# a table's name, as postgres keeps an unquoted one: a table of the dataset's schema, never a path to another
_TABLE_NAME = re.compile(r"[a-z][a-z0-9_]*")


def read_delivery(spark: SparkSession, webapps_catalog: str, dataset: str, name: str) -> Delivery:
    # the table: its rows' hash, its columns and its rows
    table = get_table(webapps_catalog, dataset, name)
    columns = read_columns(spark, webapps_catalog, dataset, name)
    if not columns:
        raise RefusedAtIngest(f"no table {table}", uri=table)
    # the rows' order, which their hash needs
    if RECORD_INDEX not in columns:
        raise RefusedAtIngest(f"the table {table} has no {RECORD_INDEX}", uri=table)
    (result,) = spark.sql(_TABLE_CONTENT_HASH.format(columns=_quote(columns)), args={"table": table}).collect()
    sent = [column for column in columns if column != RECORD_INDEX]

    def make_rows() -> DataFrame:
        return spark.sql(_READ_TABLE_ROWS.format(columns=_quote(sent)), args={"table": table})

    return Delivery(uri=table, content_hash=result["content_hash"], columns=sent, make_rows=make_rows)


def _quote(columns: list[str]) -> str:
    # the columns for a query's text, each quoted
    return ", ".join(f"`{column}`" for column in columns)


def get_table(webapps_catalog: str, dataset: str, name: str) -> str:
    # the table, catalog.schema.table, or a refusal of a name that is not a table's
    if not _TABLE_NAME.fullmatch(name):
        raise RefusedAtIngest(f"{name!r} is not a table's name: lowercase letters, digits and _")
    return f"{webapps_catalog}.{dataset}.{name}"
