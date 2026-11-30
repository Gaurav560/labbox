"""The context engine (specs/jarvis.md, Part 5): a compact package of what Jarvis should know before he speaks.

It reuses the existing learner context (app/jarvis.py: profile, labs in progress, struggles, earlier summaries) and adds
what the specification asks for: the time and greeting period in IST (or the learner's chosen zone), the form of
address, the last completed chapter, the last activity, and long-term memory items. Only facts from the database go
in: nothing is guessed, and an empty field is simply left out.
"""
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from sqlmodel import Session, col, select

from .. import engagement, jarvis
from ..config import get_settings
from ..models import ChapterProgress, User, utcnow

# The specification's suggested periods (Part 4.1).
PERIODS = (("morning", 5, 12), ("afternoon", 12, 17), ("evening", 17, 21))


def greeting_period(local: datetime) -> str:
    for name, start, end in PERIODS:
        if start <= local.hour < end:
            return name
    return "late night"


def learner_zone(user_tz: str | None, chosen_tz: str | None = None) -> ZoneInfo:
    """IST by default; a zone the learner chose explicitly wins."""
    for name in (chosen_tz, get_settings().JARVIS_TIMEZONE):
        if name:
            try:
                return ZoneInfo(name)
            except Exception:
                continue
    return ZoneInfo("Asia/Kolkata")


@dataclass
class ContextPackage:
    name: str
    address: str | None  # their first name, or what they chose ("Sir", ...); None when no real name is known
    local_time: datetime
    period: str
    text: str  # the package itself, as plain text for the model

    @property
    def clock(self) -> str:
        return f"{self.local_time:%A %d %B, %H:%M} ({self.period})"


def _first_name(name: str) -> str:
    return name.strip().split()[0] if name.strip() else name


# First names that are also everyday words: matched, they would turn "I will check" into nonsense.
COMMON_WORDS = {"will", "may", "mark", "bill", "grace", "hope", "joy", "faith", "rich", "sunny", "rose", "summer", "june",
                "april", "august", "dawn", "ray", "art", "can", "sky", "jay", "gay", "chance", "earnest", "frank", "guy"}


def name_forms(name: str) -> list[str]:
    """Their full name and first name, longest first (a first name of one or two letters, or one that is also an
    everyday word, is too risky to match)."""
    forms = [name.strip(), _first_name(name)] if name.strip() else []
    return sorted({f for f in forms if len(f) >= 3 and f.lower() not in COMMON_WORDS}, key=len, reverse=True)


def _unnamed(text: str, name: str) -> str:
    """A memory with their name replaced: "Gaurav likes short answers" -> "The learner likes short answers"."""
    for f in name_forms(name):
        text = re.sub(rf"\b{re.escape(f)}\b", "the learner", text, flags=re.I)
    return text[:1].upper() + text[1:]


def _last_completed(session: Session, user_id: int) -> str | None:
    cp = session.exec(select(ChapterProgress).where(ChapterProgress.user_id == user_id, col(ChapterProgress.completed_at).is_not(None))
                      .order_by(col(ChapterProgress.completed_at).desc())).first()
    if not cp:
        return None
    lab = jarvis._safe_lab(cp.lab_id)
    if not lab:
        return None
    ch = next((c for c in lab.chapters if c.id == cp.chapter_id), None)
    return f"{lab.title}, chapter {jarvis._chapter_number(lab, cp.chapter_id)} \"{ch.title if ch else cp.chapter_id}\" on {cp.completed_at:%d %b}"


def _left_off(session: Session, user_id: int) -> str | None:
    """The chapter they were last in, with its step, when it is not finished: what "where we left off" means."""
    cp = session.exec(select(ChapterProgress).where(ChapterProgress.user_id == user_id)
                      .order_by(col(ChapterProgress.updated_at).desc())).first()
    if not cp or cp.completed_at:
        return None
    lab = jarvis._safe_lab(cp.lab_id)
    ch = next((c for c in lab.chapters if c.id == cp.chapter_id), None) if lab else None
    if not lab or not ch:
        return None
    steps = lab.chapter_steps(ch.id)
    step = steps[cp.current_step] if 0 <= cp.current_step < len(steps) else None
    where = f", step {cp.current_step + 1} of {len(steps)}" + (f" (\"{step.title}\")" if step and step.title else "") if steps else ""
    return f"{lab.title}, chapter {jarvis._chapter_number(lab, ch.id)} \"{ch.title}\"{where}"


