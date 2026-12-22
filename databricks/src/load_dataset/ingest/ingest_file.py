# the source of a file: a csv a person put in the dataset's landing volume, declared by the bundle
# (databricks/databricks.yml)
# - looked up through the files api, then read with sql: only the file's hash and header line come back
# - its content_hash: the sha256 of the file's bytes
# - its refusals: a bad name, no file there, not utf-8, or a row read_files cannot parse
# - a load never moves or deletes a file, loaded or refused: only dev's reset_database does
import csv
import re

from databricks.sdk import WorkspaceClient
from databricks.sdk.errors import NotFound
from pyspark.errors import PySparkException
from pyspark.sql import DataFrame, SparkSession

from delivery import Delivery, RefusedAtIngest
from queries import read_query

_READ_FILE = read_query("read_file")
_READ_FILE_ROWS = read_query("read_file_rows")

# what a file name may not hold, each a reason of its own
# - a / or a \: it would reach another folder, or another dataset's volume
# - * ? [ ] { }: read_files takes its path as a glob pattern, so the name would match other files
_FORBIDDEN = re.compile(r"[/\\*?\[\]{}]")

# read_files' error class for a row it cannot parse: the file's fault, a refusal. any other error fails the task
_NOT_PARSABLE = "FAILED_READ_FILE"


def read_delivery(spark: SparkSession, schema_prefix: str, dataset: str, file_name: str) -> Delivery:
    # the file of the dataset's volume: its hash, its header's names and its rows
    path = get_path(schema_prefix, dataset, file_name)
    if not _is_there(path):
        raise RefusedAtIngest(f"no file at {path}", uri=path)
    content_hash, header_line = _read_file(spark, path)
    if header_line is None:
        raise RefusedAtIngest(f"{path} is not utf-8 text, cannot be parsed", uri=path, content_hash=content_hash)
    header = parse_header(header_line)

    def make_rows() -> DataFrame:
        # read_files maps a csv's fields by position: the header's names, each a string
        schema = ", ".join(f"`{name}` STRING" for name in header)
        return spark.sql(_READ_FILE_ROWS, args={"path": path, "schema": schema})

    return Delivery(
        uri=path, content_hash=content_hash, columns=header, make_rows=make_rows, explain_failure=_explain_failure
    )


def get_path(schema_prefix: str, dataset: str, file_name: str) -> str:
    # /Volumes/<catalog>/<catalog>_landing/<dataset>/<file_name>, or a refusal of a name that is not a bare file name
    # - a name that starts with _ or .: spark skips such a file as hidden, and would read it as empty
    if not file_name.strip():
        raise RefusedAtIngest("the file name is empty")
    if found := sorted(set(_FORBIDDEN.findall(file_name))):
        raise RefusedAtIngest(f"the file name {file_name!r} holds {' '.join(found)}: give the name of a file alone")
    if file_name.startswith(("_", ".")):
        raise RefusedAtIngest(f"the file name {file_name!r} starts with {file_name[0]}: such a file reads as empty")
    catalog, schema_start = schema_prefix.split(".")
    return f"/Volumes/{catalog}/{schema_start}_landing/{dataset}/{file_name}"


def parse_header(line: str) -> list[str]:
    # the names of a csv's first line, as written, without a byte order mark or a \r
    return next(csv.reader([line.removeprefix("\ufeff").removesuffix("\r")]), [])


def _is_there(path: str) -> bool:
    # no file is the files api's 404, not an error's wording. any other error raises: no privilege, no workspace
    try:
        WorkspaceClient().files.get_metadata(path)
    except NotFound:
        return False
    return True


def _read_file(spark: SparkSession, path: str) -> tuple[str, str | None]:
    # the file's sha256 and its first line, none when the file is not utf-8
    # - a file removed since it was looked up fails the task: read_files finds nothing
    found = spark.sql(_READ_FILE, args={"path": path}).collect()
    if len(found) != 1:
        raise RefusedAtIngest(f"{path} is not one file: {len(found)} found", uri=path)
    (file,) = found
    return file["content_hash"], file["header_line"] if file["is_utf8"] else None


def _explain_failure(error: PySparkException) -> str | None:
    # a row read_files cannot parse: the error's first line, the rest is a java stack trace
    if (error.getCondition() or "").startswith(_NOT_PARSABLE):
        message = str(error).splitlines()[0]
        return f"cannot be parsed: a row has more or fewer fields than the header: {message}"
    return None
