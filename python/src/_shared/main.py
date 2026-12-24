"""The web apps, one server for all of them, each in its own folder of python/src (core/web_apps.py): its web_app.py
imported here, before ui.run, and the list of them at / (pages/home/home_page.py).

- web_app.py: imports the app's pages, each registering its route under /<name> with @ui.page, and declares WEB_APP
  (core/web_apps.py's WebApp): its title and its start
- a new web app: a new folder with its web_app.py, nothing changed here
- the rooms, and the compiled tests of a draft, read from the warehouse as the server starts, in the background
  (core/warehouse/rooms/rooms.py, core/warehouse/draft_check/compiled_draft_tests.py): a page that needs them before
  they are read reads them itself
"""

import logging

from nicegui import app, background_tasks, ui

from _shared.core.draft import DraftEmptiedError
from _shared.core.lakebase.lakebase_connection import DatabaseError
from _shared.core.warehouse.draft_check import compiled_draft_tests
from _shared.core.warehouse.rooms import rooms
from _shared.core.web_apps import SRC_DIR, load_web_apps

# the home page (noqa: F401): imported for its @ui.page
from _shared.pages.home import home_page  # noqa: F401
from _shared.settings import DATABRICKS_APP_PORT

# every web app, its pages' routes registered
load_web_apps()


def show_not_saved(error: Exception) -> None:
    """The database not reached by a click or a key, such as a value typed or a Confirm, or the draft emptied under
    the page, such as by a reset: said in the page, as nothing else shows that it was not saved. Runs in the page it
    happened in. Every other error is only logged, by NiceGUI."""
    if isinstance(error, DatabaseError):
        ui.notify(f"Not saved, the database not reached: {error}", type="negative", timeout=0, close_button="OK")
    elif isinstance(error, DraftEmptiedError):
        ui.notify(f"Not saved: {error}", type="negative", timeout=0, close_button="OK")


app.on_exception(show_not_saved)
# not awaited: the server starts at once, the query goes on meanwhile
app.on_startup(lambda: background_tasks.create(rooms.read_ahead(), name="rooms read ahead"))
app.on_startup(
    lambda: background_tasks.create(compiled_draft_tests.read_ahead(), name="compiled draft tests read ahead")
)


# __mp_main__: the reload process of ui.run imports this module under that name
if __name__ in {"__main__", "__mp_main__"}:
    # the apps' own info and warning lines in the container's log too, such as a load whose outcome was not read
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # - show=False: there is no browser in the container to open
    # - as a databricks app: the port it gives, and no reload, as its code never changes while it runs
    # - the reload polls python/src only, not the whole repo (the working directory), so a save comes through at once
    # - *.js and *.vue too: an app's own elements, read when their module is imported
    ui.run(
        title="Web apps",
        show=False,
        port=int(DATABRICKS_APP_PORT or 8080),
        reload=DATABRICKS_APP_PORT is None,
        uvicorn_reload_dirs=str(SRC_DIR),
        uvicorn_reload_includes="*.py, *.js, *.vue",
    )
