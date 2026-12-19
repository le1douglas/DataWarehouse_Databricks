"""The web apps, one server for all of them, each in its own folder of python/src (core/web_apps.py): its web_app.py
imported here, before ui.run, and the list of them at / (pages/home/home_page.py).

- web_app.py: imports the app's pages, each registering its route under /<name> with @ui.page, and declares WEB_APP
  (core/web_apps.py's WebApp): its title and its start
- a new web app: a new folder with its web_app.py, nothing changed here
- nothing read from the warehouse as the server starts: what a page needs, it reads when it needs it, such as the
  rooms (core/warehouse/rooms.py)
"""

import logging

from nicegui import ui

from _shared.core.web_apps import SRC_DIR, load_web_apps

# the home page (noqa: F401): imported for its @ui.page
from _shared.pages.home import home_page  # noqa: F401

# every web app, its pages' routes registered
load_web_apps()

# __mp_main__: the reload process of ui.run imports this module under that name
if __name__ in {"__main__", "__mp_main__"}:
    # the apps' own info and warning lines in the container's log too, such as a load whose report was not read
    # - httpx warnings only: its info is a line per request, one every POLL_INTERVAL per page following a load
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    # - databricks' sdk too: its info calls a file that is not there a failure, as at every draft made new
    logging.getLogger("databricks.sdk").setLevel(logging.WARNING)
    # - show=False: there is no browser in the container to open
    # - the reload polls python/src only, not the whole repo (the working directory), so a save comes through at once
    # - *.js, *.vue and *.sql too: an app's own elements and the queries, read when their module is imported
    ui.run(
        title="Web apps",
        show=False,
        uvicorn_reload_dirs=str(SRC_DIR),
        uvicorn_reload_includes="*.py, *.js, *.vue, *.sql",
    )
