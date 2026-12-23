"""The day-five demo: Claimdesk as a small web service. POST a claim email to /triage and get a draft for the adjuster.
Run it with: uvicorn app:app --port 8000   then: curl -s localhost:8000/triage -H 'content-type: application/json' -d @data/sample.json"""
import sqlite3

from fastapi import FastAPI
from pydantic import BaseModel, Field

from extract import safe_extract

app = FastAPI(title="Claimdesk")
PILOT_LIMIT_RS = 50000


def get_policy(policy_no, path="data/claimdesk.db"):
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM policies WHERE policy_no = ?", (policy_no,)).fetchone()
    con.close()
    return dict(row) if row else None


@app.get("/health")
def health():
    return {"ok": True}


class TriageIn(BaseModel):
    # TODO (task input_guard): an empty or one-word email, or a 50-page paste, must never reach the model. Allow only
    # emails of 20 to 8000 characters. FastAPI then refuses the others by itself, with status 422.
    email: str


@app.post("/triage")
def triage(body: TriageIn):
    """Reads the email, looks up the policy, and drafts "pay" or "refer to adjuster" with the reasons."""
    # TODO (task triage_endpoint): read the email, find its policy, collect every reason why a person must look, and
    # return the draft, the reasons and the fields. The reasons, in this order, word for word:
    #   "no policy number"                          "unknown policy"
    #   "registration does not match the policy"    "incident outside the policy period"
    #   "no amount"                                 "above the pilot limit"
    # A registration or a date that the email does not give is not compared. An email that cannot be read has one reason:
    #   "could not read the email: " and the problem
    return {"draft": "refer", "reasons": ["not written yet"]}
