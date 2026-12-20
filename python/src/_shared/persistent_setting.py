"""A setting a person changes while the app runs, such as in a settings dialog, kept across restarts: declared in a
web app's settings.py with its default, next to the fixed ones.

- kept in the web apps' database (core/database/saved_settings.py): one value for every browser
"""

from typing import cast

from _shared.core.database import saved_settings


class PersistentSetting[T]:
    """One value for every browser, its default until it is set.

    - key: its name in the database, the same for every web app: unique across them
    - default: changed in settings.py, takes effect for as long as the setting has not been set
    """

    def __init__(self, key: str, default: T) -> None:
        self.key = key
        self.default = default

    def get(self) -> T:
        """Read from the database each time: never in a binding or on a timer (lakebase.py)."""
        return cast(T, saved_settings.read(self.key, self.default))

    def set(self, value: T) -> None:
        saved_settings.write(self.key, value)
