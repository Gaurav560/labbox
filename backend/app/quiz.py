"""Live quiz battles (owner, 6 December). Questions are the "Quick check" and self-contained "Guess first" questions of
the labs, by course, by track or mixed. Somebody who had not read the lessons judged each one (25 December): those that
only make sense inside their lesson stand in labs/.quiz-not-alone.json and are left out (tools/authoring/quiz_alone.py
prints the ones that nobody has judged yet), and so are those too long to read in the time.

A room has ROUNDS questions. Every question's window follows from the room's start time (QUESTION_SECONDS to answer,
then REVEAL_SECONDS showing the right answer), so every player sees the same question at the same moment, whichever
backend process answers their browser (it asks every second). A right answer scores 500 to 1000 points, more the faster.
Private rooms start when the host says so; quick matches start by themselves START_DELAY seconds after a second player
joins. Playing a battle with others earns 10 XP once a day; winning one earns 10 more, once a day.
"""
import hashlib
import json
import random
import re
from datetime import datetime, timedelta
from pathlib import Path

from fastapi import HTTPException
from pydantic import BaseModel
from sqlmodel import Session, col, select

from . import engagement
from .config import get_settings
from .labs import LabConfig, all_labs, get_lab
from .lessons import Predict, Step
from .models import QuizAnswer, QuizPlayer, QuizRoom, User, UserProfile, utcnow

ROUNDS = 10
QUESTION_SECONDS = 20  # 15 and 5 until 25 December: a question with its options has 43 words, more than most people read in 15 seconds
REVEAL_SECONDS = 8  # the answer and its explanation (about 30 words)
MAX_WORDS = 60  # the question and its options together
SLOT = QUESTION_SECONDS + REVEAL_SECONDS
START_DELAY = 15
MAX_PLAYERS = 20
MIN_POOL = 10
CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
NICK = re.compile(r"^[\w .'-]{2,20}$", re.UNICODE)
# Questions that lean on the lesson around them are left out.
LEANS_ON_LESSON = re.compile(r"\b(above|below|this step|the code you|your code|this chapter|the last step)\b", re.I)
NOT_ALONE_FILE = ".quiz-not-alone.json"  # in LABS_DIR: {"not_alone": [question marks], "judged": [question marks]}
_pool: dict[str, list[tuple[str, Step]]] | None = None


def question_mark(p: Predict) -> str:
    """A question's own mark: its words and its options. A reworded question is a new one, and is judged again."""
    return hashlib.sha256(json.dumps([p.question, [o.text for o in p.options]], ensure_ascii=False).encode()).hexdigest()[:12]


def judged(labs_dir: Path | None = None) -> dict[str, set[str]]:
    """What the independent reader said: the questions that need their lesson, and all that were judged."""
    f = (labs_dir or get_settings().LABS_DIR) / NOT_ALONE_FILE
    d = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    return {"not_alone": set(d.get("not_alone", [])), "judged": set(d.get("judged", []))}


def usable(step: Step, not_alone: set[str]) -> bool:
    p = step.predict
    if p is None or not 2 <= len(p.options) <= 4 or len(p.question) > 400 or LEANS_ON_LESSON.search(p.question):
        return False
    if len(f"{p.question} {' '.join(o.text for o in p.options)}".split()) > MAX_WORDS or question_mark(p) in not_alone:
        return False
    title = (step.title or "").lower()
    return title.startswith("quick check") or not step.markdown.strip()


def pool() -> dict[str, list[tuple[str, Step]]]:
    """topic -> [(question id "lab:chapter:step", step)] for every lab, every track and "mixed"."""
    global _pool
    if _pool is None:
        out: dict[str, list[tuple[str, Step]]] = {"mixed": []}
        not_alone = judged()["not_alone"]
        for lab in all_labs():
            if not lab.listed:
                continue
            for ch in lab.chapters:
                for i, step in enumerate(lab.chapter_steps(ch.id)):
                    if step.type == "predict" and usable(step, not_alone):
                        item = (f"{lab.id}:{ch.id}:{i}", step)
                        for key in (lab.id, lab.track, "mixed"):
                            out.setdefault(key, []).append(item)
        _pool = out
    return _pool


def _step(qid: str) -> tuple[LabConfig, Step]:
    lab_id, chapter_id, index = qid.rsplit(":", 2)
    lab = get_lab(lab_id)
    return lab, lab.chapter_steps(chapter_id)[int(index)]


class Topic(BaseModel):
    id: str
    title: str
    kind: str  # mixed | track | lab
    questions: int


TRACK_TITLES = {"ai": "AI", "languages": "Programming languages", "frameworks": "Frameworks", "databases": "Databases",
                "devops": "DevOps", "system-design": "System design"}


