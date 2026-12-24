"""A new limit on trial: it decides about every request, its decisions are counted, and nobody is refused yet.
Run it with: python3 watch_only.py   (it takes ten seconds)"""
import asyncio
import time

import limiter

CAPACITY, RATE = 4, 4  # the new limit for each partner that Pinpoint is thinking about
MODE = "watch"         # "off": nobody asks the limit. "watch": it is asked, and nobody obeys. "on": its no is a refusal
ALERT_AT = 5           # percent of one partner's lookups

# Ten seconds of traffic: how many lookups each partner sent in each second.
TRAFFIC = {
    "bank": [3, 3, 3, 3, 3, 3, 3, 3, 3, 3],
    "shop": [8, 0, 0, 0, 7, 0, 0, 0, 8, 0],  # 8 at once when a customer opens a page with 8 saved addresses
    "script": [40, 40, 40, 40, 40, 40, 40, 40, 40, 40],  # a loop that somebody forgot to stop
}


async def says_no(partner: str) -> bool:
    """The new limit's decision about one lookup. Only the partner's own bucket is on trial, so the second one is huge."""
    wait = await limiter.buckets(keys=[f"trial:{partner}", "trial:all"], args=[CAPACITY, RATE, 10**6, 10**6, 1])
    return float(wait) > 0


async def one_second(partner: str, lookups: int) -> None:
    noes = 0
    for _ in range(lookups):
        if MODE != "off" and await says_no(partner):
            noes += 1
    through = lookups - noes if MODE == "on" else lookups
    async with limiter.r.pipeline(transaction=True) as pipe:  # every server adds to the same counts
        for name, n in (("sent", lookups), ("through", through), ("noes", noes)):
            pipe.hincrby(f"count:{partner}", name, n)
        await pipe.expire(f"count:{partner}", 3600).execute()


async def main() -> None:
    await limiter.r.delete(*[f"{kind}:{partner}" for partner in TRAFFIC for kind in ("trial", "count")])
    start = time.time()
    for second in range(10):
        await asyncio.sleep(max(0, start + second - time.time()))
        for partner, lookups in TRAFFIC.items():
            await one_second(partner, lookups[second])
    print("partner   sent   got through   the limit says no")
    for partner in TRAFFIC:
        count = {name: int(n) for name, n in (await limiter.r.hgetall(f"count:{partner}")).items()}
        percent = 100 * count["noes"] / count["sent"]
        print(f"{partner:8} {count['sent']:5} {count['through']:13} {count['noes']:13} ({percent:.0f}%)"
              + (f"  ALERT: more than {ALERT_AT}%" if percent > ALERT_AT else ""))


asyncio.run(main())
