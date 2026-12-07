"""Live quiz battles (owner, 6 December; app/quiz.py)."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlmodel import Session

from .. import quiz
from ..auth import get_current_user, optional_user
from ..db import get_session
from ..models import User

router = APIRouter(prefix="/api/quiz", tags=["quiz"])


class NewRoom(BaseModel):
    topic: str = Field(min_length=1, max_length=64)
    nickname: str | None = Field(default=None, max_length=40)


class Join(BaseModel):
    nickname: str | None = Field(default=None, max_length=40)


class Answer(BaseModel):
    index: int = Field(ge=0, le=50)
    choice: int = Field(ge=0, le=10)


class RoomRef(BaseModel):
    code: str


@router.get("/topics", response_model=list[quiz.Topic])
def topics(viewer: User | None = Depends(optional_user)) -> list[quiz.Topic]:
    """Public: visitors see the lobby and its topics; playing needs a login (owner, 8 December)."""
    return quiz.topics()


@router.post("/rooms", response_model=RoomRef)
def create(body: NewRoom, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> RoomRef:
    return RoomRef(code=quiz.create(session, user, body.topic, body.nickname).code)


@router.post("/quick", response_model=RoomRef)
def quick(body: NewRoom, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> RoomRef:
    return RoomRef(code=quiz.quick(session, user, body.topic, body.nickname).code)


@router.post("/rooms/{code}/join", response_model=RoomRef)
def join(code: str, body: Join, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> RoomRef:
    return RoomRef(code=quiz.join(session, user, code, body.nickname).code)


@router.post("/rooms/{code}/start", response_model=RoomRef)
def start(code: str, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> RoomRef:
    return RoomRef(code=quiz.start(session, user, code).code)


@router.get("/rooms/{code}", response_model=quiz.State)
def state(code: str, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> quiz.State:
    return quiz.state(session, user, code)


@router.post("/rooms/{code}/answer", response_model=dict)
def answer(code: str, body: Answer, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> dict:
    quiz.answer(session, user, code, body.index, body.choice)
    return {"ok": True}