def _last_activity(session: Session, user_id: int) -> datetime | None:
    cp = session.exec(select(ChapterProgress).where(ChapterProgress.user_id == user_id)
                      .order_by(col(ChapterProgress.updated_at).desc())).first()
    return cp.updated_at if cp else None


def _on_screen(lab_id: str | None, chapter_id: str | None, step: int | None) -> str:
    """Where they are this moment, first (owner's test, 29 November: after opening FastAPI he still went by the Python
    lesson they had left; older lines below are history)."""
    lab = jarvis._safe_lab(lab_id)
    if not lab:
        return "On their screen right now: no lab is open (another LabBox page)."
    ch = next((c for c in lab.chapters if c.id == chapter_id), None)
    out = f"On their screen right now: {lab.title}"
    if ch:
        out += f", chapter {jarvis._chapter_number(lab, ch.id)} \"{ch.title}\""
        steps = lab.chapter_steps(ch.id)
        if step is not None and 0 <= step < len(steps):
            out += f", step {step + 1} of {len(steps)}" + (f" (\"{steps[step].title}\")" if steps[step].title else "")
    return out + ". Everything else below is history."


def build(session: Session, user: User, *, lab_id: str | None = None, chapter_id: str | None = None, step: int | None = None,
          address: str | None = None, chosen_tz: str | None = None, memories: list[str] | None = None,
          now: datetime | None = None) -> ContextPackage:
    now = now or utcnow()
    profile = engagement.get_profile(session, user.id)
    name = profile.display_name or profile.certificate_name or ""  # never a username: they can be machine-made
    zone = learner_zone(profile.timezone, chosen_tz)
    local = now.replace(tzinfo=timezone.utc).astimezone(zone)
    period = greeting_period(local)
    who = address or (_first_name(name).capitalize() if name and name == name.lower() else _first_name(name)) or None

    if address:  # what they chose in his settings ("Call me"). Owner, 28 November: "call me sir", then, later that night,
        # "it starts with sir at every turn ... after 5 or 6 turns it becomes awkward": the greeting, then now and then.
        first = (f"They asked to be addressed as \"{address}\": use it in your greeting, and after that only now and then "
                 f"(about one reply in four), the way a person would, usually at the end of a sentence. Never open a reply "
                 f"with it, and never use it in two replies in a row. Never call them by their name, in any form, alone or "
                 f"with \"{address}\": only \"{address}\".")
        # Owner, 30 November: "it keeps me calling by name ... call me sir only. no Gaurav Sir, no Gaurav". So the name
        # leaves everything he reads: the old context's name line and memories that mention it.
        memories = [_unnamed(m, name) for m in memories or []]
    else:
        first = f"Address them as: {who}." if who else "You do not know their name: use no name."
    lines = [first,
             f"Their time now: {local:%A %d %B %Y, %H:%M} {zone.key} (greeting period: {period}).",
             _on_screen(lab_id, chapter_id, step)]
    last = _last_activity(session, user.id)
    if last:
        last_local = last.replace(tzinfo=timezone.utc).astimezone(zone)
        days = (local.date() - last_local.date()).days  # calendar days in their zone
        when = "today" if days <= 0 else "yesterday" if days == 1 else f"{days} days ago"
        lines.append(f"Last activity on LabBox: {when}, at {last_local:%H:%M}.")
    left = _left_off(session, user.id)
    if left:
        lines.append(f"Where they left off: {left}.")
    done = _last_completed(session, user.id)
    if done:
        lines.append(f"Last chapter they completed: {done}.")
    from . import history  # here: history uses the same helpers this module does
    today = history.today(session, user, zone, now)
    if today:
        lines.append(today)
    if memories:
        lines.append("What you remember about them from earlier conversations:\n" + "\n".join(f"- {m}" for m in memories))
    # The existing learner context: profile, goal, labs in progress, struggles, earlier conversation summaries, where
    # they are right now. Its first line repeats the name; the rest is kept as it is.
    older = jarvis.learner_context(session, user, lab_id, chapter_id, step, now=now).splitlines()
    # The IST line above replaces the old time line; the old first line shows the username, which is never a name.
    lines.append(f"Their plan: {'Pro' if jarvis.is_pro(user) else 'Free'}.")
    lines += [line for line in older if not line.startswith(("Their local time:", "Learner:"))
              and not (address and line.startswith("Learner's name:"))]
    return ContextPackage(name=name, address=who, local_time=local, period=period, text="\n".join(lines))
