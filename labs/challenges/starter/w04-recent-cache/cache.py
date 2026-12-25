class RecentCache:
    """The answers that were used most recently, at most capacity of them."""

    def __init__(self, capacity: int) -> None:
        # TODO (task recent_cache): ValueError when capacity is below 1
        self.capacity = capacity
        self.items: dict = {}

    def get(self, key):
        # TODO (task recent_cache): the value, or None; a key that is found is used
        return None

    def put(self, key, value) -> None:
        # TODO (task recent_cache): store it; when there are too many, the one used longest ago goes
        pass

    def __len__(self) -> int:
        """What len(cache) gives."""
        return len(self.items)
