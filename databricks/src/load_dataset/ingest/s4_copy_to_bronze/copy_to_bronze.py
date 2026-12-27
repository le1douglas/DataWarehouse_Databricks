from pyspark.errors import PySparkException
from pyspark.sql import SparkSession

from _shared.sql_text import quote_all, read_query
from load_dataset.ingest._shared.load_request import LoadRequest
from load_dataset.ingest._shared.submission import RefusedAtIngest, Submission

_INSERT_BRONZE = read_query(__file__, "insert_bronze")

_ROWS_VIEW = "submission_rows"


def copy_to_bronze(spark: SparkSession, request: LoadRequest, submission: Submission) -> int:
    submission.make_rows().createOrReplaceTempView(_ROWS_VIEW)
    parameters = {
        "schema_prefix": str(request.schema_prefix),
        "dataset": request.dataset,
        "load_id": request.load_id,
        "rows_view": _ROWS_VIEW,
    }
    text = _INSERT_BRONZE.format(columns=quote_all(submission.columns))
    try:
        (result,) = spark.sql(text, args=parameters).collect()
    except PySparkException as error:
        if submission.explain_failure and (reason := submission.explain_failure(error)):
            raise RefusedAtIngest(reason) from error
        raise
    return result["num_inserted_rows"]
