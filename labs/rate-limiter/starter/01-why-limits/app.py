"""Pinpoint: a PIN code lookup API for partners (delivery apps, banks, shops).
Every request carries the partner's API key in the X-API-Key header.
Start it with: bash run.sh"""
import asyncio
import json
import os
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException

import limiter

app = FastAPI(title="Pinpoint")
HERE = Path(__file__).parent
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
    return {"ok": True, "port": os.environ.get("PORT")}


@app.get("/pin/{pin}")
async def pin_lookup(pin: str, x_api_key: str = Header()):
    if not limiter.allow(x_api_key):
        # TODO (task answer_429): 403 Forbidden means "you may never do this". Answer the way
        # HTTP says "slow down": 429 Too Many Requests, with a Retry-After header that tells
        # the partner how many seconds to wait (the limit is per second, so 1).
        raise HTTPException(status_code=403, detail="Forbidden")
    place = await look_up(pin)
    if place is None:
        raise HTTPException(status_code=404, detail=f"No PIN code {pin} in Pinpoint")
    return place
