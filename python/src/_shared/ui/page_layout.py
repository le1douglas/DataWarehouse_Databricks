from nicegui import ui


def fill_screen_height() -> None:
    """So an element with grow fills what the status bar leaves, and more scrolls inside it, not the page."""
    ui.query(".nicegui-content").classes("h-screen")
