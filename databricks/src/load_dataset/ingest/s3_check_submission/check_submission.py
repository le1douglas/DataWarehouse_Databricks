from pyspark.sql import SparkSession

from _shared.sql_text import read_query
from load_dataset.ingest._shared.load_request import CheckedRequest, LoadRequest
from load_dataset.ingest._shared.submission import RefusedAtIngest, Submission

_LOADS_NOT_FAILED = read_query(__file__, "loads_not_failed")


def check_submission(
    spark: SparkSession, request: LoadRequest, checked: CheckedRequest, submission: Submission
) -> None:
    if not checked.is_overwrite_allowed:
        _refuse_loaded_before(spark, request, submission.content_hash)
    check_columns(checked.bronze_columns, request.dataset, submission.columns)


def check_columns(bronze_columns: list[str], dataset: str, columns: list[str]) -> None:
    problems = []
    if missing := sorted(set(bronze_columns) - set(columns)):
        problems.append(f"missing {missing}")
    if extra := sorted(set(columns) - set(bronze_columns)):
        problems.append(f"not in bronze {extra}")
    if twice := sorted({name for name in columns if columns.count(name) > 1}):
        problems.append(f"twice {twice}")
    if problems:
        raise RefusedAtIngest(f"the columns do not match brnz_{dataset}: " + "; ".join(problems))


def _refuse_loaded_before(spark: SparkSession, request: LoadRequest, content_hash: str) -> None:
    parameters = {"schema_prefix": str(request.schema_prefix), "content_hash": content_hash}
    if loads := spark.sql(_LOADS_NOT_FAILED, args=parameters).collect():
        listed = ", ".join(f"{load['load_id']} ({load['state']})" for load in loads)
        raise RefusedAtIngest(f"the same content was loaded before: {listed}")
