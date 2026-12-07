def balances(lines: list[str]) -> tuple[dict[str, int], list[int]]:
    totals: dict[str, int] = {}
    bad: list[int] = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split(",")]
        try:
            if len(parts) != 3 or not parts[1]:
                raise ValueError(line)
            amount = int(parts[2])
        except ValueError:
            bad.append(number)
            continue
        totals[parts[1]] = totals.get(parts[1], 0) + amount
    return totals, bad
