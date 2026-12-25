def balances(lines: list[str]) -> tuple[dict[str, int], list[int]]:
    """The sum of the amounts under each name, and the numbers of the bad lines."""
    totals: dict[str, int] = {}
    bad: list[int] = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        parts = line.split(",")
        if len(parts) != 3 or not parts[1]:
            bad.append(number)
            continue
        date, name, amount = parts
        try:
            value = int(amount)
        except ValueError:
            bad.append(number)
            continue
        totals[name] = totals.get(name, 0) + value
    return totals, bad
