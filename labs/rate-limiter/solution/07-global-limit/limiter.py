"""Pinpoint's rate limiter: a token bucket per API key and one for everyone, in Redis."""
import os

import redis.asyncio as redis

r = redis.Redis(host=os.environ.get("REDIS_HOST", "redis"), decode_responses=True)

# What each plan allows one API key: the biggest burst (tokens) and the average (tokens a second).
PLANS = {
    "free": {"capacity": 10, "rate": 10},
    "pro": {"capacity": 30, "rate": 30},
}
EVERYONE = {"capacity": 50, "rate": 50}  # all keys together: what the database can take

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


async def take(key: str, cost: int = 1) -> float:
    """Takes `cost` tokens. Returns 0.0 if the request may go through, otherwise the seconds to wait."""
    plan = PLANS[await plan_of(key)]
    wait = await buckets(
        keys=[f"bucket:{key}", "bucket:all"],
        args=[plan["capacity"], plan["rate"], EVERYONE["capacity"], EVERYONE["rate"], cost],
    )
    return float(wait)