def topics() -> list[Topic]:
    p = pool()
    out = [Topic(id="mixed", title="Mixed: every course", kind="mixed", questions=len(p["mixed"]))]
    out += [Topic(id=t, title=TRACK_TITLES.get(t, t), kind="track", questions=len(p[t])) for t in TRACK_TITLES if len(p.get(t, [])) >= MIN_POOL]
    out += [Topic(id=lab.id, title=lab.title, kind="lab", questions=len(p[lab.id]))
            for lab in sorted(all_labs(), key=lambda lab: lab.title) if lab.listed and len(p.get(lab.id, [])) >= MIN_POOL]
    return out


def _nickname(session: Session, user: User, wanted: str | None) -> str:
    name = " ".join((wanted or "").split())
    if not name:
        profile = session.get(UserProfile, user.id)
        name = (profile.display_name if profile and profile.display_name else user.username)[:20]
    if not NICK.match(name):
        raise HTTPException(422, "A quiz name has 2 to 20 letters, digits, spaces or . ' -")
    return name


def _new_room(session: Session, user: User, topic: str, public: bool, now: datetime) -> QuizRoom:
    items = pool().get(topic)
    if not items or len(items) < MIN_POOL:
        raise HTTPException(404, "No quiz for that topic")
    picked = random.SystemRandom().sample(items, min(ROUNDS, len(items)))
    while True:
        code = "".join(random.SystemRandom().choice(CODE_ALPHABET) for _ in range(6))
        if session.exec(select(QuizRoom.id).where(QuizRoom.code == code)).first() is None:
            break
    room = QuizRoom(code=code, topic=topic, public=public, host_id=user.id,
                    questions_json=json.dumps([qid for qid, _ in picked]), created_at=now)
    session.add(room)
    session.commit()
    session.refresh(room)
    return room


def _players(session: Session, room: QuizRoom) -> list[QuizPlayer]:
    return list(session.exec(select(QuizPlayer).where(QuizPlayer.room_id == room.id).order_by(col(QuizPlayer.joined_at))).all())


def _join(session: Session, room: QuizRoom, user: User, nickname: str | None, now: datetime) -> None:
    players = _players(session, room)
    if any(p.user_id == user.id for p in players):
        return
    if room.started_at is not None and room.started_at <= now:
        raise HTTPException(409, "That battle has started. Start a new one, or wait for the next.")
    if len(players) >= MAX_PLAYERS:
        raise HTTPException(409, "That room is full (20 players).")
    session.add(QuizPlayer(room_id=room.id, user_id=user.id, nickname=_nickname(session, user, nickname)))
    session.commit()
    if room.public and room.started_at is None and len(players) + 1 >= 2:
        room.started_at = now + timedelta(seconds=START_DELAY)  # a quick match starts by itself
        session.add(room)
        session.commit()


def create(session: Session, user: User, topic: str, nickname: str | None, now: datetime | None = None) -> QuizRoom:
    now = now or utcnow()
    room = _new_room(session, user, topic, public=False, now=now)
    _join(session, room, user, nickname, now)
    return room


def quick(session: Session, user: User, topic: str, nickname: str | None, now: datetime | None = None) -> QuizRoom:
    """Join a public room of this topic that is still filling up, or open one."""
    now = now or utcnow()
    q = (select(QuizRoom).where(QuizRoom.public, QuizRoom.topic == topic, QuizRoom.created_at >= now - timedelta(minutes=10))
         .order_by(col(QuizRoom.created_at)))
    for room in session.exec(q).all():
        if (room.started_at is None or room.started_at > now) and len(_players(session, room)) < MAX_PLAYERS:
            _join(session, room, user, nickname, now)
            return room
    room = _new_room(session, user, topic, public=True, now=now)
    _join(session, room, user, nickname, now)
    return room


def by_code(session: Session, code: str) -> QuizRoom:
    room = session.exec(select(QuizRoom).where(QuizRoom.code == code.strip().upper())).first()
    if room is None:
        raise HTTPException(404, "No battle has that code")
    return room


def join(session: Session, user: User, code: str, nickname: str | None, now: datetime | None = None) -> QuizRoom:
    room = by_code(session, code)
    _join(session, room, user, nickname, now or utcnow())
    return room


def start(session: Session, user: User, code: str, now: datetime | None = None) -> QuizRoom:
    room = by_code(session, code)
    if room.host_id != user.id:
        raise HTTPException(403, "Only the player who made the room can start it")
    if room.started_at is None:
        room.started_at = (now or utcnow()) + timedelta(seconds=3)  # "3, 2, 1"
        session.add(room)
        session.commit()
    return room


# ---------- the state every player's browser asks for each second ----------


class Player(BaseModel):
    nickname: str
    score: int
    me: bool
    right: int


class Question(BaseModel):
    text: str  # markdown
    options: list[str]
    course: str


