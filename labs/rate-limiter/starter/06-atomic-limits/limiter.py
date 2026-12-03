"""Pinpoint's rate limiter: a token bucket per API key, in Redis, shared by every server."""
import os
import time

import redis.asyncio as redis

r = redis.Redis(host=os.environ.get("REDIS_HOST", "redis"), decode_responses=True)

CAPACITY = 10  # tokens: the biggest burst for one API key
RATE = 10      # tokens a second: the average for one API key

# A token bucket as one Lua script: Redis runs a script from start to end with nothing
# else in between, on Redis's own clock.
BUCKET_LUA = """
local t = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000
local capacity = tonumber(ARGV[1])
local rate = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local saved = redis.call('HMGET', KEYS[1], 'tokens', 'ts')
local tokens = tonumber(saved[1]) or capacity
local last = tonumber(saved[2]) or now
tokens = math.min(capacity, tokens + math.max(0, now - last) * rate)
local wait = 0
if tokens >= cost then
  tokens = tokens - cost
else
  wait = (cost - tokens) / rate
end
redis.call('HSET', KEYS[1], 'tokens', tokens, 'ts', now)
redis.call('EXPIRE', KEYS[1], 60)
return tostring(wait)
"""
bucket = r.register_script(BUCKET_LUA)


async def take(key: str, cost: int = 1) -> float:
    """Takes `cost` tokens from the key's bucket. Returns 0.0 if the request may go through,
    otherwise the seconds to wait."""
    # TODO (task atomic_bucket): this reads the bucket, works out the tokens, then writes them
    # back: two requests at the same moment both read the same tokens and both go through.
    # Do it in one atomic step instead: call the bucket script above for bucket:<api key>.
    # TODO (task atomic_cost): a bulk lookup must take all its tokens in that same step.
    name = f"bucket:{key}"
    now = time.time()
    saved = await r.hgetall(name)
    tokens = float(saved.get("tokens", CAPACITY))
    last = float(saved.get("ts", now))
    tokens = min(CAPACITY, tokens + max(0.0, now - last) * RATE)
    if tokens < 1:
        return (1 - tokens) / RATE
    await r.hset(name, mapping={"tokens": tokens - 1, "ts": now})
    await r.expire(name, 60)
    return 0.0
