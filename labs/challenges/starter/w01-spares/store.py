class Store:
    """Spare parts on the depot's shelves."""

    def __init__(self) -> None:
        self.parts: dict[str, int] = {}

    def add(self, part: str, qty: int) -> None:
        # TODO (task spare_parts): qty more of this part; ValueError when qty is not above 0
        pass

    def take(self, part: str, qty: int) -> None:
        # TODO (task spare_parts): qty of them out; ValueError, and no change, when that is not possible
        pass

    def count(self, part: str) -> int:
        # TODO (task spare_parts): how many there are, 0 for an unknown part
        return 0

    def reorder(self, minimum: int) -> list[str]:
        # TODO (task spare_parts): names of the parts with fewer than minimum left, from A to Z
        return []
