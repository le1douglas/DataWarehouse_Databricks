"""The web apps, found by their folders: every folder of python/src without a leading _, each a web app of the same
name, its routes under /<name> (docs/CODING_STANDARDS.md, Web apps). A new one needs nothing changed in _shared.

- _ and .: _shared, __pycache__ and the like, not web apps
- each web app's web_app.py declares WEB_APP, a WebApp: what the server and the page at / know of it
"""

import importlib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

# python/src
SRC_DIR = Path(__file__).parents[2]
# the page that lists every web app (pages/home/home_page.py): where each app's Back ends
WEB_APPS_URL = "/"


@dataclass(frozen=True)
class WebApp:
    """What the page at / knows of a web app.

    - title: its name for people, such as GroSens readings: its link at /
    - home_url: its start, /<its folder>, as its page_urls.py has it
    """

    title: str
    home_url: str


def get_web_app_names() -> list[str]:
    """The name of every web app, its folder's, in alphabetical order."""
    return sorted(
        folder.name for folder in SRC_DIR.iterdir() if folder.is_dir() and not folder.name.startswith(("_", "."))
    )


@cache
def load_web_apps() -> tuple[WebApp, ...]:
    """Every web app, by its folder's order: its web_app.py imported, which registers its pages' routes, and its
    WEB_APP. Imported once, the same tuple at every call."""
    return tuple(importlib.import_module(f"{name}.web_app").WEB_APP for name in get_web_app_names())
