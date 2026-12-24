"""No NiceGUI: settings.py imports it, and core/ reads settings.py."""

from typing import cast

from psycopg.types.json import Jsonb

from _shared.core.lakebase import lakebase_connection


class PersistentSetting[T]:
    """key: its name in the database, unique across every web app."""

    def __init__(self, key: str, default: T) -> None:
        self.key = key
        self.default = default

    def get(self) -> T:
        """Read from the database each time: never in a binding or on a timer."""
        rows = lakebase_connection.execute("select value from webapps.settings where key = %s", (self.key,))
        return cast(T, rows[0][0]) if rows else self.default

    def set(self, value: T) -> None:
        lakebase_connection.execute(
            "insert into webapps.settings (key, value) values (%s, %s) "
            "on conflict (key) do update set value = excluded.value, saved_at = now()",
            (self.key, Jsonb(value)),
        )
