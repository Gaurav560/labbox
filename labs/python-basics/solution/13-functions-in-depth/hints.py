# Chapter 13: type hints say what goes in and what comes out. Does Python check them? Run it and see.
def double(amount: int) -> int:
    """Give back twice the amount."""
    return amount * 2


def cheapest(prices: dict[str, float]) -> str | None:
    """Give back the name with the lowest price, or None when there are no prices."""
    if not prices:
        return None
    return min(prices, key=lambda name: prices[name])


print(double(45))
print(double("45"))
print(cheapest({"pen": 15.0, "cake": 40.0}))
help(cheapest)
