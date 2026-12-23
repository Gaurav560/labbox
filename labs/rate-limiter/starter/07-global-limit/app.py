"""Pinpoint: a PIN code lookup API for partners (delivery apps, banks, shops).
Two copies run behind the load balancer: start them with bash run.sh, then call
http://lb:8080/pin/411001 with an X-API-Key header."""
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
SERVER = os.environ.get("PORT")  # which copy answered: 8001 or 8002

# Pinpoint's database answers 5 lookups at a time per server, in about 20 ms each.
DATABASE = asyncio.Semaphore(5)


async def look_up(pin: str) -> dict | None:
    async with DATABASE:
        await asyncio.sleep(0.02)
        return PINCODES.get(pin)


@app.get("/health")
async def health():
    """Is this copy running, on which port, from which folder, and since when? run.sh and Check ask this."""
    return {"ok": True, "port": SERVER, "folder": HERE.name, "started": STARTED}


def too_many(detail: str, wait: float, headers: dict | None = None) -> HTTPException:
    """A 429 answer that says how long to wait, in whole seconds."""
    headers = {**(headers or {}), "Retry-After": str(max(1, math.ceil(wait)))}
    return HTTPException(status_code=429, detail=detail, headers=headers)


class Bulk(BaseModel):
    pins: list[str] = Field(min_length=1, max_length=10)


@app.get("/pin/{pin}")
async def pin_lookup(pin: str, x_api_key: str = Header()):
    wait = await limiter.take(x_api_key)
    if wait:
        raise too_many("Too many requests: your bucket is empty.", wait)
    place = await look_up(pin)
    if place is None:
        raise HTTPException(status_code=404, detail=f"No PIN code {pin} in Pinpoint")
    return {**place, "served_by": SERVER}


@app.post("/pin/bulk")
async def bulk_lookup(body: Bulk, x_api_key: str = Header()):
    """Up to 10 PIN codes in one request: {"pins": ["411001", "560001"]}"""
    wait = await limiter.take(x_api_key, cost=len(body.pins))
    if wait:
        raise too_many(f"Too many requests: {len(body.pins)} lookups need {len(body.pins)} tokens.", wait)
    places = await asyncio.gather(*(look_up(p) for p in body.pins))
    return {"results": [p for p in places if p], "served_by": SERVER}
