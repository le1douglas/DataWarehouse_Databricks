# what a source hands the shared part of ingest (ingest_delivery): one delivery's rows, ready to be copied into bronze
# - a source is a module that finds and reads one kind of delivery: a file of a landing volume (ingest_file), a walk's
#   table in the web apps' database (ingest_lakebase)
from collections.abc import Callable
from dataclasses import dataclass

from pyspark.errors import PySparkException
from pyspark.sql import DataFrame


def _explain_nothing(error: PySparkException) -> str | None:
    return None


@dataclass(frozen=True)
class Delivery:
    # - content_hash: the sha256 of what arrived, the source's own: a file's bytes, a walk's rows. the loaded-before
    #   check compares it
    # - columns: its column names, as the source names them: bronze's columns, each once, in any order, checked by the
    #   shared part
    # - make_rows: every row, every value text, those columns. made only once the columns matched bronze's, and read
    #   as bronze is written, in one statement
    # - explain_failure: why a failure of that read is the delivery's, not the compute's, as a refusal's reason. none:
    #   not the delivery's, the task fails
    content_hash: str
    columns: list[str]
    make_rows: Callable[[], DataFrame]
    explain_failure: Callable[[PySparkException], str | None] = _explain_nothing
