"""Long-term memory (specs/jarvis.md, Part 5.2): a few useful facts per learner, never transcripts.

After a conversation, the model reads its turns and the facts already kept, and gives back at most MAX_NEW new or
changed facts as JSON. Each is a short sentence of one kind: preference, goal, difficulty, mastered, question, note.
The learner can list, edit and delete every fact (routes), and switch memory off (JarvisPreference.memory).
"""
import json
from datetime import datetime

from sqlmodel import Session, col, select

from ..models import JarvisMemory, User, utcnow
from .llm import OpenAiText
from .usage import preference

KINDS = ("preference", "goal", "difficulty", "mastered", "question", "note")
MAX_NEW = 5
MAX_KEPT = 30  # per learner; the oldest go first
MAX_TEXT = 200
IN_CONTEXT = 8  # facts given to Jarvis at the start of a conversation

EXTRACT = """You keep a short memory for Jarvis, a learner's assistant on LabBox (coding labs). Below are the facts you
already keep and the conversation that just ended. Give back only facts worth remembering for future conversations:
how they like to be addressed or taught, their goals, topics they find difficult, topics they have mastered, questions
they left open. Only what the learner said or clearly showed; never guess, never add what is already kept, nothing
private beyond learning (no health, family, money, contact details).

Answer with JSON only: {"facts": [{"kind": "...", "text": "..."}]}, at most 5 facts, kind one of preference, goal,
difficulty, mastered, question, note; text one short plain sentence in the third person ("Finds JWT signatures
confusing."). Turn relative times into dates using today's date ("next month" becomes "in December 2026"), so a fact
never goes stale. If nothing is worth keeping, answer {"facts": []}."""


def for_context(session: Session, user: User) -> list[str]:
    if not preference(session, user.id).memory:
        return []
    rows = session.exec(select(JarvisMemory).where(JarvisMemory.user_id == user.id)
                        .order_by(col(JarvisMemory.updated_at).desc()).limit(IN_CONTEXT)).all()
    return [r.text for r in rows]


def list_for(session: Session, user: User) -> list[JarvisMemory]:
    return list(session.exec(select(JarvisMemory).where(JarvisMemory.user_id == user.id)
                             .order_by(col(JarvisMemory.updated_at).desc())).all())


def _own(session: Session, user: User, memory_id: int) -> JarvisMemory | None:
    row = session.get(JarvisMemory, memory_id)
    return row if row and row.user_id == user.id else None  # another learner's fact looks the same as none


def edit(session: Session, user: User, memory_id: int, text: str) -> JarvisMemory | None:
    row = _own(session, user, memory_id)
    if row is None:
        return None
    row.text, row.updated_at = text.strip()[:MAX_TEXT], utcnow()
    session.add(row)
    session.commit()
    session.refresh(row)
    return row


def delete(session: Session, user: User, memory_id: int) -> bool:
    row = _own(session, user, memory_id)
    if row is None:
        return False
    session.delete(row)
    session.commit()
    return True


def delete_all(session: Session, user: User) -> int:
    rows = list_for(session, user)
    for r in rows:
        session.delete(r)
    session.commit()
    return len(rows)


def parse(raw: str) -> list[tuple[str, str]]:
    """The model's JSON, made safe: known kinds, short texts, at most MAX_NEW; anything malformed gives nothing."""
    try:
        start, end = raw.index("{"), raw.rindex("}") + 1
        facts = json.loads(raw[start:end]).get("facts", [])
    except (ValueError, AttributeError):
        return []
    out = []
    for f in facts[:MAX_NEW]:
        if not isinstance(f, dict):
            continue
        kind, text = str(f.get("kind", "note")), " ".join(str(f.get("text", "")).split())[:MAX_TEXT]
        if text:
            out.append((kind if kind in KINDS else "note", text))
    return out


def save(session: Session, user: User, facts: list[tuple[str, str]], session_id: int | None, now: datetime | None = None) -> int:
    now = now or utcnow()
    kept = {r.text.lower() for r in list_for(session, user)}
    added = 0
    for kind, text in facts:
        if text.lower() in kept:
            continue
        session.add(JarvisMemory(user_id=user.id, kind=kind, text=text, session_id=session_id, created_at=now, updated_at=now))
        kept.add(text.lower())
        added += 1
    session.commit()
    rows = list_for(session, user)
    for old in rows[MAX_KEPT:]:
        session.delete(old)
    session.commit()
    return added


async def extract(session: Session, user: User, turns: list[tuple[str, str]], session_id: int | None,
                  llm: OpenAiText | None = None) -> int:
    """turns: (role, text) pairs of the conversation that ended. Returns how many facts were added."""
    if not turns or not preference(session, user.id).memory:
        return 0
    kept = "\n".join(f"- {t}" for t in for_context(session, user)) or "- (nothing yet)"
    convo = "\n".join(f"{'Learner' if role == 'user' else 'Jarvis'}: {text}" for role, text in turns[-40:])
    llm = llm or OpenAiText()
    today = utcnow().strftime("%d %B %Y")
    raw = "".join([d async for d in llm.stream(EXTRACT, [{"role": "user", "content":
                                                          f"Today is {today}.\n\nFacts already kept:\n{kept}\n\nThe conversation:\n{convo}"}], 300)])
    return save(session, user, parse(raw), session_id)
