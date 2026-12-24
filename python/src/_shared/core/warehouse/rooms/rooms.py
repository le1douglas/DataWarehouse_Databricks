"""The growing rooms, from the warehouse's ref_rooms (seed_rooms.csv), read with a query on the SQL warehouse
(databricks_api.py): the rooms a draft is made with, in seed_rooms' order. A web app finds its rooms by what
they are, their assigned_stage and room_time, never by a list of its own.

- read once per process, kept until the server stops: started in the background as the server starts (read_ahead), so
  the first draft made new rarely waits for the query, a second, or about 6 more when the warehouse is stopped. a call
  that comes before it ends reads them itself, and holds the event loop meanwhile
- the query failed: the call raises and nothing is kept, so the next call tries again. at the start, a warning logged
- a seed changed: read at the server's next start, after setup_warehouse rebuilt ref_rooms
"""

import asyncio
import logging
from functools import cache

from _shared.core import databricks_api
from _shared.core.databricks_api import DatabricksApiError

logger = logging.getLogger(__name__)

# the growing rooms, in seed_rooms' order
# - ref_rooms without a schema: the caller names it, silver's (databricks_api.query)
# - the columns are never null: ref_rooms' tests
_ROOMS_QUERY = """
select
    room,
    room_time,
    assigned_stage
from ref_rooms
order by record_index
"""


def get_room_names(assigned_stage: str, room_time: str | None = None) -> list[str]:
    """The names of the rooms of the stage, and of the room_time when given, such as morning, in seed_rooms'
    order.

    - DatabricksApiError: the rooms could not be read
    """
    return [
        row["room"]
        for row in _read_rows()
        if row["assigned_stage"] == assigned_stage and (room_time is None or row["room_time"] == room_time)
    ]


async def read_ahead() -> None:
    """Every room read and kept, in a thread, so no page waits for them. Not read: a warning logged, and the first
    call that needs them tries again."""
    try:
        await asyncio.to_thread(_read_rows)
    except DatabricksApiError as error:
        logger.warning("the rooms not read at the start, read again when needed: %r", error)


@cache
def _read_rows() -> list[dict[str, str]]:
    """Every room, in seed_rooms' order, read at the first call of the process, kept after."""
    return databricks_api.query(_ROOMS_QUERY, "silver")
