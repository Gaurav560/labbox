class RecentCache:
    """The answers that were used most recently, at most capacity of them."""

    def __init__(self, capacity: int) -> None:
        if capacity < 1:
            raise ValueError("a cache needs room for 1 entry or more")
        self.capacity = capacity
        self.items: dict = {}  # oldest use first

    def get(self, key):
        if key not in self.items:
            return None
        self.items[key] = self.items.pop(key)  # out and in again: now it stands at the end
        return self.items[key]

    def put(self, key, value) -> None:
        self.items.pop(key, None)
        self.items[key] = value
        if len(self.items) > self.capacity:
            oldest = next(iter(self.items))
            del self.items[oldest]

    def __len__(self) -> int:
        """What len(cache) gives."""
        return len(self.items)
