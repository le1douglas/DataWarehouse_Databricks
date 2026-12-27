from _shared.core.web_apps import WebApp
from journal_entries import page_urls
from journal_entries.pages.home import home_page  # noqa: F401
from journal_entries.pages.walk import walk_page  # noqa: F401
from journal_entries.pages.walk_review import walk_review_page  # noqa: F401
from journal_entries.settings import TITLE

WEB_APP = WebApp(title=TITLE, home_url=page_urls.HOME)
