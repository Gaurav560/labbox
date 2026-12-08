"""When OpenAI itself says no (owner, 9 December: "what will happen if open ai credits fail?"): learners get one calm
message instead of the provider's error, everything else in the lab keeps working, and the admin page shows when it
happened so the owner can top up.

OpenAI answers 429 with the code "insufficient_quota" when the account's credit is used up, and 401 when the key is
wrong or revoked. Both mean "no AI for anyone until the owner acts", unlike a learner's own daily budget (the gateway's
budget_exceeded, whose wording lessons quote and which stays as it is)."""
from datetime import datetime

from sqlmodel import Session

from .db import engine
from .models import SiteSetting, utcnow

KEY = "openai_out_of_credit_at"
MESSAGE = ("The AI is resting for a while: LabBox's AI credit has run out, and the team has been told. "
           "Everything else in the lab still works, and so do the checks. Try the AI step again later.")
BUSY = "The AI is busy right now (too many requests at the provider). Wait a minute and try again."


def kind_of(status: int, text: str) -> str | None:
    """'resting' (credit or key gone), 'busy' (the provider's own rate limit), or None for any other error."""
    low = text.lower()
    if status == 401 or "insufficient_quota" in low or "invalid_api_key" in low or ("billing" in low and "limit" in low):
        return "resting"
    if status == 429:
        return "busy"
    return None


def mark() -> None:
    """Remember when OpenAI last refused for want of credit (or a key)."""
    with Session(engine) as session:
        row = session.get(SiteSetting, KEY) or SiteSetting(key=KEY)
        row.value = utcnow().isoformat()
        row.updated_at = utcnow()
        session.add(row)
        session.commit()


def last(session: Session) -> datetime | None:
    row = session.get(SiteSetting, KEY)
    try:
        return datetime.fromisoformat(row.value) if row and row.value else None
    except ValueError:
        return None
