def missing_token(seen: list[int]) -> int:
    n = len(seen) + 1
    return n * (n + 1) // 2 - sum(seen)
