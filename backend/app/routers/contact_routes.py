"""Feedback and support (owner, 1 December): anyone sends a message; admins read and close them in Admin, Messages.

There is no email sending on this server, so messages are stored and shown to admins; the page also offers the contact
address for anything urgent. A signed-in learner's account is attached; a visitor gives an email address to reply to.
"""
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlmodel import Session, col, select

from .. import shared
from ..auth import _bearer, user_from_token
from ..db import get_session
from ..limits import client_ip, too_many
from ..models import ContactMessage, User
from .admin_routes import require_admin

router = APIRouter(prefix="/api/contact", tags=["contact"])
admin_router = APIRouter(prefix="/api/admin/messages", tags=["admin"])

PER_HOUR = 10  # messages a sender may send an hour (per address)
EMAIL = r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$"


class MessageIn(BaseModel):
    kind: Literal["feedback", "support"]
    message: str = Field(min_length=3, max_length=4000)
    email: str = Field(default="", max_length=254)
    topic: str = Field(default="", max_length=40)
    page: str = Field(default="", max_length=300)


class MessageOut(BaseModel):
    id: int
    kind: str
    email: str
    topic: str
    message: str
    page: str
    status: str
    username: str | None
    created_at: str


@router.post("", response_model=dict)
def send(body: MessageIn, request: Request, creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
         session: Session = Depends(get_session)) -> dict:
    key = f"contact:{client_ip(request)}"
    too_many(key, PER_HOUR, 3600, "Too many messages; please try again in an hour.")
    user = user_from_token(creds.credentials, session) if creds else None
    email = body.email.strip() or (user.email if user and user.email else "")
    if not user and not re.match(EMAIL, email):
        raise HTTPException(422, "Add an email address so we can reply.")
    m = ContactMessage(kind=body.kind, user_id=user.id if user else None, email=email, topic=body.topic.strip(),
                       message=body.message.strip(), page=body.page.strip())
    session.add(m)
    session.commit()
    shared.hit(key, 3600)  # only messages really saved count
    return {"ok": True, "id": m.id}


def _out(m: ContactMessage, users: dict[int, str]) -> MessageOut:
    return MessageOut(id=m.id, kind=m.kind, email=m.email, topic=m.topic, message=m.message, page=m.page, status=m.status,
                      username=users.get(m.user_id) if m.user_id else None, created_at=m.created_at.isoformat())


@admin_router.get("", response_model=list[MessageOut])
def list_messages(status: Literal["open", "closed", "all"] = "open", _: User = Depends(require_admin),
                  session: Session = Depends(get_session)) -> list[MessageOut]:
    q = select(ContactMessage).order_by(col(ContactMessage.created_at).desc()).limit(500)
    if status != "all":
        q = q.where(ContactMessage.status == status)
    rows = session.exec(q).all()
    ids = {m.user_id for m in rows if m.user_id}
    users = {u.id: u.username for u in session.exec(select(User).where(col(User.id).in_(ids))).all()} if ids else {}
    return [_out(m, users) for m in rows]


class StatusIn(BaseModel):
    status: Literal["open", "closed"]


@admin_router.put("/{message_id}", response_model=dict)
def set_status(message_id: int, body: StatusIn, _: User = Depends(require_admin), session: Session = Depends(get_session)) -> dict:
    m = session.get(ContactMessage, message_id)
    if m is None:
        raise HTTPException(404, "No such message")
    m.status = body.status
    session.add(m)
    session.commit()
    return {"ok": True}
