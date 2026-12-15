"""The grosens_readings web app, as the server finds it (_shared/main.py): one page, /grosens_readings
(pages/home/home_page.py), today's GroSens readings as a grid, and Submit.

- the pages: imported for their @ui.page (noqa: F401)
"""

from _shared.core.web_apps import WebApp
from grosens_readings import page_urls
from grosens_readings.pages.home import home_page  # noqa: F401
from grosens_readings.settings import TITLE

WEB_APP = WebApp(title=TITLE, home_url=page_urls.HOME)
