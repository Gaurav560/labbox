"""A feed that never ends: every new item goes out within a second. Start it instead of main.py."""
import asyncio
from collections.abc import AsyncIterable

from fastapi import FastAPI, status
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel

app = FastAPI()


class FoundItemIn(BaseModel):
    title: str
    station: str


FOUND: dict[int, dict] = {1: {"id": 1, "title": "black umbrella", "station": "Riverside"}}


@app.post("/items", status_code=status.HTTP_201_CREATED)
def log_found_item(item: FoundItemIn):
    new_id = max(FOUND) + 1
    FOUND[new_id] = {"id": new_id, **item.model_dump()}
    return FOUND[new_id]


@app.get("/items/live", response_class=EventSourceResponse)
async def live(since: int = 0) -> AsyncIterable[ServerSentEvent]:
    while True:
        for item in [i for i in FOUND.values() if i["id"] > since]:
            yield ServerSentEvent(data=item)
            since = item["id"]
        await asyncio.sleep(1)
