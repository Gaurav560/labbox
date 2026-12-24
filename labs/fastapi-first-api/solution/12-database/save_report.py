"""The four steps of saving a row, on another table, with the SQL printed. Run it: python3 save_report.py"""
import logging
import sys

from sqlmodel import Field, Session, SQLModel, create_engine


class ReportCreate(SQLModel):
    """What a passenger sends."""

    title: str = Field(min_length=3)
    contact: str


class Report(SQLModel, table=True):
    """A row in the report table."""

    id: int | None = Field(default=None, primary_key=True)
    title: str = Field(index=True)
    contact: str


# Print every statement the engine sends. In an app, create_engine(..., echo=True) does the same.
logging.basicConfig(stream=sys.stdout, format="   %(message)s")
logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO)

engine = create_engine("sqlite:///reports.db")
print("--- create_all")
SQLModel.metadata.create_all(engine)

report = ReportCreate(title="grey laptop bag", contact="98200 11111")
with Session(engine) as session:
    row = Report.model_validate(report)  # 1. from the input model to a table row
    session.add(row)                     # 2. put it into the session
    print("--- before the commit, the id is", row.id)
    session.commit()                     # 3. save it: INSERT, then COMMIT
    session.refresh(row)                 # 4. read it back, with the id the database chose
    print("--- after the refresh, the id is", row.id)
