from collections import defaultdict, deque


class SlidingLimiter:
    """At most limit requests for each key in any window of so many seconds."""

    def __init__(self, limit: int, window: float) -> None:
        if limit < 1 or window < 1:
            raise ValueError("limit and window must be 1 or more")
        self.limit = limit
        self.window = window
        self.allowed: defaultdict[str, deque] = defaultdict(deque)  # key -> the times that still count, oldest first

    def allow(self, key: str, now: float) -> bool:
        times = self.allowed[key]
        while times and now - times[0] >= self.window:
            times.popleft()
        if len(times) >= self.limit:
            return False
        times.append(now)
        return True
