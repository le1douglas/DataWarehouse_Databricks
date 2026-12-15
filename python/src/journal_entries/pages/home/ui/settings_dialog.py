"""The settings dialog of the home page: every setting of settings.py, the app's and the timezone of _shared, read
only, and the mock pen and always allow review."""

from nicegui import events, ui

from _shared.core import clock
from _shared.core.warehouse.rooms import get_room_names
from _shared.settings import TIMEZONE, get_submitted_file_name, get_submitted_files_folder
from journal_entries import settings
from journal_entries.core.journal_entry.journal_entry_csv import JournalEntryCsv
from journal_entries.core.walk.walk import get_walk_title


class SettingsDialog(ui.dialog):
    """Every setting of settings.py as the app read it when it started: what every walk shares, then each walk.

    - every field read only: the settings are changed in settings.py
    - but the mock pen: set here (a persistent setting), used by the next walk page opened
    - and always allow review: set here (a persistent setting), read at each check of Review and Submit
    - opened by the page, such as from the gear of the status bar. OK, Escape or a click outside closes it
    """

    def __init__(self) -> None:
        super().__init__()
        with self, ui.card().classes("w-full"):
            ui.label("Settings").classes("text-lg font-bold")
            _show_shared_settings()
            for name, walk_settings in settings.WALKS.items():
                ui.separator()
                _show_walk_settings(name, walk_settings)
            with ui.row().classes("w-full justify-end"):
                ui.button("OK", on_click=self.close)


def _show_shared_settings() -> None:
    """The timezone, the folders of the submission, in both formats, the mock pen and always allow review."""
    ui.input("Timezone", value=TIMEZONE.key).props("readonly").classes("w-full")
    submit_dir = get_submitted_files_folder(JournalEntryCsv.DATASET)
    ui.input("Submission folder", value=str(submit_dir)).props("readonly").classes("w-full")
    # temporary: the same submission in the old format, as long as a published load writes it
    ui.input("Old submission folder", value=str(settings.OLD_SUBMIT_DIR)).props("readonly").classes("w-full")
    ui.switch("Mock pen", value=settings.USE_MOCK_PEN.get(), on_change=_set_use_mock_pen)
    ui.switch("Always allow review", value=settings.ALWAYS_ALLOW_REVIEW.get(), on_change=_set_always_allow_review)


def _set_use_mock_pen(event: events.ValueChangeEventArguments) -> None:
    settings.USE_MOCK_PEN.set(event.value)


def _set_always_allow_review(event: events.ValueChangeEventArguments) -> None:
    settings.ALWAYS_ALLOW_REVIEW.set(event.value)


def _show_walk_settings(name: str, walk_settings: settings.WalkSettings) -> None:
    """The walk under its name: its rooms as the server read them, benches and spots, its csv, and the name of its
    submission."""
    ui.label(get_walk_title(name)).classes("font-bold")
    rooms = get_room_names(walk_settings.assigned_stage, walk_settings.room_time)
    rooms_label = f"Rooms: {walk_settings.assigned_stage}, {walk_settings.room_time}"
    ui.textarea(rooms_label, value=", ".join(rooms)).props("readonly autogrow").classes("w-full")
    ui.input("Benches", value=", ".join(walk_settings.benches)).props("readonly").classes("w-full")
    ui.textarea("Spots", value=", ".join(walk_settings.spots)).props("readonly autogrow").classes("w-full")
    draft = JournalEntryCsv(name, clock.today())
    ui.input("Csv", value=str(draft.path)).props("readonly").classes("w-full")
    ui.input("Submission name", value=get_submitted_file_name(name, "<yyyy-mm-dd>")).props("readonly").classes("w-full")
