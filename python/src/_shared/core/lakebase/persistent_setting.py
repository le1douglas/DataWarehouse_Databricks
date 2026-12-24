"""A setting a person changes while the app runs, such as in a settings dialog, kept across restarts in the web apps'
database, webapps.settings: one row per setting that was set, one value for every browser. Declared in a web app's
settings.py with its default, next to the fixed ones. Every call may raise a DatabaseError (lakebase_connection.py).

- no NiceGUI: settings.py imports it, and core/ reads settings.py
"""

from typing import cast

from psycopg.types.json import Jsonb

from _shared.core.lakebase import lakebase_connection


class PersistentSetting[T]:
    """One value for every browser, its default until it is set.

    - key: its name in the database, the same for every web app: unique across them
    - default: changed in settings.py, takes effect for as long as the setting has not been set
    """

    def __init__(self, key: str, default: T) -> None:
        self.key = key
        self.default = default

    def get(self) -> T:
        """Read from the database each time: never in a binding or on a timer (lakebase_connection.py)."""
        rows = lakebase_connection.execute("select value from webapps.settings where key = %s", (self.key,))
        return cast(T, rows[0][0]) if rows else self.default

    def set(self, value: T) -> None:
        """value: what JSON holds, such as True."""
        lakebase_connection.execute(
            "insert into webapps.settings (key, value) values (%s, %s) "
            "on conflict (key) do update set value = excluded.value, saved_at = now()",
            (self.key, Jsonb(value)),
        )
