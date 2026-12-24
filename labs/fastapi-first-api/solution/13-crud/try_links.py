"""Items that belong to a station: two tables, the link between them, and one answer with both.
Run it: python3 try_links.py"""
from sqlmodel import Field, Relationship, Session, SQLModel, create_engine, select


class Station(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str
    closes: str
    items: list["Item"] = Relationship(back_populates="station")


class Item(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    station_id: int = Field(foreign_key="station.id")
    station: Station = Relationship(back_populates="items")


class StationPublic(SQLModel):
    name: str
    closes: str


class ItemPublic(SQLModel):
    id: int
    title: str
    station: StationPublic


engine = create_engine("sqlite://")  # in memory, as in try_queries.py
SQLModel.metadata.create_all(engine)

with Session(engine) as session:
    riverside = Station(name="Riverside", closes="18:00")
    airport = Station(name="Airport", closes="23:00")
    session.add(Item(title="black umbrella", station=riverside))
    session.add(Item(title="green umbrella", station=airport))
    session.add(Item(title="bunch of keys", station=riverside))
    session.commit()

    item = session.get(Item, 1)
    print("from the item to its station:", item.station_id, item.station.name, item.station.closes)

    station = session.get(Station, 1)
    print("from the station to its items:", [item.title for item in station.items])

    query = select(Item).join(Station).where(Station.closes > "20:00")
    print(query)
    print("  finds:", [item.title for item in session.exec(query).all()])

    print("the answer:", ItemPublic.model_validate(item).model_dump_json())
