"""Pinpoint's rate limiter, shared by every server through Redis."""
import os
import time

import redis.asyncio as redis

r = redis.Redis(host=os.environ.get("REDIS_HOST", "redis"), decode_responses=True)

LIMIT = 10  # requests per second, for each API key, across all servers

# Chapter 1's counts, in this process's memory. Each copy of the app has its own.
_counts: dict[tuple[str, int], int] = {}


async def allow(key: str) -> bool:
    """True if this request may go through."""
    # TODO (task per_key_limit): each copy of the app counts on its own, so a key gets LIMIT
    # on every server. Count in Redis instead: one counter per API key and second, named
    # rl:<api key>:<second>, increased with INCR on every request.
    # TODO (task keys_expire): a counter for a second that is over is never needed again.
    # Make every rl: key disappear by itself a moment after its second ends.
    window = (key, int(time.time()))
    _counts[window] = _counts.get(window, 0) + 1
    return _counts[window] <= LIMIT
