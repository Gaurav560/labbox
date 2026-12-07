def runner_up(scores: list[int]) -> int | None:
    distinct = sorted(set(scores))
    return distinct[-2] if len(distinct) >= 2 else None
