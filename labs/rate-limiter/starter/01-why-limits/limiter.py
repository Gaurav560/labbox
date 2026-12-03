"""Pinpoint's rate limiter: decides whether a request may go through."""
import time

LIMIT = 5  # requests per second, for each API key

# How many requests each key made in each second: {("alice", 1796279452): 3, ...}
_counts: dict[tuple[str, int], int] = {}


def allow(key: str) -> bool:
    """True if this request may go through, False if the key is over its limit."""
    # TODO (task count_per_key): count this key's requests in the current second
    # (int(time.time()) names the second) and allow at most LIMIT of them.
    return True
