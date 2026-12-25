"""Lostdesk with one route more: the title of an item can be corrected, but not by everybody.
Run it: fastapi dev own_desk.py --host 0.0.0.0 --port 8000"""
from fastapi import HTTPException
from pydantic import BaseModel

from main import FOUND, CurrentUser, app  # your own Lostdesk, with its sign-in

FOUND[1]["desk"] = "Riverside"  # every item says at which desk it lies
FOUND[2]["desk"] = "Airport"


class TitleChange(BaseModel):
    title: str


@app.patch("/items/{item_id}")
def correct_title(item_id: int, change: TitleChange, user: CurrentUser):
    if item_id not in FOUND:
        raise HTTPException(status_code=404, detail="No item with that id")
    item = FOUND[item_id]
    if item["desk"] != user["desk"] and user["role"] != "supervisor":
        raise HTTPException(status_code=403, detail="This item lies at another desk")
    item["title"] = change.title
    return item
