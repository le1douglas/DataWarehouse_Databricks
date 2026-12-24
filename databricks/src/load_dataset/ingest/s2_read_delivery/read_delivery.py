from pyspark.sql import SparkSession

from load_dataset.ingest._shared.delivery import Delivery
from load_dataset.ingest._shared.load_request import LoadRequest, Source
from load_dataset.ingest.s2_read_delivery import file, lakebase


def read_delivery(spark: SparkSession, request: LoadRequest, source: Source) -> Delivery:
    match source:
        case Source.FILE:
            return file.read_delivery(spark, request)
        case Source.LAKEBASE:
            return lakebase.read_delivery(spark, request)
