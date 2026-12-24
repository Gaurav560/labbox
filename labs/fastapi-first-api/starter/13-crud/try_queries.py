"""How a query grows and how a row changes, on the passengers' reports. Run it: python3 try_queries.py"""
from sqlmodel import Field, Session, SQLModel, col, create_engine, select


class Report(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    title: str
    line: str


engine = create_engine("sqlite://")  # no file name: a database in memory, gone when the script ends
SQLModel.metadata.create_all(engine)


def show(session, query):
    """Prints the SQL of a query, and the titles that it finds."""
    print(query)
    print("  finds:", [report.title for report in session.exec(query).all()], "\n")


with Session(engine) as session:
    session.add(Report(title="grey laptop bag", line="red"))
    session.add(Report(title="child's water bottle", line="green"))
    session.add(Report(title="red scarf", line="red"))
    session.add(Report(title="blue school bag", line="blue"))
    session.commit()

    query = select(Report)
    show(session, query)

    query = query.where(Report.line == "red")
    show(session, query)

    query = query.where(col(Report.title).contains("bag"))
    show(session, query)

    query = select(Report).order_by(Report.title).offset(1).limit(2)
    show(session, query)

    report = session.get(Report, 3)
    report.sqlmodel_update({"title": "red woollen scarf"})  # like dict.update: only the keys that are there
    session.add(report)
    session.commit()
    session.refresh(report)
    print("after the update:", report.id, report.title, report.line)
