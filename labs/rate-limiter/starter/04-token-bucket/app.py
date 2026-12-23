"""Pinpoint: a PIN code lookup API for partners (delivery apps, banks, shops).
Every request carries the partner's API key in the X-API-Key header.
Start it with: bash run.sh"""
import asyncio
import json
import math
import os
import time
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

import limiter

app = FastAPI(title="Pinpoint")
HERE = Path(__file__).parent
STARTED = time.time()
PINCODES = {p["pin"]: p for p in json.loads((HERE / "pincodes.json").read_text())}

# Pinpoint's database answers 5 lookups at a time, in about 20 ms each.
# This stand-in behaves the same way, so you can see a flood's effect on one machine.
DATABASE = asyncio.Semaphore(5)


async def look_up(pin: str) -> dict | None:
    async with DATABASE:
        await asyncio.sleep(0.02)
        return PINCODES.get(pin)


@app.get("/health")
async def health():
    """Is Pinpoint running, on which port, from which folder, and since when? run.sh and Check ask this."""
    return {"ok": True, "port": os.environ.get("PORT"), "folder": HERE.name, "started": STARTED}


def too_many(detail: str, wait: float) -> HTTPException:
    """A 429 answer that says how long to wait, in whole seconds."""
    return HTTPException(status_code=429, detail=detail, headers={"Retry-After": str(max(1, math.ceil(wait)))})


@app.get("/pin/{pin}")
async def pin_lookup(pin: str, x_api_key: str = Header()):
    wait = limiter.take(x_api_key)
    if wait:
        raise too_many("Too many requests: your bucket is empty.", wait)
    place = await look_up(pin)
    if place is None:
        raise HTTPException(status_code=404, detail=f"No PIN code {pin} in Pinpoint")
    return place


class Bulk(BaseModel):
    pins: list[str] = Field(min_length=1, max_length=10)


@app.post("/pin/bulk")
async def bulk_lookup(body: Bulk, x_api_key: str = Header()):
    """Up to 10 PIN codes in one request: {"pins": ["411001", "560001"]}"""
    wait = limiter.take(x_api_key, cost=len(body.pins))
    if wait:
        raise too_many(f"Too many requests: {len(body.pins)} lookups need {len(body.pins)} tokens.", wait)
    places = await asyncio.gather(*(look_up(p) for p in body.pins))
    return {"results": [p for p in places if p], "missing": [pin for pin, p in zip(body.pins, places) if p is None]}


@app.get("/search")
async def search(q: str, x_api_key: str = Header()):
    """Cities whose name starts with q: /search?q=pu"""
    if not limiter.allow_search(x_api_key):
        raise too_many("Too many searches.", limiter.search_retry_after())
    async with DATABASE:
        await asyncio.sleep(0.02)
        found = [p for p in PINCODES.values() if p["city"].lower().startswith(q.lower())]
    return {"query": q, "results": found}
