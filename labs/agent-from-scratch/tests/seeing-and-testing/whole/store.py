"""The Beas Valley Rescue Team's gear store: what Gearlog's tools read and change. You do not need to change this file.

The gear list and the weather bulletins are in data/. Reservations start from data/reservations.json; every change is
written to state/reservations.json, so delete the state/ folder to start again. Problems raise ValueError with a
message a person (or a model) can act on.
"""
import json
import os

DATA, STATE = "data", "state"
KINDS = ["stretcher", "rope", "transceiver", "oxygen", "satphone"]


def _load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def reservations() -> list[dict]:
    path = os.path.join(STATE, "reservations.json")
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else _load("reservations.json")


def _save(rows: list[dict]) -> None:
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "reservations.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1)


def check_stock(kind: str, date: str) -> dict:
    """How many of one kind of gear are free on a date (YYYY-MM-DD), and which ones."""
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}: the kinds are {', '.join(KINDS)}")
    taken = {r["gear_id"] for r in reservations() if r["date"] == date}
    free = [g["id"] for g in _load("gear.json") if g["kind"] == kind and g["id"] not in taken]
    return {"kind": kind, "date": date, "free": len(free), "ids": free}


def reserve_gear(kind: str, count: int, date: str, mission: str) -> dict:
    """Reserve count pieces of one kind of gear for a date and a mission."""
    stock = check_stock(kind, date)
    if count < 1:
        raise ValueError("count must be at least 1")
    if count > stock["free"]:
        raise ValueError(f"only {stock['free']} {kind} free on {date}, not {count}")
    ids = stock["ids"][:count]
    _save(reservations() + [{"gear_id": i, "date": date, "mission": mission} for i in ids])
    return {"reserved": ids, "date": date, "mission": mission}


def weather(area: str, date: str) -> dict:
    """The mountain weather bulletin for an area and a date. A day without a bulletin is an answer, not an error."""
    bulletins = _load("weather.json")
    if area not in bulletins:
        raise ValueError(f"no bulletin for {area!r}: the areas are {', '.join(bulletins)}")
    bulletin = bulletins[area].get(date, f"none for this date: bulletins cover {', '.join(bulletins[area])}")
    return {"area": area, "date": date, "bulletin": bulletin}


def log_callout(area: str, summary: str) -> dict:
    """Write a callout (a rescue call) to the team's log."""
    os.makedirs(STATE, exist_ok=True)
    with open(os.path.join(STATE, "callouts.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"area": area, "summary": summary}) + "\n")
    return {"logged": True, "area": area}
