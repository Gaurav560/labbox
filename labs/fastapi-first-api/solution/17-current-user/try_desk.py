"""Lostdesk with one route more: a clerk changes only the items of their own desk, and a log says who did what.
Run it: fastapi dev try_desk.py --host 0.0.0.0 --port 8000"""
import logging

from fastapi import HTTPException
from pydantic import BaseModel

from main import FOUND, CurrentUser, app  # your own Lostdesk, with its sign-in

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("lostdesk")

FOUND[1]["desk"] = "Riverside"
FOUND[2]["desk"] = "Airport"


class TitleChange(BaseModel):
    title: str


@app.patch("/items/{item_id}")
def change_title(item_id: int, change: TitleChange, user: CurrentUser):
    if item_id not in FOUND:
        raise HTTPException(status_code=404, detail="No item with that id")
    item = FOUND[item_id]
    if user["role"] != "supervisor" and item["desk"] != user["desk"]:
        log.warning("%s was refused item %s of %s", user["username"], item_id, item["desk"])
        raise HTTPException(status_code=403, detail="That item belongs to another desk")
    log.info("%s changed item %s from %r to %r", user["username"], item_id, item["title"], change.title)
    item["title"] = change.title
    return item
