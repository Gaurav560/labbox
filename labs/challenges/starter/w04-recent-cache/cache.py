class RecentCache:
    """The most recently used answers, at most capacity of them."""

    def __init__(self, capacity: int) -> None:
        # TODO (task recent_cache): ValueError when capacity < 1
        self.capacity = capacity
        self.items: dict = {}

    def get(self, key):
        # TODO (task recent_cache): the value or None; mark the key as just used
        return None

    def put(self, key, value) -> None:
        # TODO (task recent_cache): store as just used; drop the least recently used when over capacity
        pass

    def __len__(self) -> int:
        return len(self.items)
