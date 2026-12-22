# what a source of ingest hands back: the delivery it read (Delivery), or why it cannot be a load (RefusedAtIngest)
# - a source is a module that finds and reads one kind of delivery: ingest_file, ingest_lakebase
from collections.abc import Callable
from dataclasses import dataclass

from pyspark.errors import PySparkException
from pyspark.sql import DataFrame


class RefusedAtIngest(Exception):
    # a delivery that cannot be a load: ctl_loads gets it as refused_at_ingest, its message the reason, bronze no rows
    # - uri, content_hash: what was found and read before the refusal, when anything was
    # - not the refused state: that is a load that failed its data tests in audit
    def __init__(self, reason: str, uri: str | None = None, content_hash: str | None = None) -> None:
        super().__init__(reason)
        self.uri = uri
        self.content_hash = content_hash


def _explain_nothing(error: PySparkException) -> str | None:
    return None


@dataclass(frozen=True)
class Delivery:
    # - uri: where it was read, a file's path or a walk's table
    # - content_hash: the sha256 of what arrived, compared by the loaded-before check
    # - columns: its column names as the source sends them, checked against bronze's
    # - make_rows: its rows, every value text, read only as bronze is written, in one statement
    # - explain_failure: why reading the rows failed, as a refusal's reason, when the delivery is at fault. none when
    #   it is not, such as the compute down: the task fails
    uri: str
    content_hash: str
    columns: list[str]
    make_rows: Callable[[], DataFrame]
    explain_failure: Callable[[PySparkException], str | None] = _explain_nothing
