def minutes(time: str) -> int:
    """Minutes after midnight: 405 for 06:45."""
    hours, mins = time.split(":")
    return int(hours) * 60 + int(mins)


def next_departure(timetable: list[str], now: str) -> str | None:
    """The first train that has not left yet. After the last one of today, that is the first one of tomorrow."""
    if not timetable:
        return None
    ordered = sorted(timetable, key=minutes)
    for time in ordered:
        if minutes(time) >= minutes(now):
            return time
    return ordered[0]
