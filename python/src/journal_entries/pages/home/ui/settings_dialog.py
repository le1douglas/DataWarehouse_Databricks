from nicegui import events, ui

from _shared.core.warehouse.rooms.rooms import get_room_names
from _shared.settings import TIMEZONE
from journal_entries import settings
from journal_entries.core.journal_entry.journal_entry_draft import JournalEntryDraft
from journal_entries.core.walk.walk import get_walk_title


class SettingsDialog(ui.dialog):
    """Read only but the mock pen and always allow review: the settings are changed in settings.py."""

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
    ui.input("Timezone", value=TIMEZONE.key).props("readonly").classes("w-full")
    ui.switch("Mock pen", value=settings.USE_MOCK_PEN.get(), on_change=_set_use_mock_pen)
    ui.switch("Always allow review", value=settings.ALWAYS_ALLOW_REVIEW.get(), on_change=_set_always_allow_review)


def _set_use_mock_pen(event: events.ValueChangeEventArguments) -> None:
    settings.USE_MOCK_PEN.set(event.value)


def _set_always_allow_review(event: events.ValueChangeEventArguments) -> None:
    settings.ALWAYS_ALLOW_REVIEW.set(event.value)


def _show_walk_settings(name: str, walk_settings: settings.WalkSettings) -> None:
    ui.label(get_walk_title(name)).classes("font-bold")
    rooms = get_room_names(walk_settings.assigned_stage, walk_settings.room_time)
    rooms_label = f"Rooms: {walk_settings.assigned_stage}, {walk_settings.room_time}"
    ui.textarea(rooms_label, value=", ".join(rooms)).props("readonly autogrow").classes("w-full")
    ui.input("Benches", value=", ".join(walk_settings.benches)).props("readonly").classes("w-full")
    ui.textarea("Spots", value=", ".join(walk_settings.spots)).props("readonly autogrow").classes("w-full")
    ui.input("Table", value=JournalEntryDraft(name).get_table_name()).props("readonly").classes("w-full")
