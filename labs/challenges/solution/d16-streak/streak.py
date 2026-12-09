def longest_streak(days: list[int]) -> int:
    have = set(days)
    best = 0
    for d in have:
        if d - 1 in have:
            continue
        length = 1
        while d + length in have:
            length += 1
        best = max(best, length)
    return best
