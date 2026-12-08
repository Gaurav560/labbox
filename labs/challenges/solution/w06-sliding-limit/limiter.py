from collections import defaultdict, deque


class SlidingLimiter:
    """At most limit requests per key in any window seconds."""

    def __init__(self, limit: int, window: float) -> None:
        if limit < 1 or window < 1:
            raise ValueError("limit and window must be at least 1")
        self.limit = limit
        self.window = window
        self.log: defaultdict = defaultdict(deque)

    def allow(self, key: str, now: float) -> bool:
        times = self.log[key]
        while times and times[0] <= now - self.window:
            times.popleft()
        if len(times) >= self.limit:
            return False
        times.append(now)
        return True
