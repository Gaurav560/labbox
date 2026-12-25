def rotate(items: list, k: int) -> list:
    if not items:
        return []
    start = len(items) - k % len(items)  # here begins what comes to the front
    return items[start:] + items[:start]
