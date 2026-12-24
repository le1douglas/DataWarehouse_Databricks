"""Every folder of python/src without a leading _ or . is a web app: a new one needs nothing changed in _shared."""

import importlib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

SRC_DIR = Path(__file__).parents[2]
WEB_APPS_URL = "/"


@dataclass(frozen=True)
class WebApp:
    title: str
    home_url: str


def get_web_app_names() -> list[str]:
    return sorted(
        folder.name for folder in SRC_DIR.iterdir() if folder.is_dir() and not folder.name.startswith(("_", "."))
    )


@cache
def load_web_apps() -> tuple[WebApp, ...]:
    return tuple(importlib.import_module(f"{name}.web_app").WEB_APP for name in get_web_app_names())
