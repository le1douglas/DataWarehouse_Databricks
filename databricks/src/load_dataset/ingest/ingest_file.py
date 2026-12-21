# the source of a file: a csv in the dataset's landing volume (landing), the delivery ingest_delivery copies to bronze
# - looked up through the files api first. the rest is sql: only the file's hash and header line come back
# - its content_hash: the sha256 of the file's bytes
# - its refusals: a bad name, no file there, not utf-8, or rows read_files cannot parse
import csv

from pyspark.errors import PySparkException
from pyspark.sql import DataFrame, SparkSession

import landing
from delivery import Delivery
from queries import read_query
from refused_at_ingest import RefusedAtIngest

_READ_FILE = read_query("read_file")
_READ_FILE_ROWS = read_query("read_file_rows")

# the error class of read_files that means the file, not the compute: a refusal. any other error fails the task
_NOT_PARSABLE = "FAILED_READ_FILE"


def parse_header(line: str) -> list[str]:
    # the names of a csv's first line, as written, without a byte order mark or a \r
    return next(csv.reader([line.removeprefix("\ufeff").removesuffix("\r")]), [])


def explain_failure(error: PySparkException) -> str | None:
    # a row read_files cannot parse is the file's: its first line, the rest is a java stack trace
    if (error.getCondition() or "").startswith(_NOT_PARSABLE):
        message = str(error).splitlines()[0]
        return f"cannot be parsed: a row has more or fewer fields than the header: {message}"
    return None


def locate(schema_prefix: str, dataset: str, file_name: str) -> str:
    # the file's path in the dataset's volume, or a refusal of a name that is not a bare file name
    return landing.get_path(schema_prefix, dataset, file_name)


def read(spark: SparkSession, path: str) -> Delivery:
    # the file at path: its hash, its header's names and its rows
    if not landing.is_there(path):
        raise RefusedAtIngest(f"no file at {path}")
    content_hash, header_line = _read_file(spark, path)
    if header_line is None:
        raise RefusedAtIngest(f"{path} is not utf-8 text, cannot be parsed", content_hash)
    header = parse_header(header_line)

    def make_rows() -> DataFrame:
        # the header's names, bronze's once checked, each a string: read_files maps a csv's fields by position
        schema = ", ".join(f"`{name}` STRING" for name in header)
        return spark.sql(_READ_FILE_ROWS, args={"path": path, "schema": schema})

    return Delivery(content_hash=content_hash, columns=header, make_rows=make_rows, explain_failure=explain_failure)


def _read_file(spark: SparkSession, path: str) -> tuple[str, str | None]:
    # the file's sha256 and its first line, none when the file is not utf-8
    # - the file was there when looked up (read): one removed since fails the task, as read_files finds nothing
    found = spark.sql(_READ_FILE, args={"path": path}).collect()
    if len(found) != 1:
        raise RefusedAtIngest(f"{path} is not one file: {len(found)} found")
    (file,) = found
    return file["content_hash"], file["header_line"] if file["is_utf8"] else None
