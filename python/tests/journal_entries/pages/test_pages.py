import asyncio
from collections.abc import Awaitable, Callable

import pytest
from nicegui import ElementFilter, ui
from nicegui.testing import User, user_simulation

from _shared.core import clock
from _shared.core.lakebase.persistent_setting import PersistentSetting
from journal_entries import page_urls
from journal_entries.core.journal_entry import journal_entry_draft
from journal_entries.core.journal_entry.journal_entry_draft import JournalEntryDraft
from journal_entries.pages.home import home_page
from journal_entries.pages.home.ui import settings_dialog
from journal_entries.pages.walk import walk_page
from journal_entries.pages.walk.ui.room_panels import RoomPanels
from journal_entries.pages.walk.ui.room_selector import RoomSelector


@pytest.fixture(autouse=True)
def morning_walk(monkeypatch, drafts) -> None:
    """Each entry's remarks name its room: a card does not show it."""
    for module in (journal_entry_draft, settings_dialog):
        monkeypatch.setattr(module, "get_room_names", lambda *_: ["1.1", "1.2", "1.3"])
    monkeypatch.setattr(PersistentSetting, "get", lambda setting: setting.key == "use_mock_pen")
    JournalEntryDraft("morning").open(clock.today())
    for row in drafts.tables["journal_entries", "morning"]:
        row["remarks"] = f"in {row['room']}"


def _simulate(visit: Callable[[User], Awaitable[None]]) -> None:
    async def run() -> None:
        async with user_simulation() as user:
            # the simulation starts without a page
            ui.page(page_urls.HOME)(home_page.draw_home_page)
            ui.page(page_urls.WALK)(walk_page.draw_walk_page)
            await visit(user)

    asyncio.run(run())


def _get_shown_panel(user: User) -> ui.tab_panel:
    (panels,) = user.find(RoomPanels).elements
    (panel,) = (panel for panel in user.find(ui.tab_panel).elements if panel.props["name"] == panels.value)
    return panel


def _read_shown_remarks(user: User) -> set[str | None]:
    fields = ElementFilter(kind=ui.input, content="remarks").within(instance=_get_shown_panel(user))
    return {field.value for field in fields}


def test_a_walks_button_opens_its_walk():
    async def visit(user: User) -> None:
        await user.open(page_urls.HOME)
        user.find(kind=ui.button, content="Morning walk").click()
        await user.should_see(RoomPanels)
        assert user.back_history == [page_urls.HOME, page_urls.get_walk_url("morning")]

    _simulate(visit)


def test_the_panel_shown_is_the_open_rooms():
    async def visit(user: User) -> None:
        await user.open(page_urls.get_walk_url("morning"))
        with user:
            assert _read_shown_remarks(user) == {"in 1.1"}
            # there and back: the two panels are taken in turn
            for button, room in [("Next", "1.2"), ("Next", "1.3"), ("Prev", "1.2"), ("Prev", "1.1")]:
                user.find(button).click()
                with user.scope(RoomSelector):
                    await user.should_see(room)
                assert _read_shown_remarks(user) == {f"in {room}"}

    _simulate(visit)


def test_a_skip_is_shown_in_the_open_rooms_panel():
    async def visit(user: User) -> None:
        await user.open(page_urls.get_walk_url("morning"))
        user.find("Next").click()
        with user:
            panel = _get_shown_panel(user)
            assert not list(ElementFilter(kind=ui.button, content="Delete").within(instance=panel))
            user.find("Skip").click()
            assert _get_shown_panel(user) is panel
            assert len(list(ElementFilter(kind=ui.button, content="Delete").within(instance=panel))) == 1

    _simulate(visit)
