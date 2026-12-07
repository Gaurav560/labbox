class Store:
    """Spare parts on the depot's shelves."""

    def __init__(self) -> None:
        self.parts: dict[str, int] = {}

    def add(self, part: str, qty: int) -> None:
        # TODO (task spare_parts): add qty (above 0, else ValueError)
        pass

    def take(self, part: str, qty: int) -> None:
        # TODO (task spare_parts): remove qty; ValueError and no change when there is not enough
        pass

    def count(self, part: str) -> int:
        # TODO (task spare_parts): the quantity, 0 for an unknown part
        return 0

    def reorder(self, minimum: int) -> list[str]:
        # TODO (task spare_parts): sorted names of parts below minimum
        return []
