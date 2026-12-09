"""Custom labs (owner, 9 December; app/custom_labs.py): the interview, the build and its state. Pro only."""
import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from .. import billing, custom_labs
from ..auth import get_current_user
from ..config import get_settings
from ..db import get_session
from ..models import CustomLab, User

router = APIRouter(prefix="/api/custom-labs", tags=["custom-labs"])


class CustomLabOut(BaseModel):
    id: int
    lab_id: str
    status: str
    progress: str
    title: str
    topic: str
    language: str
    error: str | None
    created_at: str
    followups: list[str] = []


class MineOut(BaseModel):
    pro: bool
    monthly: int
    used: int
    labs: list[CustomLabOut]
    languages: dict[str, str]
    levels: dict[str, str]
    goals: dict[str, str]


def _out(row: CustomLab) -> CustomLabOut:
    a = json.loads(row.answers_json or "{}")
    fu = json.loads(row.followups_json or "[]")
    return CustomLabOut(id=row.id, lab_id=row.lab_id, status=row.status, progress=row.progress, title=row.title,
                        topic=a.get("topic", ""), language=a.get("language", ""), error=row.error,
                        created_at=row.created_at.isoformat(), followups=[f["question"] for f in fu])


def _mine(session: Session, user: User, cid: int) -> CustomLab:
    row = session.get(CustomLab, cid)
    if row is None or (row.user_id != user.id and not user.is_admin):
        raise HTTPException(404, "No such custom lab")
    return row


@router.get("", response_model=MineOut)
def mine(user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> MineOut:
    rows = session.exec(select(CustomLab).where(CustomLab.user_id == user.id).order_by(CustomLab.created_at.desc())).all()
    return MineOut(pro=billing.is_pro(user), monthly=get_settings().CUSTOM_LAB_MONTHLY,
                   used=custom_labs.used_this_month(session, user.id), labs=[_out(r) for r in rows],
                   languages={k: v["label"] for k, v in custom_labs.LANGS.items()}, levels=custom_labs.LEVELS, goals=custom_labs.GOALS)


@router.post("", response_model=CustomLabOut)
def begin(body: custom_labs.Answers, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> CustomLabOut:
    """Step 1: the learner's answers. The model asks three follow-up questions (a small call, about a cent)."""
    assert user.id is not None
    custom_labs.require_allowed(session, user)
    a = custom_labs.validate_answers(body)
    custom_labs.moderate(" ".join([a.topic, a.goal_detail, a.project, a.known, a.avoid]))
    n = 1 + len(session.exec(select(CustomLab.id).where(CustomLab.user_id == user.id)).all())
    row = CustomLab(user_id=user.id, lab_id=custom_labs.lab_id_for(user.id, n), answers_json=a.model_dump_json(), status="interview")
    session.add(row)
    session.commit()
    session.refresh(row)
    try:
        got = custom_labs.call_model(user.id, row.lab_id, custom_labs.FOLLOWUP_SYSTEM, custom_labs._brief(a, []), max_tokens=400)
        questions = [str(q)[:300] for q in got.get("questions", [])][:3]
    except Exception:  # noqa: BLE001 follow-ups are a nicety: without them the build still works
        questions = []
    row.followups_json = json.dumps([{"question": q, "answer": ""} for q in questions])
    session.add(row)
    session.commit()
    return _out(row)


class StartIn(BaseModel):
    answers: list[str] = []


@router.post("/{cid}/build", response_model=CustomLabOut)
def build(cid: int, body: StartIn, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> CustomLabOut:
    """Step 2: the follow-up answers; the build starts (a few minutes)."""
    row = _mine(session, user, cid)
    if row.status != "interview":
        raise HTTPException(409, "This lab is already being built.")
    custom_labs.require_allowed(session, user)
    fu = json.loads(row.followups_json or "[]")
    for f, ans in zip(fu, body.answers):
        f["answer"] = str(ans)[:600]
    custom_labs.moderate(" ".join(f["answer"] for f in fu))
    row.followups_json, row.status, row.progress = json.dumps(fu), "queued", "Queued"
    session.add(row)
    session.commit()
    custom_labs.start(row.id)
    session.refresh(row)
    return _out(row)


@router.get("/{cid}", response_model=CustomLabOut)
def one(cid: int, user: User = Depends(get_current_user), session: Session = Depends(get_session)) -> CustomLabOut:
    return _out(_mine(session, user, cid))
