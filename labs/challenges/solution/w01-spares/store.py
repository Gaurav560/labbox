class Store:
    """Spare parts on the depot's shelves."""

    def __init__(self) -> None:
        self.parts: dict[str, int] = {}

    def add(self, part: str, qty: int) -> None:
        if qty <= 0:
            raise ValueError("add a quantity above 0")
        self.parts[part] = self.parts.get(part, 0) + qty

    def take(self, part: str, qty: int) -> None:
        if qty <= 0 or self.parts.get(part, 0) < qty:
            raise ValueError(f"not enough {part}")
        self.parts[part] -= qty

    def count(self, part: str) -> int:
        return self.parts.get(part, 0)

    def reorder(self, minimum: int) -> list[str]:
        return sorted(p for p, q in self.parts.items() if q < minimum)
