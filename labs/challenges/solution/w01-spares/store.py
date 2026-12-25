class Store:
    """Spare parts on the depot's shelves."""

    def __init__(self) -> None:
        self.parts: dict[str, int] = {}

    def add(self, part: str, qty: int) -> None:
        if qty <= 0:
            raise ValueError("add a quantity above 0")
        self.parts[part] = self.count(part) + qty

    def take(self, part: str, qty: int) -> None:
        if qty <= 0:
            raise ValueError("take a quantity above 0")
        if qty > self.count(part):
            raise ValueError(f"only {self.count(part)} of {part} left")
        self.parts[part] -= qty

    def count(self, part: str) -> int:
        return self.parts.get(part, 0)

    def reorder(self, minimum: int) -> list[str]:
        return sorted(part for part, qty in self.parts.items() if qty < minimum)
