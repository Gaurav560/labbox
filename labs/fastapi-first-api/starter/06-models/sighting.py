"""A model to play with, without a server: a passenger saw something on a train. Run it: python3 sighting.py"""
from datetime import date

from pydantic import BaseModel, Field, ValidationError


class Contact(BaseModel):
    name: str = Field(min_length=2)
    phone: str = Field(pattern=r"^[0-9 ]{8,15}$")


class Sighting(BaseModel):
    note: str = Field(min_length=10, max_length=200)
    seen_on: date
    contact: Contact
    photos: list[str] = Field(default=[], max_length=3)


def check(data):
    """Checks a dictionary against the model, the way FastAPI checks a request body."""
    try:
        print("  accepted:", Sighting.model_validate(data).model_dump(mode="json"))
    except ValidationError as e:
        for problem in e.errors():
            print("  refused: ", problem["loc"], problem["msg"])


good = {
    "note": "A grey bag under the last seat",
    "seen_on": "2026-11-27",
    "contact": {"name": "Divya", "phone": "98200 11111"},
}

print("A good sighting")
check(good)
print("A note of three letters, and a phone number with letters in it")
check({**good, "note": "bag", "contact": {"name": "Divya", "phone": "call me"}})
print("Four photos")
check({**good, "photos": ["1.jpg", "2.jpg", "3.jpg", "4.jpg"]})
print("Three ways to write a date")
for text in ("27/11/2026", "2026-11-27T10:30:00", "yesterday"):
    check({**good, "seen_on": text})
