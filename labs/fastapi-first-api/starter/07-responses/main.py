"""Lostdesk, chapter 7: response models. A report holds a phone number; the public must never see it."""
from enum import StrEnum

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()


class Line(StrEnum):
    red = "red"
    blue = "blue"
    green = "green"


class ReportIn(BaseModel):
    """What a passenger sends. The contact is for staff only."""

    title: str = Field(min_length=3, max_length=60)
    line: Line
    station: str
    contact: str = Field(min_length=6, max_length=40)
    details: str | None = None


class ReportReceipt(BaseModel):
    """What the passenger gets back after sending a report: the number to ask for, and nothing private."""

    id: int
    title: str
    status: str


# TODO (task public_report): write the model ReportPublic here: what anyone may see about a report.


REPORTS: dict[int, dict] = {
    1: {"id": 1, "title": "grey laptop bag", "line": "red", "station": "Tech Park", "contact": "98200 11111",
        "details": "a tiger sticker on the front", "status": "open"},
    2: {"id": 2, "title": "child's blue water bottle", "line": "green", "station": "Airport", "contact": "98200 22222",
        "details": None, "status": "open"},
}


@app.post("/reports")
def report_lost(report: ReportIn) -> ReportReceipt:
    new_id = max(REPORTS, default=0) + 1
    REPORTS[new_id] = {"id": new_id, **report.model_dump(mode="json"), "status": "open"}
    return REPORTS[new_id]


# TODO (task report_list_public): GET /reports gives back every report without its contact, with the same model.
@app.get("/reports")
def list_reports():
    return list(REPORTS.values())


# TODO (task public_report): GET /reports/{report_id} gives back one report as a ReportPublic (no contact).
@app.get("/reports/{report_id}")
def get_report(report_id: int):
    if report_id not in REPORTS:
        raise HTTPException(status_code=404, detail="No report with that id")
    return REPORTS[report_id]
