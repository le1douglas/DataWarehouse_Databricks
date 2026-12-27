from dataclasses import dataclass
from enum import StrEnum

from _shared.schema_prefix import SchemaPrefix


class Source(StrEnum):
    FILE = "file"
    LAKEBASE = "lakebase"


@dataclass(frozen=True)
class LoadRequest:
    # source and allow_overwrite: any text, as a job parameter is, until check_request
    schema_prefix: SchemaPrefix
    webapps_catalog: str
    load_id: str
    dataset: str
    source: str
    source_name: str
    allow_overwrite: str


@dataclass(frozen=True)
class CheckedRequest:
    bronze_columns: list[str]
    is_overwrite_allowed: bool
    source: Source
