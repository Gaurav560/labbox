"""Pinpoint: a PIN code lookup API for partners (delivery apps, banks, shops).
Two copies run behind the load balancer: start them with bash run.sh, then call
http://lb:8080/pin/411001 with an X-API-Key header."""
import asyncio
import json
import math
import os
import time
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Response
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


def over_quota(plan: str, left: int, cost: int) -> HTTPException:
    """The 429 for a request that does not fit into what is left of today: come back when a new day begins."""
    daily = limiter.PLANS[plan]["daily"]
    detail = f"Daily quota: {left} of {daily} lookups left on the {plan} plan, and this request needs {cost}."
    return too_many(detail, limiter.next_midnight() - time.time(), rate_headers(plan, left))


def rate_headers(plan: str, left: int) -> dict:
    """Where a partner stands today: the plan's daily number, what is left of it, and when it renews."""
    return {
        "X-RateLimit-Limit": str(limiter.PLANS[plan]["daily"]),
        "X-RateLimit-Remaining": str(left),
        "X-RateLimit-Reset": str(limiter.next_midnight()),
    }


class Bulk(BaseModel):
    pins: list[str] = Field(min_length=1, max_length=10)


async def guard(key: str, cost: int, response: Response) -> None:
    """The limits for one request: a look at today's quota, then tokens this second, then the quota is counted."""
    plan = await limiter.plan_of(key)
    left = await limiter.quota_left(key, plan)  # only a look: nothing is used up yet
    if left < cost:
        raise over_quota(plan, left, cost)
    wait = await limiter.take(key, plan, cost)
    if wait:
        raise too_many("Too many requests a second.", wait, rate_headers(plan, left))
    left = await limiter.use_quota(key, plan, cost)
    if left < 0:  # since the look, other requests of this key have used up the day
        raise over_quota(plan, await limiter.quota_left(key, plan), cost)
    response.headers.update(rate_headers(plan, left))


@app.get("/pin/{pin}")
async def pin_lookup(pin: str, response: Response, x_api_key: str = Header()):
    await guard(x_api_key, 1, response)
    place = await look_up(pin)
    if place is None:
        raise HTTPException(status_code=404, detail=f"No PIN code {pin} in Pinpoint")
    return {**place, "served_by": SERVER}


@app.post("/pin/bulk")
async def bulk_lookup(body: Bulk, response: Response, x_api_key: str = Header()):
    """Up to 10 PIN codes in one request: {"pins": ["411001", "560001"]}"""
    await guard(x_api_key, len(body.pins), response)
    places = await asyncio.gather(*(look_up(p) for p in body.pins))
    return {"results": [p for p in places if p], "served_by": SERVER}
