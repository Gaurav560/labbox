"""Lostdesk, chapter 20: live updates. Station screens follow new finds with Server-Sent Events."""
from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import FastAPI, Header, status
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel

app = FastAPI()


class FoundItemIn(BaseModel):
    title: str
    station: str


FOUND: dict[int, dict] = {
    1: {"id": 1, "title": "black umbrella", "station": "Riverside"},
    2: {"id": 2, "title": "blue school bag", "station": "Old Market"},
    3: {"id": 3, "title": "silver phone", "station": "Tech Park"},
}


@app.post("/items", status_code=status.HTTP_201_CREATED)
def log_found_item(item: FoundItemIn):
    new_id = max(FOUND) + 1
    FOUND[new_id] = {"id": new_id, **item.model_dump()}
    return FOUND[new_id]


# TODO (task sse_feed): GET /items/feed streams every item whose id is greater than the query parameter since, one
# Server-Sent Event per item. Without since, it streams all of them. After the last item, the answer ends.


# TODO (task sse_resume): each event is called "found" and carries the id of its item. When since is not given, the feed
# starts after the id in the header Last-Event-ID, which a browser sends when it reconnects.
