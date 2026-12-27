from pyspark.sql import SparkSession

from load_dataset.ingest._shared.load_request import LoadRequest, Source
from load_dataset.ingest._shared.submission import Submission
from load_dataset.ingest.s2_read_submission import file, lakebase


def read_submission(spark: SparkSession, request: LoadRequest, source: Source) -> Submission:
    match source:
        case Source.FILE:
            return file.read_submission(spark, request)
        case Source.LAKEBASE:
            return lakebase.read_submission(spark, request)
