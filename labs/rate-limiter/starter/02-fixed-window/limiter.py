"""Pinpoint's rate limiter: decides whether a request may go through."""
import math
import time

LIMIT = 6   # requests per window, for each API key
WINDOW = 4  # seconds. Short, so you can watch windows change; real APIs often use 60.

# {(key, window number): requests so far}
_counts: dict[tuple[str, int], int] = {}


def window_number(now: float) -> int:
    """Which window `now` falls in: 0 for the first WINDOW seconds of 1970, 1 for the next..."""
    # TODO (task window_any_size): this numbers 1-second windows, whatever WINDOW says.
    # Number WINDOW-second windows instead, so all requests in the same WINDOW seconds
    # share one count.
    return int(now)


def allow(key: str) -> bool:
    """True if this request may go through."""
    current = window_number(time.time())
    forget_old_windows(current)
    _counts[(key, current)] = _counts.get((key, current), 0) + 1
    return _counts[(key, current)] <= LIMIT


def retry_after() -> int:
    """Whole seconds until the current window ends: what the Retry-After header should say."""
    # TODO (task retry_after_exact): a client that waits 1 second is refused again for as
    # long as the window lasts. Work out the seconds left in the current window, rounded up.
    return 1


def forget_old_windows(current: int) -> None:
    """Counts of finished windows are never needed again: drop them, or memory grows for ever."""
    for k in [k for k in _counts if k[1] < current]:
        del _counts[k]
