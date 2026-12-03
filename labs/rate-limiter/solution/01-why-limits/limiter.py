"""Pinpoint's rate limiter: decides whether a request may go through."""
import time

LIMIT = 5  # requests per second, for each API key

# How many requests each key made in each second: {("alice", 1796279452): 3, ...}
_counts: dict[tuple[str, int], int] = {}


def allow(key: str) -> bool:
    """True if this request may go through, False if the key is over its limit."""
    window = (key, int(time.time()))
    _counts[window] = _counts.get(window, 0) + 1
    return _counts[window] <= LIMIT
