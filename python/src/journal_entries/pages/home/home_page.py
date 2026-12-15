"""The page at /journal_entries, the web app's start: which walk, a button for each, to its page
(pages/walk/walk_page.py), and the settings."""

from nicegui import ui

from _shared.core.web_apps import WEB_APPS_URL
from _shared.ui.status_bar import StatusBar, draw_version_label
from journal_entries import page_urls
from journal_entries.core.walk.walk import get_walk_title
from journal_entries.pages.home.ui.settings_dialog import SettingsDialog
from journal_entries.settings import TITLE, WALKS


@ui.page(page_urls.HOME)
def draw_home_page() -> None:
    """Which walk: a button for each, to its page. The status bar: Back to every web app and the version at its
    left, its gear opens the settings."""
    ui.page_title(TITLE)
    settings_dialog = SettingsDialog()
    status_bar = StatusBar("Which walk?", back_url=WEB_APPS_URL)
    with status_bar.left:
        draw_version_label()
    with status_bar.right:
        ui.button(icon="settings", on_click=settings_dialog.open).props("flat round")
    with ui.column().classes("w-full items-center"):
        for name in WALKS:
            ui.button(get_walk_title(name), on_click=lambda name=name: ui.navigate.to(page_urls.get_walk_url(name)))
