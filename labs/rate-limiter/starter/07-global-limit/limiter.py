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
-- TODO (task global_limit): so far only the key's bucket decides and pays. Everyone's bucket has to
-- hold enough too, and to pay too: both or neither. When both are short, the longer wait counts.
if wait == 0 then
  mine = mine - cost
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
    # TODO (task global_limit): every key stays under its own limit, but together they can
    # still flood the database. Use the two-bucket script instead: this key's bucket and
    # bucket:all, everyone's, with EVERYONE's capacity and rate.
    # TODO (task plan_limits): a pro key gets the pro plan's numbers, not the free plan's.
    free = PLANS["free"]
    wait = await bucket(keys=[f"bucket:{key}"], args=[free["capacity"], free["rate"], cost])
    return float(wait)
