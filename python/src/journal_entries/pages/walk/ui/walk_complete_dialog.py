from nicegui import ui


class WalkCompleteDialog(ui.dialog):
    """Persistent: Review and submit is the only way on. Enter goes to it, as the focus starts on it."""

    def __init__(self, review_url: str) -> None:
        super().__init__()
        self.props("persistent")
        with self, ui.card().classes("items-center"):
            ui.icon("task_alt", color="positive", size="xl")
            ui.label("All measurements are taken").classes("text-lg font-bold")
            ui.button("Review and submit", icon="table_view", on_click=lambda: ui.navigate.to(review_url)).props(
                "autofocus"
            )
