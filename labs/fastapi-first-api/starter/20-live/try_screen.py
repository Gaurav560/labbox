"""The screen in the lost-property corner: an HTML page that listens to your feed.
Run it: fastapi dev try_screen.py --host 0.0.0.0 --port 8000 --root-path /preview/fastapi-first-api/8000"""
from fastapi import Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from main import FOUND, app  # your own Lostdesk, with its feed

templates = Jinja2Templates(directory="templates")
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/screen", response_class=HTMLResponse)
def screen(request: Request, station: str = "Riverside"):
    return templates.TemplateResponse(
        request=request, name="screen.html", context={"station": station, "items": list(FOUND.values())}
    )
