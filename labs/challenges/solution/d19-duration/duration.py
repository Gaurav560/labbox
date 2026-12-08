def human_time(seconds: int) -> str:
    if seconds < 0:
        raise ValueError("a duration cannot be negative")
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    parts = [f"{v}{u}" for v, u in ((h, "h"), (m, "m"), (s, "s")) if v]
    return " ".join(parts) or "0s"
