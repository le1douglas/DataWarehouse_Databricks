"""The growing rooms, from the warehouse's ref_rooms (seed_rooms.csv), read with a query on the SQL warehouse
(databricks_api.py): the rooms a draft is made with, in the order they are walked. A web app finds its rooms by what
they are, their assigned_stage and room_time, never by a list of its own.

- read once per process, at the first call that needs them, such as a draft made new: that call waits for the query, a
  second, or about 6 more when the warehouse is stopped, and holds the event loop meanwhile. one visitor at a time, so
  accepted over a read at the server's start
- the query failed: the call raises and nothing is kept, so the next call tries again
- a seed changed: read at the server's next start, after setup_warehouse rebuilt ref_rooms
"""

from functools import cache
from pathlib import Path

from _shared.core.warehouse import databricks_api

_ROOMS_QUERY = (Path(__file__).parent / "sql" / "rooms.sql").read_text(encoding="utf-8")


def get_room_names(assigned_stage: str, room_time: str | None = None) -> list[str]:
    """The names of the rooms of the stage, and of the room_time when given, such as morning, in the order they are
    walked.

    - DatabricksApiError: the rooms could not be read
    """
    return [
        row["room"]
        for row in _read_rows()
        if row["assigned_stage"] == assigned_stage and (room_time is None or row["room_time"] == room_time)
    ]


@cache
def _read_rows() -> list[dict[str, str]]:
    """Every room, in walk order, read at the first call of the process, kept after."""
    return databricks_api.query(_ROOMS_QUERY, "silver")
