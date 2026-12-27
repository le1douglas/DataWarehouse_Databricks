import csv
import re

from pyspark.errors import PySparkException
from pyspark.sql import DataFrame, SparkSession

from _shared.schema_prefix import SchemaPrefix
from _shared.sql_text import quote, read_query
from load_dataset.ingest._shared.load_request import LoadRequest
from load_dataset.ingest._shared.submission import RefusedAtIngest, Submission

_READ_FILE = read_query(__file__, "read_file")
_READ_FILE_ROWS = read_query(__file__, "read_file_rows")

# a / or \ would reach another folder, and read_files takes * ? [ ] { } as a glob
_FORBIDDEN = re.compile(r"[/\\*?\[\]{}]")

_NOT_PARSABLE = "FAILED_READ_FILE"
# an error's name, not a status: renamed by a databricks update, a missing file would fail the task instead
_NO_FILE = "CF_PATH_DOES_NOT_EXIST_FOR_READ_FILES"


def read_submission(spark: SparkSession, request: LoadRequest) -> Submission:
    path = get_path(request.schema_prefix, request.dataset, request.source_name)
    content_hash, header_line = _read_file(spark, path)
    if header_line is None:
        raise RefusedAtIngest(f"{path} is not utf-8 text, cannot be parsed", uri=path, content_hash=content_hash)
    header = parse_header(header_line)

    def make_rows() -> DataFrame:
        # read_files maps a csv's fields by position
        schema = ", ".join(f"{quote(name)} STRING" for name in header)
        return spark.sql(_READ_FILE_ROWS, args={"path": path, "schema": schema})

    return Submission(
        uri=path, content_hash=content_hash, columns=header, make_rows=make_rows, explain_failure=_explain_failure
    )


def get_path(schema_prefix: SchemaPrefix, dataset: str, file_name: str) -> str:
    if not file_name.strip():
        raise RefusedAtIngest("the file name is empty")
    if found := sorted(set(_FORBIDDEN.findall(file_name))):
        raise RefusedAtIngest(f"the file name {file_name!r} holds {' '.join(found)}: give the name of a file alone")
    if file_name.startswith(("_", ".")):
        raise RefusedAtIngest(f"the file name {file_name!r} starts with {file_name[0]}: such a file reads as empty")
    return f"/Volumes/{schema_prefix.catalog}/{schema_prefix.schema_start}_landing/{dataset}/{file_name}"


def parse_header(line: str) -> list[str]:
    return next(csv.reader([line.removeprefix("\ufeff").removesuffix("\r")]), [])


def _read_file(spark: SparkSession, path: str) -> tuple[str, str | None]:
    try:
        found = spark.sql(_READ_FILE, args={"path": path}).collect()
    except PySparkException as error:
        if error.getCondition() == _NO_FILE:
            raise RefusedAtIngest(f"no file at {path}", uri=path) from error
        raise
    if len(found) != 1:
        raise RefusedAtIngest(f"{path} is not one file: {len(found)} found", uri=path)
    (file,) = found
    return file["content_hash"], file["header_line"] if file["is_utf8"] else None


def _explain_failure(error: PySparkException) -> str | None:
    # the rest is a java stack trace
    if (error.getCondition() or "").startswith(_NOT_PARSABLE):
        message = str(error).splitlines()[0]
        return f"cannot be parsed: a row has more or fewer fields than the header: {message}"
    return None
