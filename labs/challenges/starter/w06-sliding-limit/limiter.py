class SlidingLimiter:
    """At most limit requests per key in any window seconds."""

    def __init__(self, limit: int, window: float) -> None:
        # TODO (task sliding_limit): ValueError when limit < 1 or window < 1
        self.limit = limit
        self.window = window

    def allow(self, key: str, now: float) -> bool:
        # TODO (task sliding_limit): drop old requests, then allow only under the limit
        return True
