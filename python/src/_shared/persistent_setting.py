"""A setting a person changes while the app runs, such as in a settings dialog, kept across restarts: declared in a
web app's settings.py with its default, next to the fixed ones.

- kept in NiceGUI's app.storage.general: one value for every browser, on disk. Only here: settings.py, which core/
  reads, declares a PersistentSetting and never names NiceGUI
"""

from typing import cast

from nicegui import app


class PersistentSetting[T]:
    """One value for every browser, its default until it is set.

    - key: its name in app.storage.general, the same for every web app: unique across them
    - default: changed in settings.py, takes effect for as long as the setting has not been set
    """

    def __init__(self, key: str, default: T) -> None:
        self.key = key
        self.default = default

    def get(self) -> T:
        return cast(T, app.storage.general.get(self.key, self.default))

    def set(self, value: T) -> None:
        app.storage.general[self.key] = value
