"""An estimate: what will the limiter ask of Redis? Change a number on lines 10 to 14 and run it again.
Run it with: python3 estimate.py"""
import asyncio
import os
import statistics
import time

import redis.asyncio as redis

LOOKUPS_A_DAY = 10_000_000  # what all partners together may send
BUSIEST = 5                 # the busiest second of a day has this many times the lookups of an average one
LIFETIME = 2                # seconds a counter stays in Redis
COUNTER_BYTES = 100         # memory for one counter with its name, measured in this lab
ONE_REDIS = 100_000         # simple commands that one Redis server handles in a second

HOST = os.environ.get("REDIS_HOST", "redis")


async def count_once(r: redis.Redis) -> None:
    await r.increx("rl:estimate:1796279876", byint=1, ex=LIFETIME, enx=True)


async def count_with_a_new_connection() -> None:
    async with redis.Redis(host=HOST) as r:
        await count_once(r)


async def milliseconds(call) -> float:
    """The middle one of 300 calls."""
    took = []
    for _ in range(300):
        start = time.perf_counter()
        await call()
        took.append((time.perf_counter() - start) * 1000)
    return statistics.median(took)


async def main() -> None:
    average = LOOKUPS_A_DAY / 86_400  # seconds in a day
    busiest = average * BUSIEST
    counters = busiest * LIFETIME  # at most: every lookup came from another key
    async with redis.Redis(host=HOST) as r:
        kept_open = await milliseconds(lambda: count_once(r))
    print(f"{LOOKUPS_A_DAY:,} lookups a day")
    print(f"an average second:   {average:,.0f} lookups")
    print(f"the busiest second:  {busiest:,.0f} lookups, and each one asks Redis once")
    print(f"one Redis server:    {busiest / ONE_REDIS:.1%} busy in that second")
    print(f"counters in Redis:   at most {counters:,.0f}, together {counters * COUNTER_BYTES / 1e6:,.1f} MB")
    print(f"asking Redis once:   {kept_open:.2f} ms, and {await milliseconds(count_with_a_new_connection):.2f} ms "
          "with a new connection every time")


asyncio.run(main())
