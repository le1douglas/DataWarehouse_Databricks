# one delivery to bronze, whatever its source: brnz_<dataset> gets its rows and ctl_loads its landed row, or ctl_loads
# gets it refused_at_ingest, and the task fails
# - the steps: the job's parameters checked, the delivery read by its source (ingest_file, ingest_lakebase), checked
#   against what the warehouse has, then copied to bronze
from pyspark.errors import PySparkException
from pyspark.sql import SparkSession

import ctl_loads
import ingest_file
import ingest_lakebase
from delivery import Delivery, RefusedAtIngest
from queries import read_columns, read_query

_INSERT_BRONZE = read_query("insert_bronze")

# the job parameter source: where the delivery is read
# - file: source_name is a file's bare name in the dataset's landing volume
# - lakebase: source_name is a table's name, in the dataset's schema of the web apps' catalog, such as a walk's
SOURCES = ("file", "lakebase")

# the load metadata columns (docs/GLOSSARY.md): every bronze table declares them, the source never sends them
# - the same list as bronze's ddl (databricks/src/setup_warehouse/create_tables/create_tables.sql) and the
#   load_metadata_columns var (data_build_tool/dbt_project.yml)
LOAD_METADATA_COLUMNS = ("row_id", "load_id")

# the session's name for the delivery's rows while they are copied
_ROWS_VIEW = "delivery_rows"


def ingest(
    spark: SparkSession,
    schema_prefix: str,
    webapps_catalog: str,
    dataset: str,
    load_id: str,
    source: str,
    source_name: str,
    allow_overwrite: str,
) -> None:
    # - allow_overwrite: true or false as text. true lets the same content through again: a load that replaces the
    #   rows it had
    # - any error but a refusal (the compute down, a bug) records nothing and fails the task
    delivery = None
    try:
        bronze, is_overwrite_allowed = check_parameters(spark, schema_prefix, dataset, source, allow_overwrite)
        delivery = _read_delivery(spark, schema_prefix, webapps_catalog, dataset, source, source_name)
        _check_delivery(spark, schema_prefix, dataset, bronze, delivery, is_overwrite_allowed)
        rows = _copy_to_bronze(spark, schema_prefix, dataset, load_id, delivery)
    except RefusedAtIngest as refusal:
        # the uri and the hash of what was read, the job's name of the delivery when nothing was found
        uri = delivery.uri if delivery else refusal.uri or source_name
        content_hash = delivery.content_hash if delivery else refusal.content_hash
        ctl_loads.insert_load(
            spark, schema_prefix, load_id, dataset, "refused_at_ingest", uri, content_hash, str(refusal)
        )
        raise RefusedAtIngest(f"{dataset}: {uri} refused: {refusal}") from refusal

    # bronze first, then landed: a landed row never exists without its rows
    # - should this write fail, the rows stay in bronze under a load_id ctl_loads does not know: nothing reads them, and
    #   the delivery can be sent again
    ctl_loads.insert_load(
        spark,
        schema_prefix,
        load_id,
        dataset,
        "landed",
        delivery.uri,
        delivery.content_hash,
        f"{rows} rows stored in bronze",
    )
    print(f"{dataset}: {delivery.uri} landed as {load_id}, {rows} rows")


def check_parameters(
    spark: SparkSession, schema_prefix: str, dataset: str, source: str, allow_overwrite: str
) -> tuple[list[str], bool]:
    # the job's parameters, each any text: bronze's columns and whether the load may overwrite, or a refusal
    # - the dataset first, before a uri is made of its name
    bronze = _read_bronze_columns(spark, schema_prefix, dataset)
    if allow_overwrite.lower() not in ("true", "false"):
        raise RefusedAtIngest(f"allow_overwrite is {allow_overwrite!r}: give true or false")
    if source not in SOURCES:
        raise RefusedAtIngest(f"unknown source {source!r}: give one of {', '.join(SOURCES)}")
    return bronze, allow_overwrite.lower() == "true"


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
    # the columns of brnz_<dataset> a delivery sends: a dataset is one with a bronze table
    catalog, schema_start = schema_prefix.split(".")
    columns = read_columns(spark, catalog, f"{schema_start}_bronze", f"brnz_{dataset}") or []
    bronze = [name for name in columns if name not in LOAD_METADATA_COLUMNS]
    if not bronze:
        raise RefusedAtIngest(f"unknown dataset {dataset!r}: no bronze table brnz_{dataset}")
    return bronze


def _read_delivery(
    spark: SparkSession, schema_prefix: str, webapps_catalog: str, dataset: str, source: str, source_name: str
) -> Delivery:
    # the source is a known one: check_parameters refused any other
    if source == "file":
        return ingest_file.read_delivery(spark, schema_prefix, dataset, source_name)
    return ingest_lakebase.read_delivery(spark, webapps_catalog, dataset, source_name)


def _check_delivery(
    spark: SparkSession,
    schema_prefix: str,
    dataset: str,
    bronze: list[str],
    delivery: Delivery,
    is_overwrite_allowed: bool,
) -> None:
    # the same content twice is one load twice, unless the load may overwrite
    # - a failed load is a publish that broke, with good content: it can be sent again. so can a delivery ingest refused
    if not is_overwrite_allowed:
        if loads := ctl_loads.read_loads_not_failed(spark, schema_prefix, delivery.content_hash):
            listed = ", ".join(f"{load['load_id']} ({load['state']})" for load in loads)
            raise RefusedAtIngest(f"the same content was loaded before: {listed}")
    check_columns(bronze, dataset, delivery.columns)


def _copy_to_bronze(spark: SparkSession, schema_prefix: str, dataset: str, load_id: str, delivery: Delivery) -> int:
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
