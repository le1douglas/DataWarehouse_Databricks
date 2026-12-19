# a file to bronze: brnz_<dataset> gets its rows and ctl_loads its landed row, or ctl_loads gets it
# refused_at_ingest
# - a csv file in the dataset's landing volume (landing), looked up through the files api first. the rest is sql on the
#   warehouse: only the file's header line leaves it
# - a refusal (refused_at_ingest) is a file that cannot be a load: an unknown dataset, a bad name, no file there, not
#   utf-8, loaded before, a header that does not match bronze, or rows read_files cannot parse
import csv

from databricks.sql.client import Connection
from databricks.sql.exc import ServerOperationError

import ctl_loads
import landing
from refused_at_ingest import RefusedAtIngest
from warehouse import get_bronze_column_names, query, read_query

_READ_FILE = read_query("read_file")
_INSERT_BRONZE = read_query("insert_bronze")

# the error class of read_files that means the file, not the warehouse: a refusal. any other error fails the task
_NOT_PARSABLE = "[FAILED_READ_FILE"


def parse_header(line: str) -> list[str]:
    # the names of a csv's first line, as written, without a byte order mark or a \r
    return next(csv.reader([line.removeprefix("\ufeff").removesuffix("\r")]), [])


def check_header(bronze: list[str], dataset: str, header: list[str]) -> None:
    # the header holds bronze's columns, each once, in any order, without the load metadata columns
    problems = []
    if missing := sorted(set(bronze) - set(header)):
        problems.append(f"missing {missing}")
    if extra := sorted(set(header) - set(bronze)):
        problems.append(f"not in bronze {extra}")
    if twice := sorted({name for name in header if header.count(name) > 1}):
        problems.append(f"twice {twice}")
    if problems:
        raise RefusedAtIngest(f"the header does not match brnz_{dataset}: " + "; ".join(problems))


def _read_bronze_columns(connection: Connection, schema_prefix: str, dataset: str) -> list[str]:
    # a job parameter takes any text: a dataset is one with a bronze table, checked before a path is made from its name
    bronze = get_bronze_column_names(connection, schema_prefix, dataset)
    if not bronze:
        raise RefusedAtIngest(f"unknown dataset {dataset!r}: no bronze table brnz_{dataset}")
    return bronze


def _read_file(connection: Connection, path: str) -> tuple[str, str | None]:
    # the file's sha256 and its first line, none when the file is not utf-8
    # - the file was there when looked up (ingest): one removed since fails the task, as read_files finds nothing
    found = query(connection, _READ_FILE, {"path": path})
    if len(found) != 1:
        raise RefusedAtIngest(f"{path} is not one file: {len(found)} found")
    (file,) = found
    return file["content_hash"], file["header_line"] if file["is_utf8"] else None


def _refuse_seen(connection: Connection, schema_prefix: str, content_hash: str) -> None:
    # the same file twice is one load twice
    # - a failed load is a publish that broke, with a good file: it can be sent again. so can a file ingest refused
    if loads := ctl_loads.read_loads_not_failed(connection, schema_prefix, content_hash):
        listed = ", ".join(f"{load['load_id']} ({load['state']})" for load in loads)
        raise RefusedAtIngest(f"the same file was loaded before: {listed}")


def _insert_rows(
    connection: Connection, schema_prefix: str, dataset: str, load_id: str, path: str, header: list[str]
) -> int:
    # the file's rows into bronze, in one statement, and how many
    # - the names in the sql are bronze's own, quoted, in the header's order: the header matched them
    parameters = {
        "schema_prefix": schema_prefix,
        "dataset": dataset,
        "load_id": load_id,
        "path": path,
        "schema": ", ".join(f"`{name}` STRING" for name in header),
    }
    text = _INSERT_BRONZE.format(columns=", ".join(f"`{name}`" for name in header))
    try:
        (result,) = query(connection, text, parameters)
    except ServerOperationError as error:
        if _NOT_PARSABLE in str(error):
            raise RefusedAtIngest(
                f"cannot be parsed: a row has more or fewer fields than the header: {error}"
            ) from error
        raise
    return result["num_inserted_rows"]


def ingest(connection: Connection, schema_prefix: str, dataset: str, load_id: str, file_name: str) -> None:
    # file_name: a bare name in the dataset's landing volume
    content_hash = None
    path = None

    # a refusal is recorded, then fails the task
    # - the reason is in ctl_loads (ctl_failures__ingest) and in the task's log
    # - uri: the path, or the name when there is none. content_hash: none when there is no file to hash
    # - any other error (the warehouse down, a bug) records nothing
    try:
        bronze = _read_bronze_columns(connection, schema_prefix, dataset)
        path = landing.get_path(schema_prefix, dataset, file_name)
        if not landing.is_there(path):
            raise RefusedAtIngest(f"no file at {path}")
        content_hash, header_line = _read_file(connection, path)
        if header_line is None:
            raise RefusedAtIngest(f"{path} is not utf-8 text, cannot be parsed")
        _refuse_seen(connection, schema_prefix, content_hash)
        header = parse_header(header_line)
        check_header(bronze, dataset, header)
        rows = _insert_rows(connection, schema_prefix, dataset, load_id, path, header)
    except RefusedAtIngest as refusal:
        uri = path or file_name
        ctl_loads.insert_load(
            connection, schema_prefix, load_id, dataset, "refused_at_ingest", uri, content_hash, str(refusal)
        )
        raise RefusedAtIngest(f"{dataset}: {uri} refused: {refusal}") from refusal

    # bronze first, then landed: a landed row never exists without its rows
    # - should this write fail, the rows stay in bronze under a load_id ctl_loads does not know: nothing reads them, and
    #   the file can be sent again
    ctl_loads.insert_load(
        connection, schema_prefix, load_id, dataset, "landed", path, content_hash, f"{rows} rows stored in bronze"
    )
    print(f"{dataset}: {path} landed as {load_id}, {rows} rows")
