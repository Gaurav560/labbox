from fastapi import APIRouter, Depends, Query, WebSocket
from pydantic import BaseModel

from ..auth import get_current_user
from ..labs import get_lab
from ..models import User
from ..slots import lab_open
from ..terminal import TICKET_SECONDS, make_ticket, run_terminal

router = APIRouter(tags=["terminal"])


class TerminalTicket(BaseModel):
    ticket: str
    expires_in: int


@router.post("/api/labs/{lab_id}/terminal/ticket", response_model=TerminalTicket, dependencies=[Depends(lab_open)])
def terminal_ticket(lab_id: str, user: User = Depends(get_current_user)) -> TerminalTicket:
    """A pass for one terminal connection: it works once, for this lab only, within a minute. The page asks for a new
    one before every connect, so the login itself never sits in a WebSocket address (where logs keep addresses)."""
    return TerminalTicket(ticket=make_ticket(user, get_lab(lab_id).id), expires_in=TICKET_SECONDS)


@router.websocket("/ws/terminal/{lab_id}")
async def terminal(ws: WebSocket, lab_id: str, ticket: str | None = Query(None), token: str | None = Query(None)) -> None:
    # token=: the old way (pages from before 5 December, tests and scripts); the page now sends ticket=.
    await run_terminal(ws, lab_id, token, ticket)
