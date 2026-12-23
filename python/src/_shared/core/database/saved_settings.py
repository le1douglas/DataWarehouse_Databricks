"""The values of the persistent settings in the web apps' database (persistent_setting.py), one row per setting that was
set, and a walk's last run (walk_rows.py). Every call may raise a DatabaseError (lakebase.py)."""

from typing import Any

from psycopg.types.json import Jsonb

from _shared.core.database import lakebase


def read(key: str, default: Any) -> Any:
    """The setting's value, the default when it was never set."""
    rows = lakebase.execute("select value from webapps.settings where key = %s", (key,))
    return rows[0][0] if rows else default


def write(key: str, value: Any) -> None:
    """Sets the setting. value: what JSON holds, such as True."""
    lakebase.execute(
        "insert into webapps.settings (key, value) values (%s, %s) "
        "on conflict (key) do update set value = excluded.value, saved_at = now()",
        (key, Jsonb(value)),
    )


def make_delete(key: str) -> tuple[lakebase.Statement, tuple[Any, ...]]:
    """The statement that unsets the setting, for a caller to run with its own in one transaction
    (lakebase.execute_together). Unset already: nothing changes."""
    return "delete from webapps.settings where key = %s", (key,)
