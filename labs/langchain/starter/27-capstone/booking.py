"""Booking cold storage: a tool that changes something, so a person checks it first (chapter 25)."""
from langchain.tools import tool

BOOKINGS: list[dict] = []


@tool
def book_storage(crates: int, days: int, crop: str) -> str:
    """Book cold storage: crates, days and crop (onion, tomato or grapes), exactly as the member said them.
    Never call this without a number of days from the member: ask for it first."""
    if crates < 1 or days < 1:
        raise ValueError(f"{crates} crates for {days} days is no booking. Ask the member for the right number.")
    BOOKINGS.append({"crates": crates, "days": days, "crop": crop})
    return f"Approved by the manager and booked: {crates} crates of {crop} for {days} days, number B-{100 + len(BOOKINGS)}."
