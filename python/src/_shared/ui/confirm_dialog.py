from nicegui import ui


class ConfirmDialog(ui.dialog):
    """Cancel, or the answer that loses something, such as Delete. Enter answers, as the focus starts on it."""

    def __init__(self) -> None:
        super().__init__()
        with self, ui.card():
            self._question = ui.label()
            ui.label("This action cannot be undone").classes("text-caption text-grey-7")
            with ui.row().classes("w-full justify-end"):
                ui.button("Cancel", on_click=self.close).props("flat")
                self._answer = ui.button(color="negative", on_click=lambda: self.submit(True)).props("autofocus")

    async def ask(self, question: str, answer: str, icon: str) -> bool:
        """True only when the answer is clicked."""
        self._question.set_text(question)
        self._answer.set_text(answer)
        self._answer.props(f"icon={icon}")
        return await self is True
