"""Pinpoint's rate limiter: token buckets per second and a quota per day, in Redis."""
import os
from datetime import datetime, timedelta, timezone

import redis.asyncio as redis
from redis.asyncio.retry import Retry
from redis.backoff import NoBackoff

# A Redis that stops answering must not stop Pinpoint: one try, given up after 0.2 seconds.
r = redis.Redis(
    host=os.environ.get("REDIS_HOST", "redis"),
    decode_responses=True,
    socket_timeout=0.2,
    socket_connect_timeout=0.2,
    retry=Retry(NoBackoff(), 0),
)

# What each plan allows one API key: a burst, an average a second, and lookups a day.
PLANS = {
    "free": {"capacity": 10, "rate": 10, "daily": 1000},
    "pro": {"capacity": 30, "rate": 30, "daily": 50000},
    "trial": {"capacity": 10, "rate": 10, "daily": 20},
}
EVERYONE = {"capacity": 50, "rate": 50}  # all keys together: what the database can take
INDIA = timezone(timedelta(hours=5, minutes=30))  # Pinpoint's days start at midnight in India

# KEYS[1]: this API key's bucket, KEYS[2]: everyone's bucket.
# ARGV: key capacity, key rate, everyone's capacity, everyone's rate, cost.
# A request goes through only if BOTH buckets hold enough; then both pay.
BUCKETS_LUA = """
local t = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000
local cost = tonumber(ARGV[5])

local function refill(name, capacity, rate)
  local saved = redis.call('HMGET', name, 'tokens', 'ts')
  local tokens = tonumber(saved[1]) or capacity
  local last = tonumber(saved[2]) or now
  return math.min(capacity, tokens + math.max(0, now - last) * rate)
end

local mine = refill(KEYS[1], tonumber(ARGV[1]), tonumber(ARGV[2]))
local all = refill(KEYS[2], tonumber(ARGV[3]), tonumber(ARGV[4]))
local wait = 0
if mine < cost then wait = (cost - mine) / tonumber(ARGV[2]) end
if all < cost then wait = math.max(wait, (cost - all) / tonumber(ARGV[4])) end
if wait == 0 then
  mine = mine - cost
  all = all - cost
end
redis.call('HSET', KEYS[1], 'tokens', mine, 'ts', now)
redis.call('HSET', KEYS[2], 'tokens', all, 'ts', now)
redis.call('EXPIRE', KEYS[1], 60)
redis.call('EXPIRE', KEYS[2], 60)
return tostring(wait)
"""
buckets = r.register_script(BUCKETS_LUA)


async def plan_of(key: str) -> str:
    """The key's plan, from Redis (plan:<api key> holds "pro" or "free"); "free" when not set."""
    return await r.get(f"plan:{key}") or "free"


async def take(key: str, plan: str, cost: int = 1) -> float:
    """Takes `cost` tokens. Returns 0.0 if the request may go through, otherwise the seconds to wait."""
    p = PLANS[plan]
    wait = await buckets(
        keys=[f"bucket:{key}", "bucket:all"],
        args=[p["capacity"], p["rate"], EVERYONE["capacity"], EVERYONE["rate"], cost],
    )
    return float(wait)


def next_midnight() -> int:
    """When today ends in India, as a Unix time (seconds since 1970, the same everywhere)."""
    now = datetime.now(INDIA)
    tomorrow = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return int(tomorrow.timestamp())


def quota_key(key: str) -> str:
    return f"quota:{key}:{datetime.now(INDIA):%Y-%m-%d}"


async def quota_left(key: str, plan: str) -> int:
    """Lookups left today, without using any."""
    used = int(await r.get(quota_key(key)) or 0)
    return max(0, PLANS[plan]["daily"] - used)


async def use_quota(key: str, plan: str, cost: int = 1) -> int:
    """Counts `cost` lookups against today's quota. Returns the lookups left, or -1 if this
    request goes over the quota (then it must be refused)."""
    name = quota_key(key)
    async with r.pipeline(transaction=True) as pipe:
        used, _ = await pipe.incrby(name, cost).expireat(name, next_midnight() + 60).execute()
    left = PLANS[plan]["daily"] - used
    return left if left >= 0 else -1


async def allow_in_window(name: str, limit: int, window: int) -> bool:
    """True if fewer than `limit` requests were counted under `name` in the last `window`
    seconds (and then counts this one); False otherwise. Shared by every server."""
    return float(await sliding_log(keys=[name], args=[limit, window])) == 0


# A sliding log in a sorted set: one member per request, scored by its time.
SLIDING_LOG_LUA = """
local t = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000
local limit = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', now - window)
if redis.call('ZCARD', KEYS[1]) >= limit then
  return '1'
end
redis.call('ZADD', KEYS[1], now, string.format('%s.%06d', t[1], tonumber(t[2])))
redis.call('EXPIRE', KEYS[1], window)
return '0'
"""
sliding_log = r.register_script(SLIDING_LOG_LUA)
