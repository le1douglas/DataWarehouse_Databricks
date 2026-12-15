"""The page at /grosens_readings: today's draft of GroSens readings as a grid, its submission, and the load of the
submission. The page is the shared submit page (_shared/ui/submit_page.py): only what is GroSens' own is here."""

from nicegui import ui

from _shared.core import clock
from _shared.core.web_apps import WEB_APPS_URL
from _shared.ui.submit_page import draw_submit_page
from grosens_readings import page_urls
from grosens_readings.core.decimal_input import read_decimal_input
from grosens_readings.core.grosens_readings_csv import GrosensReadingsCsv
from grosens_readings.settings import TITLE


@ui.page(page_urls.HOME)
def draw_home_page() -> None:
    """Today's draft, an earlier day's never shown, a cell taking a number only. Back to /. Done of a published load
    only closes its dialog: the grid stays as it is."""
    today = clock.today()
    draw_submit_page(
        # today's: made again from today's copy after a Submit, new the next day
        GrosensReadingsCsv(today),
        title=TITLE,
        subtitle=f"{today:%A %d %B %Y}",
        back_url=WEB_APPS_URL,
        read_cell_input=read_decimal_input,
    )
