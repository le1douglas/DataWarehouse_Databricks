"""The review page of a walk, /journal_entries/<walk>/review: its draft as a grid and its submission. The page is
the shared submit page (_shared/ui/submit/submit_page.py): only what is the walk's own is here."""

from nicegui import ui

from _shared.core import clock
from _shared.ui.submit.submit_page import draw_submit_page
from journal_entries import page_urls
from journal_entries.core.journal_entry.journal_entry_draft import JournalEntryDraft
from journal_entries.core.walk.walk import get_walk_title, is_review_allowed
from journal_entries.settings import ALWAYS_ALLOW_REVIEW, WALKS


@ui.page(page_urls.WALK_REVIEW)
async def draw_walk_review_page(name: str) -> None:
    """The draft of the walk of the name as a grid, each value edited in place. Back to the walk page, where the pen is
    connected again. Done of a submission goes back to the app's start, the walk done. Another name goes back to
    the app's start, a walk not complete to its page (but with always allow review set, settings dialog)."""
    if name not in WALKS:
        ui.navigate.to(page_urls.HOME)
        return
    # kept after a Submit, new once its last Submit was before today, so not reviewed
    draft = JournalEntryDraft(name)
    draft.open(clock.today())
    # reviewed only when submitted: a walk not complete goes back to its page, but with always allow review set
    if not is_review_allowed(draft, ALWAYS_ALLOW_REVIEW.get()):
        ui.navigate.to(page_urls.get_walk_url(name))
        return
    draw_submit_page(
        draft,
        title=f"{get_walk_title(name)}: review",
        back_url=page_urls.get_walk_url(name),
        on_user_done=lambda: ui.navigate.to(page_urls.HOME),
    )
