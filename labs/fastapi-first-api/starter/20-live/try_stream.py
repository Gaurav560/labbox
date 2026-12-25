"""A small app of its own: a train says its next stops, one after the other, as Server-Sent Events."""
import asyncio
from collections.abc import AsyncIterable

from fastapi import FastAPI
from fastapi.sse import EventSourceResponse, ServerSentEvent

app = FastAPI()

STOPS = ["Riverside", "Central", "Old Market", "Airport"]


@app.get("/train", response_class=EventSourceResponse)
async def train() -> AsyncIterable[ServerSentEvent]:
    for stop in STOPS:
        yield ServerSentEvent(data={"next_stop": stop})
        await asyncio.sleep(1)


@app.get("/train/numbered", response_class=EventSourceResponse)
async def numbered_train() -> AsyncIterable[ServerSentEvent]:
    for number, stop in enumerate(STOPS, start=1):
        yield ServerSentEvent(data={"next_stop": stop}, event="stop", id=str(number))
        await asyncio.sleep(1)
