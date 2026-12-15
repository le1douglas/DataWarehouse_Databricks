"""The page at /: every web app, a link to its start under its title."""

from nicegui import ui

from _shared.core.web_apps import WEB_APPS_URL, load_web_apps
from _shared.ui.status_bar import StatusBar, draw_version_label


@ui.page(WEB_APPS_URL)
def draw_home_page() -> None:
    """The status bar, the version at its left, then the web apps, one link each."""
    status_bar = StatusBar("Web apps")
    with status_bar.left:
        draw_version_label()
    with ui.column().classes("w-full items-center"):
        for web_app in load_web_apps():
            ui.link(web_app.title, web_app.home_url).classes("text-lg")
