"""Pinpoint's rate limiter, shared by every server through Redis."""
import os
import time

import redis.asyncio as redis

r = redis.Redis(host=os.environ.get("REDIS_HOST", "redis"), decode_responses=True)

LIMIT = 10  # requests per second, for each API key, across all servers


async def allow(key: str) -> bool:
    """True if this request may go through."""
    name = f"rl:{key}:{int(time.time())}"
    async with r.pipeline(transaction=True) as pipe:
        count, _ = await pipe.incr(name).expire(name, 2).execute()
    return count <= LIMIT
