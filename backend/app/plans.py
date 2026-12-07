"""The plan a new account starts on (owner, 7 December: "make everyone pro, whoever makes an account for now; will revert
once internally tested"). The site setting `new_accounts_pro` = "1" makes every new account Pro; anything else, free.
Set it with `scripts/labbox plans new-pro on|off` (and existing accounts with `scripts/labbox plans all pro|free`)."""
from sqlmodel import Session

from .models import SiteSetting, utcnow

KEY = "new_accounts_pro"


def new_account_plan(session: Session) -> str:
    row = session.get(SiteSetting, KEY)
    return "pro" if row is not None and row.value == "1" else "free"


def set_new_accounts_pro(session: Session, on: bool) -> None:
    row = session.get(SiteSetting, KEY) or SiteSetting(key=KEY)
    row.value = "1" if on else "0"
    row.updated_at = utcnow()
    session.add(row)
    session.commit()