class State(BaseModel):
    code: str
    topic: str
    public: bool
    host: bool  # the viewer made the room (private rooms: the Start button)
    phase: str  # waiting | question | reveal | done
    starts_in: float | None = None  # seconds until the first question (waiting, once a start is set)
    index: int = 0  # the current question, from 0
    total: int
    seconds_left: float = 0  # in the question or the reveal
    question_seconds: int = QUESTION_SECONDS  # how long a question stays open (the bar that runs down)
    question: Question | None = None
    my_choice: int | None = None
    answer: int | None = None  # in the reveal and after
    explain: str = ""
    right_now: int = 0  # how many answered this question right (reveal)
    players: list[Player]
    xp: int = 0  # XP the viewer earned from this battle (done)


def phase_at(room: QuizRoom, total: int, now: datetime) -> tuple[str, int, float]:
    """(phase, question index, seconds left) at this moment."""
    if room.started_at is None or now < room.started_at:
        return "waiting", 0, 0.0
    t = (now - room.started_at).total_seconds()
    i = int(t // SLOT)
    if i >= total:
        return "done", total - 1, 0.0
    into = t - i * SLOT
    if into < QUESTION_SECONDS:
        return "question", i, QUESTION_SECONDS - into
    return "reveal", i, SLOT - into


def answer(session: Session, user: User, code: str, index: int, choice: int, now: datetime | None = None) -> None:
    now = now or utcnow()
    room = by_code(session, code)
    if not any(p.user_id == user.id for p in _players(session, room)):
        raise HTTPException(403, "Join the battle first")
    qids = json.loads(room.questions_json)
    phase, i, left = phase_at(room, len(qids), now)
    if phase != "question" or i != index:
        raise HTTPException(409, "Time is up for that question")
    _, step = _step(qids[i])
    assert step.predict is not None
    if not 0 <= choice < len(step.predict.options):
        raise HTTPException(422, "No such option")
    correct = choice == step.predict.answer
    points = round(500 + 500 * left / QUESTION_SECONDS) if correct else 0
    if session.exec(select(QuizAnswer.id).where(QuizAnswer.room_id == room.id, QuizAnswer.user_id == user.id,
                                                QuizAnswer.q_index == i)).first() is not None:
        raise HTTPException(409, "You answered this one already")
    session.add(QuizAnswer(room_id=room.id, user_id=user.id, q_index=i, choice=choice, correct=correct, points=points, at=now))
    session.commit()


def _award(session: Session, room: QuizRoom, ranking: list[tuple[int, int]], viewer: int) -> int:
    """10 XP for playing with others, 10 more for winning, each once a day (so a battle cannot be farmed)."""
    if len(ranking) < 2:
        return 0
    got = 0
    winner = ranking[0][0] if ranking[0][1] > 0 and (len(ranking) < 2 or ranking[0][1] > ranking[1][1]) else None
    day = engagement.local_day(utcnow(), (session.get(UserProfile, viewer) or UserProfile(user_id=viewer)).timezone)
    if engagement.award(session, viewer, "quiz", 10, f"quiz:{day}", label="Quiz battle played"):
        got += 10
    if viewer == winner and engagement.award(session, viewer, "quiz", 10, f"quiz-win:{day}", label="Quiz battle won"):
        got += 10
    return got


def state(session: Session, user: User, code: str, now: datetime | None = None) -> State:
    now = now or utcnow()
    room = by_code(session, code)
    players = _players(session, room)
    if not any(p.user_id == user.id for p in players):
        raise HTTPException(403, "Join the battle first")
    qids = json.loads(room.questions_json)
    phase, i, left = phase_at(room, len(qids), now)
    answers = list(session.exec(select(QuizAnswer).where(QuizAnswer.room_id == room.id)).all())
    # A question's points count once its reveal has begun (nobody sees others' scores move mid-question).
    shown = [a for a in answers if a.q_index < i or (a.q_index == i and phase in ("reveal", "done"))]
    score = {p.user_id: sum(a.points for a in shown if a.user_id == p.user_id) for p in players}
    right = {p.user_id: sum(1 for a in shown if a.user_id == p.user_id and a.correct) for p in players}
    out = State(code=room.code, topic=room.topic, public=room.public, host=room.host_id == user.id, phase=phase,
                index=i, total=len(qids), seconds_left=round(left, 1),
                players=sorted((Player(nickname=p.nickname, score=score[p.user_id], me=p.user_id == user.id,
                                       right=right[p.user_id]) for p in players), key=lambda p: -p.score))
    if phase == "waiting":
        out.starts_in = round((room.started_at - now).total_seconds(), 1) if room.started_at else None
        return out
    lab, step = _step(qids[i])
    assert step.predict is not None
    out.question = Question(text=step.predict.question, options=[o.text for o in step.predict.options], course=lab.title)
    mine = next((a for a in answers if a.user_id == user.id and a.q_index == i), None)
    out.my_choice = mine.choice if mine else None
    if phase in ("reveal", "done"):
        out.answer, out.explain = step.predict.answer, step.predict.explain
        out.right_now = sum(1 for a in answers if a.q_index == i and a.correct)
    if phase == "done":
        ranking = sorted(((p.user_id, score[p.user_id]) for p in players), key=lambda r: -r[1])
        out.xp = _award(session, room, ranking, user.id)
    return out

