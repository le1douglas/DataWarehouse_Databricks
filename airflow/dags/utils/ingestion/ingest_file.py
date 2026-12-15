# a file to bronze: brnz_<dataset> gets its rows and ctl_loads its landed row, or ctl_loads gets it
# refused_at_ingest
# - imported as utils.ingestion.ingest_file: the dags folder is on the python path
# - a csv file in the dataset's landing volume (utils.ingestion.landing), looked up through the files api first: no
#   file is its 404, not an error's wording. the rest is sql on the warehouse: the file never leaves databricks
# - a refusal (utils.ingestion.refused_at_ingest) is a file that cannot be a load: a bad name, no file there, not
#   utf-8, loaded before, a header that does not match bronze, or rows read_files cannot parse
import csv

from databricks.sql.client import Connection
from databricks.sql.exc import ServerOperationError

from utils.control import ctl_loads
from utils.database import connect, get_bronze_column_names, query, read_query
from utils.ingestion import landing
from utils.ingestion.refused_at_ingest import RefusedAtIngest

# the queries, in sql/ next to this file
_READ_FILE = read_query(__file__, "read_file")
_INSERT_BRONZE = read_query(__file__, "insert_bronze")

# the error class of read_files that means the file, not the warehouse: a refusal. any other error fails the task
_NOT_PARSABLE = "[FAILED_READ_FILE"


def _read_file(connection: Connection, path: str) -> tuple[str, list[str]]:
    # the file's sha256 and its header, each name as written
    # - the header line is parsed as csv here: only that line leaves the warehouse
    # - the file was there when looked up (ingest): one removed since fails the task, as read_files finds nothing
    found = query(connection, _READ_FILE, {"path": path})
    if len(found) != 1:
        raise RefusedAtIngest(f"{path} is not one file: {len(found)} found")
    (file,) = found
    if not file["is_utf8"]:
        raise RefusedAtIngest(f"{path} is not utf-8 text, cannot be parsed")
    line = file["header_line"].removeprefix("﻿").removesuffix("\r")
    header = next(csv.reader([line]), [])
    return file["content_hash"], header


def _refuse_seen(connection: Connection, content_hash: str) -> None:
    # the same file twice is one load twice
    # - a failed load is a publish that broke, with a good file: it can be sent again
    if loads := ctl_loads.read_loads_not_failed(connection, content_hash):
        listed = ", ".join(f"{load['load_id']} ({load['state']})" for load in loads)
        raise RefusedAtIngest(f"the same file was loaded before: {listed}")


def _check_header(bronze: list[str], dataset: str, header: list[str]) -> None:
    # the header holds bronze's columns, each once, in any order, without the load metadata columns
    problems = []
    if missing := sorted(set(bronze) - set(header)):
        problems.append(f"missing {missing}")
    if extra := sorted(set(header) - set(bronze)):
        problems.append(f"not in bronze {extra}")
    if twice := sorted({name for name in header if header.count(name) > 1}):
        problems.append(f"twice {twice}")
    if problems:
        raise RefusedAtIngest("the header does not match dw_bronze.brnz_" + dataset + ": " + "; ".join(problems))


def _insert_rows(connection: Connection, dataset: str, load_id: str, path: str, header: list[str]) -> int:
    # the file's rows into bronze, in one statement, and how many
    # - the names in the sql are bronze's own, quoted, in the header's order: the header matched them
    columns = ", ".join(f"`{name}`" for name in header)
    sql = _INSERT_BRONZE.format(table=f"`brnz_{dataset}`", columns=columns)
    schema = ", ".join(f"`{name}` STRING" for name in header)
    try:
        (result,) = query(connection, sql, {"load_id": load_id, "path": path, "schema": schema})
    except ServerOperationError as error:
        if _NOT_PARSABLE in str(error):
            raise RefusedAtIngest(
                f"cannot be parsed: a row has more or fewer fields than the header: {error}"
            ) from error
        raise
    return result["num_inserted_rows"]


def ingest(dataset: str, load_id: str, file_name: str) -> None:
    # file_name: a bare name in the dataset's landing volume
    content_hash = None
    path = None

    with connect() as connection:
        # a refusal is recorded, then fails the task
        # - the reason is in ctl_loads (dw_control.ctl_failures__ingest) and in the task's log
        # - uri: the path, or the name when it is not a bare one. content_hash: none when there is no file to hash
        # - any other error (the warehouse down, a bug) records nothing
        try:
            path = landing.get_path(dataset, file_name)
            if landing.get_size(path) is None:
                raise RefusedAtIngest(f"no file at {path}")
            content_hash, header = _read_file(connection, path)
            _refuse_seen(connection, content_hash)
            _check_header(get_bronze_column_names(connection, dataset), dataset, header)
            rows = _insert_rows(connection, dataset, load_id, path, header)
        except RefusedAtIngest as refusal:
            uri = path or file_name
            ctl_loads.insert_load(connection, load_id, dataset, "refused_at_ingest", uri, content_hash, str(refusal))
            raise RefusedAtIngest(f"{dataset}: {uri} refused: {refusal}") from refusal

        # bronze first, then landed: a landed row never exists without its rows
        # - should this write fail, the rows stay in bronze under a load_id ctl_loads does not know: nothing reads
        #   them, and the file can be sent again
        ctl_loads.insert_load(
            connection, load_id, dataset, "landed", path, content_hash, f"{rows} rows stored in bronze"
        )
    print(f"{dataset}: {path} landed as {load_id}, {rows} rows")
