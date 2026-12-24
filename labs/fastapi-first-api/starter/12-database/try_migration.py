"""A table that is already in use gets one more column. Run it: python3 try_migration.py"""
from pathlib import Path

from sqlalchemy.exc import OperationalError
from sqlmodel import Field, Session, SQLModel, create_engine, select, text

Path("shelves.db").unlink(missing_ok=True)  # so that every run begins with last month's table
engine = create_engine("sqlite:///shelves.db")

# Last month: a table without shelves, and one item in it. (text() is SQL that you write yourself.)
with engine.begin() as connection:
    connection.execute(text("CREATE TABLE item (id INTEGER PRIMARY KEY, title VARCHAR NOT NULL)"))
    connection.execute(text("INSERT INTO item (title) VALUES ('red scarf')"))


class Item(SQLModel, table=True):
    """Today's class: the shelf is new."""

    id: int | None = Field(default=None, primary_key=True)
    title: str
    shelf: str | None = None


def show_items() -> None:
    with Session(engine) as session:
        try:
            print("  ", session.exec(select(Item)).all())
        except OperationalError as error:
            print("   OperationalError:", error.orig)


print("after create_all:")
SQLModel.metadata.create_all(engine)
show_items()

print("after ALTER TABLE:")
with engine.begin() as connection:
    connection.execute(text("ALTER TABLE item ADD COLUMN shelf VARCHAR"))
show_items()
