from pyspark.errors import PySparkException
from pyspark.sql import SparkSession

from _shared.sql_text import quote_all, read_query
from load_dataset.ingest._shared.delivery import Delivery, RefusedAtIngest
from load_dataset.ingest._shared.load_request import LoadRequest

_INSERT_BRONZE = read_query(__file__, "insert_bronze")

_ROWS_VIEW = "delivery_rows"


def copy_to_bronze(spark: SparkSession, request: LoadRequest, delivery: Delivery) -> int:
    delivery.make_rows().createOrReplaceTempView(_ROWS_VIEW)
    parameters = {
        "schema_prefix": str(request.schema_prefix),
        "dataset": request.dataset,
        "load_id": request.load_id,
        "rows_view": _ROWS_VIEW,
    }
    text = _INSERT_BRONZE.format(columns=quote_all(delivery.columns))
    try:
        (result,) = spark.sql(text, args=parameters).collect()
    except PySparkException as error:
        if delivery.explain_failure and (reason := delivery.explain_failure(error)):
            raise RefusedAtIngest(reason) from error
        raise
    return result["num_inserted_rows"]
