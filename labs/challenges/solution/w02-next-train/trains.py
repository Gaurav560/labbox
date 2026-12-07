def minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def next_departure(timetable: list[str], now: str) -> str | None:
    if not timetable:
        return None
    times = sorted(timetable, key=minutes)
    t = minutes(now)
    for dep in times:
        if minutes(dep) >= t:
            return dep
    return times[0]
