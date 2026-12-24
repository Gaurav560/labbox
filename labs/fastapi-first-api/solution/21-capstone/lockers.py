"""Two people want the same station locker at the same moment. Which way of writing "take it" lets only one of them have it?

Run it with: python lockers.py. It uses its own small database in a temporary folder.
"""
import tempfile
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlmodel import Field, Session, SQLModel, create_engine, update


class Locker(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    state: str = "free"


engine = create_engine(f"sqlite:///{tempfile.mkdtemp()}/lockers.db", connect_args={"check_same_thread": False})
SQLModel.metadata.create_all(engine)


def check_then_change(locker_id: int) -> bool:
    """Read the locker, look at it in Python, then write. True means: "it is yours"."""
    with Session(engine) as session:
        locker = session.get(Locker, locker_id)
        if locker.state != "free":
            return False
        locker.state = "taken"
        session.add(locker)
        session.commit()
        return True


def change_if_still_free(locker_id: int) -> bool:
    """One UPDATE that looks and writes at once. rowcount says how many rows it changed: 1, or 0 if it was too late."""
    with Session(engine) as session:
        result = session.exec(
            update(Locker).where(Locker.id == locker_id, Locker.state == "free").values(state="taken")
        )
        session.commit()
        return result.rowcount == 1


def race(take) -> int:
    """Two people press the button for one free locker at the same moment. How many of them hear "it is yours"?"""
    with Session(engine) as session:
        locker = Locker()
        session.add(locker)
        session.commit()
        locker_id = locker.id
    together = Barrier(2)

    def press_the_button(_):
        together.wait()
        return take(locker_id)

    with ThreadPoolExecutor(2) as people:
        return sum(people.map(press_the_button, range(2)))


for take in (check_then_change, change_if_still_free):
    twice = sum(race(take) == 2 for _ in range(40))
    print(f"{take.__name__}: {twice} of 40 lockers were given to two people")
