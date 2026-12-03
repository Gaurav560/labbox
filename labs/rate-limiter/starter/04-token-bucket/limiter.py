"""Pinpoint's rate limiters: decide whether a request may go through."""
import math
import time
from collections import deque

# ---------- /pin and /pin/bulk: a token bucket per API key ----------
CAPACITY = 10  # the most tokens a bucket holds: the biggest burst
RATE = 2       # tokens added each second: the average allowed

# {key: (tokens, the time they were counted)}
_buckets: dict[str, tuple[float, float]] = {}


def take(key: str, cost: int = 1) -> float:
    """Takes `cost` tokens from the key's bucket. Returns 0.0 if the request may go
    through, otherwise the seconds to wait until the bucket holds enough."""
    # TODO (task token_bucket): replace chapter 3's sliding log with a token bucket: add the
    # tokens earned since the bucket was last counted (RATE a second, never above CAPACITY),
    # then take a token if there is one; if not, say how long until there will be.
    # TODO (task request_cost): a bulk lookup of 8 PIN codes costs 8 tokens, not 1: use cost.
    if allow(key):
        return 0.0
    return float(retry_after_log(key))


# ---------- chapter 3's sliding log ----------
LIMIT = 6   # requests per WINDOW seconds
WINDOW = 4  # seconds
_logs: dict[str, deque[float]] = {}


def allow(key: str) -> bool:
    now = time.time()
    log = _logs.setdefault(key, deque())
    while log and log[0] <= now - WINDOW:
        log.popleft()
    if len(log) >= LIMIT:
        return False
    log.append(now)
    return True


def retry_after_log(key: str) -> int:
    log = _logs.get(key)
    if not log:
        return 1
    return max(1, math.ceil(log[0] + WINDOW - time.time()))


# ---------- /search: chapter 3's sliding window counter ----------
_search: dict[tuple[str, int], int] = {}


def allow_search(key: str) -> bool:
    now = time.time()
    current = int(now // WINDOW)
    for k in [k for k in _search if k[1] < current - 1]:
        del _search[k]
    previous = _search.get((key, current - 1), 0)
    this = _search.get((key, current), 0)
    estimate = previous * (WINDOW - (now - current * WINDOW)) / WINDOW + this
    if estimate >= LIMIT:
        return False
    _search[(key, current)] = this + 1
    return True


def search_retry_after() -> int:
    now = time.time()
    return math.ceil((int(now // WINDOW) + 1) * WINDOW - now)
