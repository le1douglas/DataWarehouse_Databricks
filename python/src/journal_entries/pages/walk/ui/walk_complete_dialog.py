"""The walk complete dialog of the walk page: over the page once the last entry of the walk is confirmed or skipped."""

from nicegui import ui


class WalkCompleteDialog(ui.dialog):
    """All measurements are taken, and Review and submit, the only way on: to the review page of the walk.

    - persistent: Escape and a click outside do not close it
    - Enter goes to Review and submit, as the focus starts on it
    - opened by the page
    """

    def __init__(self, review_url: str) -> None:
        super().__init__()
        self.props("persistent")
        with self, ui.card().classes("items-center"):
            ui.icon("task_alt", color="positive", size="xl")
            ui.label("All measurements are taken").classes("text-lg font-bold")
            ui.button("Review and submit", icon="table_view", on_click=lambda: ui.navigate.to(review_url)).props(
                "autofocus"
            )
