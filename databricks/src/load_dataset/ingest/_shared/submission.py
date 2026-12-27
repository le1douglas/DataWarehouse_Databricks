from collections.abc import Callable
from dataclasses import dataclass

from pyspark.errors import PySparkException
from pyspark.sql import DataFrame


class RefusedAtIngest(Exception):
    # not the refused state: that is a load that failed audit
    def __init__(self, reason: str, uri: str | None = None, content_hash: str | None = None) -> None:
        super().__init__(reason)
        self.uri = uri
        self.content_hash = content_hash


@dataclass(frozen=True)
class Submission:
    # explain_failure: the refusal's reason when the submission is at fault, otherwise None and the task fails
    uri: str
    content_hash: str
    columns: list[str]
    make_rows: Callable[[], DataFrame]
    explain_failure: Callable[[PySparkException], str | None] | None = None
