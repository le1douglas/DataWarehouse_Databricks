"""The page at /grosens_readings: today's draft of GroSens readings as a grid, its submission, and the load of the
submission. The page is the shared submit page (_shared/ui/submit_page.py): only what is GroSens' own is here."""

from nicegui import ui

from _shared.core import clock
from _shared.core.warehouse.submission import open_draft
from _shared.core.web_apps import WEB_APPS_URL
from _shared.ui.submit_page import draw_submit_page
from grosens_readings import page_urls
from grosens_readings.core.decimal_input import read_decimal_input
from grosens_readings.core.grosens_readings_draft import GrosensReadingsDraft
from grosens_readings.settings import TITLE


@ui.page(page_urls.HOME)
async def draw_home_page() -> None:
    """The draft, an earlier day's shown only until it is sent, a cell taking a number only. Back to /. Done of a
    published load only closes its dialog: the grid stays as it is."""
    today = clock.today()
    # kept after a Submit, new the next day once it was sent
    draft = GrosensReadingsDraft(today)
    await open_draft(draft, today)
    draw_submit_page(
        draft,
        title=TITLE,
        subtitle=f"{draft.get_day():%A %d %B %Y}",
        back_url=WEB_APPS_URL,
        read_cell_input=read_decimal_input,
    )
