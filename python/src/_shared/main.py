import logging

from nicegui import app, background_tasks, ui

from _shared.core.draft import DraftEmptiedError
from _shared.core.lakebase.lakebase_connection import DatabaseError
from _shared.core.warehouse.draft_check import compiled_draft_tests
from _shared.core.warehouse.rooms import rooms
from _shared.core.web_apps import SRC_DIR, load_web_apps
from _shared.pages.home import home_page  # noqa: F401
from _shared.settings import DATABRICKS_APP_PORT

load_web_apps()


def show_not_saved(error: Exception) -> None:
    """Said in the page, as nothing else shows that it was not saved. Every other error is only logged, by NiceGUI."""
    if isinstance(error, DatabaseError):
        ui.notify(f"Not saved, the database not reached: {error}", type="negative", timeout=0, close_button="OK")
    elif isinstance(error, DraftEmptiedError):
        ui.notify(f"Not saved: {error}", type="negative", timeout=0, close_button="OK")


app.on_exception(show_not_saved)
# not awaited: the server starts at once
app.on_startup(lambda: background_tasks.create(rooms.read_ahead(), name="rooms read ahead"))
app.on_startup(
    lambda: background_tasks.create(compiled_draft_tests.read_ahead(), name="compiled draft tests read ahead")
)


# __mp_main__: the reload process of ui.run imports this module under that name
if __name__ in {"__main__", "__mp_main__"}:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # no reload as a databricks app: its code never changes while it runs
    # - *.js and *.vue too: an app's own elements, read when their module is imported
    ui.run(
        title="Web apps",
        show=False,
        port=int(DATABRICKS_APP_PORT or 8080),
        reload=DATABRICKS_APP_PORT is None,
        uvicorn_reload_dirs=str(SRC_DIR),
        uvicorn_reload_includes="*.py, *.js, *.vue",
    )
