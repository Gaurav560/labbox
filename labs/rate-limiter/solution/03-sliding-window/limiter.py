"""Pinpoint's rate limiters: decide whether a request may go through."""
import math
import time
from collections import deque

LIMIT = 6   # requests per WINDOW seconds, for each API key
WINDOW = 4  # seconds

# ---------- /pin: a sliding log, one timestamp per request ----------
# {key: times of its recent requests, oldest first}
_logs: dict[str, deque[float]] = {}


def allow(key: str) -> bool:
    """/pin: at most LIMIT requests in ANY WINDOW seconds, not only inside fixed windows."""
    now = time.time()
    log = _logs.setdefault(key, deque())
    while log and log[0] <= now - WINDOW:
        log.popleft()
    if len(log) >= LIMIT:
        return False
    log.append(now)
    return True


def retry_after_log(key: str) -> int:
    """Seconds until the oldest request in the key's log is WINDOW seconds old."""
    log = _logs.get(key)
    if not log:
        return 1
    return max(1, math.ceil(log[0] + WINDOW - time.time()))


# ---------- /search: a sliding window counter, two counts per key ----------
# {(key, window number): requests let through in that window}
_search: dict[tuple[str, int], int] = {}


def allow_search(key: str) -> bool:
    """/search: the last WINDOW seconds, estimated from two fixed-window counts."""
    now = time.time()
    current = window_number(now)
    forget_old_search(current)
    previous = _search.get((key, current - 1), 0)
    this = _search.get((key, current), 0)
    elapsed = now - current * WINDOW  # seconds since this window started
    estimate = previous * (WINDOW - elapsed) / WINDOW + this
    if estimate >= LIMIT:
        return False
    _search[(key, current)] = this + 1
    return True


def forget_old_search(current: int) -> None:
    """Keep this window and the previous one; the estimate never needs older counts."""
    for k in [k for k in _search if k[1] < current - 1]:
        del _search[k]


# ---------- chapter 2's fixed window ----------
_counts: dict[tuple[str, int], int] = {}


def window_number(now: float) -> int:
    return int(now // WINDOW)


def allow_fixed(key: str) -> bool:
    current = window_number(time.time())
    for k in [k for k in _counts if k[1] < current]:
        del _counts[k]
    _counts[(key, current)] = _counts.get((key, current), 0) + 1
    return _counts[(key, current)] <= LIMIT


def retry_after() -> int:
    """Whole seconds until the current fixed window ends."""
    now = time.time()
    return math.ceil((window_number(now) + 1) * WINDOW - now)
