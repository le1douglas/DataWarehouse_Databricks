"""Read once per process: a call that comes before read_ahead ends reads them itself, and holds the event loop."""

import asyncio
import logging
from functools import cache

from _shared.core import databricks_api
from _shared.core.databricks_api import DatabricksApiError

logger = logging.getLogger(__name__)

# ref_rooms without a schema: the caller names it, silver's
_ROOMS_QUERY = """
select
    room,
    room_time,
    assigned_stage
from ref_rooms
order by record_index
"""


def get_room_names(assigned_stage: str, room_time: str | None = None) -> list[str]:
    return [
        row["room"]
        for row in _read_rows()
        if row["assigned_stage"] == assigned_stage and (room_time is None or row["room_time"] == room_time)
    ]


async def read_ahead() -> None:
    try:
        await asyncio.to_thread(_read_rows)
    except DatabricksApiError as error:
        logger.warning("the rooms not read at the start, read again when needed: %r", error)


@cache
def _read_rows() -> list[dict[str, str]]:
    return databricks_api.query(_ROOMS_QUERY, "silver")
