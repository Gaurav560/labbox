class SlidingLimiter:
    """At most limit requests for each key in any window of so many seconds."""

    def __init__(self, limit: int, window: float) -> None:
        # TODO (task sliding_limit): ValueError when limit or window is below 1
        self.limit = limit
        self.window = window

    def allow(self, key: str, now: float) -> bool:
        # TODO (task sliding_limit): False when limit others are still in the window; else remember this one, and True
        return True
