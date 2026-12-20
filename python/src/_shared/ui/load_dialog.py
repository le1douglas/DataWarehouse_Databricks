"""The load dialog of a page that submits a file: over the page from the click on Submit, while Databricks is asked
whether today's file is there, the question when it is, then each step of the load as it goes, and, when the load is
published, its end."""

import asyncio
from collections.abc import Callable

from nicegui import ui

from _shared.core.warehouse.load_step import LoadStep
from _shared.ui.failure_status_classes import TEXT_CLASSES

# the replaced rows of a published load: the warn status of a cell's tooltip, its color and its ⚠ (failure_tooltip.py)
_REPLACED_CLASSES = f"font-medium {TEXT_CLASSES['warn']}"
# each status of a step, but running: its icon and its color. a running step has a spinner
_STATUS_ICONS = {
    "pending": ("radio_button_unchecked", "grey"),
    "done": ("check_circle", "positive"),
    "failed": ("cancel", "negative"),
    "skipped": ("remove_circle_outline", "grey"),
}


class LoadDialog(ui.dialog):
    """The file being submitted, then the steps of its load, open from the click on Submit, opened by the page.

    - persistent: Escape and a click outside do not close it, so nothing is edited or submitted while it is open
    - one for the page, opened again with another file each time
    - first a spinner while Databricks is asked (show_checking), then, when today's file is there, the question with
      Cancel and the answer (ask). Submit stopped, by Cancel or an error: closed by the page
    - the steps given by the page's SubmitFlow at each look at the run, drawn again only when they changed
    - a load not published: closed by the page, which shows why
    - a published one: stays open with Upload successful, its replaced rows when there are any, and Done (on_done):
      the page's, through the SubmitFlow (submit_flow.py)
    """

    def __init__(self, on_done: Callable[[], None]) -> None:
        super().__init__()
        self.props("persistent")
        self._file_name = ""
        self._steps: tuple[LoadStep, ...] = ()
        # the answer to the question asked: a future of its own each time it is asked
        self._answer: asyncio.Future[bool] | None = None
        with self, ui.card():
            self._message = ui.label().classes("text-lg")
            with ui.row().classes("items-center no-wrap") as self._checking_box:
                ui.spinner(size="1.5em")
                ui.label("Checking today's submission")
            with ui.column().classes("w-full") as self._question_box:
                self._question = ui.label()
                ui.label("This action cannot be undone").classes("text-caption text-grey-7")
                with ui.row().classes("w-full justify-end"):
                    ui.button("Cancel", on_click=lambda: self._give_answer(False)).props("flat")
                    self._answer_button = ui.button(color="negative", on_click=lambda: self._give_answer(True))
            self._wait_note = ui.label("this may take a few minutes").classes("text-grey")
            self._draw_steps()
            with ui.column().classes("w-full") as self._published_box:
                ui.label("Upload successful")
                self._replaced = ui.label().classes(_REPLACED_CLASSES)
                with ui.row().classes("w-full justify-end"):
                    ui.button("Done", icon="done", on_click=on_done).props("autofocus")

    def show_checking(self, file_name: str) -> None:
        """Opens with the file's name and a spinner, while Submit asks Databricks, before any step of a load."""
        self._show_file(file_name)
        self._checking_box.set_visibility(True)
        self._wait_note.set_visibility(False)
        self.show_steps(())
        self.open()

    async def ask(self, question: str, answer: str, icon: str) -> bool:
        """The question in place of the spinner, with Cancel and the answer's text and icon. True only when the
        answer is clicked. Either way the dialog stays open, the spinner back: the page closes it or shows the
        load."""
        self._checking_box.set_visibility(False)
        self._question.set_text(question)
        self._answer_button.set_text(answer)
        self._answer_button.props(f"icon={icon}")
        self._question_box.set_visibility(True)
        self._answer = asyncio.get_running_loop().create_future()
        try:
            return await self._answer
        finally:
            self._answer = None
            self._question_box.set_visibility(False)
            self._checking_box.set_visibility(True)

    def show(self, file_name: str, steps: tuple[LoadStep, ...]) -> None:
        """Opens, or stays open, with the file's name and the steps of its load so far."""
        self._show_file(file_name)
        self._checking_box.set_visibility(False)
        self._wait_note.set_visibility(True)
        self.show_steps(steps)
        self.open()

    def show_steps(self, steps: tuple[LoadStep, ...]) -> None:
        """The load's steps, drawn again only when they changed."""
        if steps == self._steps:
            return
        self._steps = steps
        self._draw_steps.refresh()

    def show_published(self, replaced_rows: int) -> None:
        """The load's end, when published: how many rows it replaced when any, and Done. Its last steps given before
        (show_steps)."""
        self._message.set_text(f"Submitted {self._file_name}")
        self._wait_note.set_visibility(False)
        self._replaced.set_text(f"⚠ {replaced_rows} {'row' if replaced_rows == 1 else 'rows'} replaced")
        self._replaced.set_visibility(replaced_rows > 0)
        self._published_box.set_visibility(True)

    def _show_file(self, file_name: str) -> None:
        """The file's name, the question and the end of a published load hidden."""
        self._file_name = file_name
        self._message.set_text(f"Submitting {file_name}")
        self._question_box.set_visibility(False)
        self._published_box.set_visibility(False)

    def _give_answer(self, answer: bool) -> None:
        """Cancel or the answer clicked: ask returns it. A second click before it does changes nothing."""
        if self._answer is not None and not self._answer.done():
            self._answer.set_result(answer)

    @ui.refreshable_method
    def _draw_steps(self) -> None:
        for step in self._steps:
            with ui.row().classes("items-center no-wrap"):
                if step.status == "running":
                    ui.spinner(size="1.5em")
                else:
                    icon, color = _STATUS_ICONS[step.status]
                    ui.icon(icon, color=color, size="1.5em")
                ui.label(step.description).classes("text-grey" if step.status in ("pending", "skipped") else "")
