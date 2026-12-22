# the source of a walk: its table in the web apps' database, read through unity catalog, where it is the read-only
# catalog webapps_<catalog>: one schema per web app, named after its dataset, one table per walk, named after it
# - the walk's rows as they are when the load reads them: the web app sends none while its load runs
# - day, the walk's own, is not sent: every other column is bronze's
# - its content_hash: the sha256 of its rows' text, in record_index order (walk_content_hash.sql)
# - its refusals: a bad walk name, no such table, one without record_index
import re

from pyspark.sql import DataFrame, SparkSession

from delivery import Delivery, RefusedAtIngest
from queries import read_query

_WALK_COLUMNS = read_query("walk_columns")
_WALK_CONTENT_HASH = read_query("walk_content_hash")
_READ_WALK_ROWS = read_query("read_walk_rows")

# the walk's own columns, not sent to bronze
WALK_COLUMNS = ("day",)

# a walk's name, as postgres keeps an unquoted one: a table of the dataset's schema, never a path to another
_WALK_NAME = re.compile(r"[a-z][a-z0-9_]*")


def read_delivery(spark: SparkSession, webapps_catalog: str, dataset: str, walk: str) -> Delivery:
    # the walk's table: its rows' hash, its columns but day, and its rows
    table = get_table(webapps_catalog, dataset, walk)
    found = [row["column_name"] for row in spark.sql(_WALK_COLUMNS, args={"table": table}).collect()]
    if not found:
        raise RefusedAtIngest(f"no walk table {table}", uri=table)
    columns = [name for name in found if name not in WALK_COLUMNS]
    # the rows' order, which their hash needs
    if "record_index" not in columns:
        raise RefusedAtIngest(f"the walk table {table} has no record_index", uri=table)
    quoted = ", ".join(f"`{name}`" for name in columns)
    (result,) = spark.sql(_WALK_CONTENT_HASH.format(columns=quoted), args={"table": table}).collect()

    def make_rows() -> DataFrame:
        return spark.sql(_READ_WALK_ROWS.format(columns=quoted), args={"table": table})

    return Delivery(uri=table, content_hash=result["content_hash"], columns=columns, make_rows=make_rows)


def get_table(webapps_catalog: str, dataset: str, walk: str) -> str:
    # the walk's table, catalog.schema.table, or a refusal of a name that is not a walk's
    if not _WALK_NAME.fullmatch(walk):
        raise RefusedAtIngest(f"the walk {walk!r} is not a walk's name: lowercase letters, digits and _")
    return f"{webapps_catalog}.{dataset}.{walk}"
