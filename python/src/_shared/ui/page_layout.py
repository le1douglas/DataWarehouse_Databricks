"""How a page fills the screen, the same for every page that has a grid or panels under its status bar."""

from nicegui import ui


def fill_screen_height() -> None:
    """The page's content the screen's height, so an element with grow fills what the status bar leaves, and more
    scrolls inside it, not the page."""
    ui.query(".nicegui-content").classes("h-screen")
