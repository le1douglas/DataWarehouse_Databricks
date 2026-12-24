from _shared.core.web_apps import WebApp
from grosens_readings import page_urls
from grosens_readings.pages.home import home_page  # noqa: F401
from grosens_readings.settings import TITLE

WEB_APP = WebApp(title=TITLE, home_url=page_urls.HOME)
