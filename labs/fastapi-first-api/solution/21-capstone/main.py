"""Lostdesk, chapter 21: the capstone. A found item meets its owner's report, and goes home."""
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from sqlalchemy import event
from sqlmodel import Field, Session, SQLModel, col, create_engine, select, update

import signin
from settings import settings
from signin import CurrentUser, get_current_user


class ItemCreate(SQLModel):
    title: str = Field(min_length=3, max_length=60)
    station: str = Field(min_length=2, max_length=40)


class Item(ItemCreate, table=True):
    id: int | None = Field(default=None, primary_key=True)
    status: str = "held"  # held, claimed, returned


class ReportCreate(SQLModel):
    title: str = Field(min_length=3, max_length=60)
    contact: str = Field(min_length=6, max_length=40)


class Report(ReportCreate, table=True):
    id: int | None = Field(default=None, primary_key=True)
    status: str = "open"  # open, matched


class ReportPublic(SQLModel):
    """What the passenger gets back: no contact."""

    id: int
    title: str
    status: str


class ClaimIn(SQLModel):
    item_id: int
    report_id: int


class Claim(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    item_id: int = Field(foreign_key="item.id")
    report_id: int = Field(foreign_key="report.id")
    made_by: str  # the username of the clerk
    collected_on: date | None = None  # empty until the owner comes


IS_SQLITE = settings.database_url.startswith("sqlite")
engine = create_engine(settings.database_url, connect_args={"check_same_thread": False} if IS_SQLITE else {})


@event.listens_for(engine, "connect")
def guard_foreign_keys(connection, _):
    """Runs for every new connection to the database. SQLite checks foreign keys only when it is asked to."""
    if IS_SQLITE:
        connection.execute("PRAGMA foreign_keys = ON")


def get_session():
    with Session(engine) as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    SQLModel.metadata.create_all(engine)
    yield


app = FastAPI(title="Lostdesk", version="1.0.0", lifespan=lifespan)
app.include_router(signin.router)  # POST /token
desk = APIRouter(dependencies=[Depends(get_current_user)])  # every route of this router needs a token


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/reports", status_code=status.HTTP_201_CREATED)
def file_report(report: ReportCreate, session: SessionDep) -> ReportPublic:
    db_report = Report.model_validate(report)
    session.add(db_report)
    session.commit()
    session.refresh(db_report)
    return db_report


@desk.get("/reports")
def list_reports(session: SessionDep) -> list[Report]:
    return session.exec(select(Report).order_by(Report.id)).all()


@desk.post("/items", status_code=status.HTTP_201_CREATED)
def log_item(item: ItemCreate, session: SessionDep) -> Item:
    db_item = Item.model_validate(item)
    session.add(db_item)
    session.commit()
    session.refresh(db_item)
    return db_item


@desk.get("/items")
def list_items(session: SessionDep) -> list[Item]:
    return session.exec(select(Item).order_by(Item.id)).all()


@desk.get("/claims")
def list_claims(session: SessionDep) -> list[Claim]:
    return session.exec(select(Claim).order_by(Claim.id)).all()


@desk.post("/claims", status_code=status.HTTP_201_CREATED)
def create_claim(claim: ClaimIn, session: SessionDep, user: CurrentUser) -> Claim:
    if session.get(Item, claim.item_id) is None or session.get(Report, claim.report_id) is None:
        raise HTTPException(status_code=404, detail="No such item or report")
    taken = session.exec(
        update(Item).where(Item.id == claim.item_id, Item.status == "held").values(status="claimed")
    )
    if taken.rowcount == 0:
        raise HTTPException(status_code=409, detail=f"Item {claim.item_id} is not held any more")
    matched = session.exec(
        update(Report).where(Report.id == claim.report_id, Report.status == "open").values(status="matched")
    )
    if matched.rowcount == 0:
        raise HTTPException(status_code=409, detail=f"Report {claim.report_id} is not open any more")
    db_claim = Claim(item_id=claim.item_id, report_id=claim.report_id, made_by=user["username"])
    session.add(db_claim)
    session.commit()  # the only commit: an error before it leaves every row as it was
    session.refresh(db_claim)
    return db_claim


@desk.post("/claims/{claim_id}/collect")
def collect(claim_id: int, session: SessionDep) -> Claim:
    claim = session.get(Claim, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="No claim with that id")
    closed = session.exec(
        update(Claim).where(Claim.id == claim_id, col(Claim.collected_on).is_(None)).values(collected_on=date.today())
    )
    if closed.rowcount == 0:
        raise HTTPException(status_code=409, detail=f"Claim {claim_id} was collected before")
    item = session.get(Item, claim.item_id)
    item.status = "returned"
    session.add(item)
    session.commit()
    session.refresh(claim)
    return claim


app.include_router(desk)
