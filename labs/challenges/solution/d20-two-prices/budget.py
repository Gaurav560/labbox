def two_items(prices: list[int], budget: int) -> tuple[int, int] | None:
    seen: dict[int, int] = {}
    for j, price in enumerate(prices):
        need = budget - price
        if need in seen:
            return (seen[need], j)
        seen.setdefault(price, j)
    return None
