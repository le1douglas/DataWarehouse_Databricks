# one delivery to bronze, whatever its source: brnz_<dataset> gets its rows and ctl_loads its landed row, or ctl_loads
# gets it refused_at_ingest
# - the shared part: the dataset and allow_overwrite checked, the delivery found and read by its source (Source), then
#   the loaded-before check, its columns matched to bronze's, its rows copied with a row_id and the load_id
# - a source finds its delivery (locate: its uri, or a refusal of a bad name) and reads it (read: a Delivery, or its own
#   refusals): ingest_file, ingest_lakebase
# - a refusal (refused_at_ingest) is a delivery that cannot be a load: an unknown dataset, allow_overwrite neither true
#   nor false, the source's own refusals, content loaded before (unless the load allows overwrites), or columns that do
#   not match bronze
from collections.abc import Callable
from dataclasses import dataclass

from pyspark.errors import PySparkException
from pyspark.sql import SparkSession

import ctl_loads
from delivery import Delivery
from queries import read_query
from refused_at_ingest import RefusedAtIngest

_BRONZE_COLUMNS = read_query("bronze_columns")
_INSERT_BRONZE = read_query("insert_bronze")

# the load metadata columns (docs/GLOSSARY.md): every bronze table declares them, the source never sends them
# - the same list as bronze's ddl (databricks/src/setup_warehouse/create_tables/create_tables.sql) and the
#   load_metadata_columns var (data_build_tool/dbt_project.yml)
LOAD_METADATA_COLUMNS = ("row_id", "load_id")

# the session's name for the delivery's rows while they are copied
_ROWS_VIEW = "delivery_rows"


@dataclass(frozen=True)
class Source:
    # - locate: the delivery's uri, such as a file's path, or RefusedAtIngest for a name that cannot be one
    # - read: the delivery at the uri, or RefusedAtIngest, such as no file there
    locate: Callable[[], str]
    read: Callable[[SparkSession, str], Delivery]


def parse_allow_overwrite(text: str) -> bool:
    # the job parameter allow_overwrite, true or false as text, any case. audit's var takes the same text
    if text.lower() not in ("true", "false"):
        raise RefusedAtIngest(f"allow_overwrite is {text!r}: give true or false")
    return text.lower() == "true"


def check_columns(bronze: list[str], dataset: str, columns: list[str]) -> None:
    # the delivery holds bronze's columns, each once, in any order, without the load metadata columns
    problems = []
    if missing := sorted(set(bronze) - set(columns)):
        problems.append(f"missing {missing}")
    if extra := sorted(set(columns) - set(bronze)):
        problems.append(f"not in bronze {extra}")
    if twice := sorted({name for name in columns if columns.count(name) > 1}):
        problems.append(f"twice {twice}")
    if problems:
        raise RefusedAtIngest(f"the columns do not match brnz_{dataset}: " + "; ".join(problems))


def _read_bronze_columns(spark: SparkSession, schema_prefix: str, dataset: str) -> list[str]:
    # the columns of brnz_<dataset> a delivery sends: without the load metadata columns
    # - a job parameter takes any text: a dataset is one with a bronze table, checked before a uri is made of its name
    columns = spark.sql(_BRONZE_COLUMNS, args={"schema_prefix": schema_prefix, "dataset": dataset}).collect()
    bronze = [row["column_name"] for row in columns if row["column_name"] not in LOAD_METADATA_COLUMNS]
    if not bronze:
        raise RefusedAtIngest(f"unknown dataset {dataset!r}: no bronze table brnz_{dataset}")
    return bronze


def _refuse_seen(spark: SparkSession, schema_prefix: str, content_hash: str) -> None:
    # the same content twice is one load twice
    # - a failed load is a publish that broke, with good content: it can be sent again. so can a delivery ingest refused
    if loads := ctl_loads.read_loads_not_failed(spark, schema_prefix, content_hash):
        listed = ", ".join(f"{load['load_id']} ({load['state']})" for load in loads)
        raise RefusedAtIngest(f"the same content was loaded before: {listed}")


def _insert_rows(spark: SparkSession, schema_prefix: str, dataset: str, load_id: str, delivery: Delivery) -> int:
    # the delivery's rows into bronze, in one statement, and how many
    # - the names in the sql are bronze's own, quoted, in the delivery's order: they matched them
    # - a failure the source explains, such as a csv row with too many fields, is a refusal: any other fails the task
    delivery.make_rows().createOrReplaceTempView(_ROWS_VIEW)
    parameters = {"schema_prefix": schema_prefix, "dataset": dataset, "load_id": load_id, "rows_view": _ROWS_VIEW}
    text = _INSERT_BRONZE.format(columns=", ".join(f"`{name}`" for name in delivery.columns))
    try:
        (result,) = spark.sql(text, args=parameters).collect()
    except PySparkException as error:
        if reason := delivery.explain_failure(error):
            raise RefusedAtIngest(reason) from error
        raise
    return result["num_inserted_rows"]


def ingest(
    spark: SparkSession,
    schema_prefix: str,
    dataset: str,
    load_id: str,
    allow_overwrite: str,
    source: Source,
    source_name: str,
) -> None:
    # - allow_overwrite: the job's parameter, true or false as text. true lets the same content through again: a load
    #   that replaces the day's rows with the ones it had
    # - source_name: the job's name of the delivery, a file's or a walk's: its uri in ctl_loads when it has none yet
    uri = None
    delivery = None

    # a refusal is recorded, then fails the task
    # - the reason is in ctl_loads (ctl_failures__ingest) and in the task's log
    # - uri: the delivery's, or its name when there is none. content_hash: none when nothing was read
    # - any other error (the compute down, a bug) records nothing
    try:
        bronze = _read_bronze_columns(spark, schema_prefix, dataset)
        is_overwrite_allowed = parse_allow_overwrite(allow_overwrite)
        uri = source.locate()
        delivery = source.read(spark, uri)
        if not is_overwrite_allowed:
            _refuse_seen(spark, schema_prefix, delivery.content_hash)
        check_columns(bronze, dataset, delivery.columns)
        rows = _insert_rows(spark, schema_prefix, dataset, load_id, delivery)
    except RefusedAtIngest as refusal:
        content_hash = delivery.content_hash if delivery else refusal.content_hash
        uri = uri or source_name
        ctl_loads.insert_load(
            spark, schema_prefix, load_id, dataset, "refused_at_ingest", uri, content_hash, str(refusal)
        )
        raise RefusedAtIngest(f"{dataset}: {uri} refused: {refusal}") from refusal

    # bronze first, then landed: a landed row never exists without its rows
    # - should this write fail, the rows stay in bronze under a load_id ctl_loads does not know: nothing reads them, and
    #   the delivery can be sent again
    ctl_loads.insert_load(
        spark, schema_prefix, load_id, dataset, "landed", uri, delivery.content_hash, f"{rows} rows stored in bronze"
    )
    print(f"{dataset}: {uri} landed as {load_id}, {rows} rows")
