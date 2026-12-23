"""Pinpoint: a PIN code lookup API for partners (delivery apps, banks, shops).
Every request carries the partner's API key in the X-API-Key header.
Start it with: bash run.sh"""
import asyncio
import json
import os
import time
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException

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


def too_many(detail: str, wait: int) -> HTTPException:
    """A 429 answer that says how many seconds to wait: exactly the number it is given."""
    return HTTPException(status_code=429, detail=detail, headers={"Retry-After": str(wait)})


@app.get("/pin/{pin}")
async def pin_lookup(pin: str, x_api_key: str = Header()):
    if not limiter.allow(x_api_key):
        raise too_many(f"Too many requests: at most {limiter.LIMIT} every {limiter.WINDOW} seconds.", limiter.retry_after())
    place = await look_up(pin)
    if place is None:
        raise HTTPException(status_code=404, detail=f"No PIN code {pin} in Pinpoint")
    return place
