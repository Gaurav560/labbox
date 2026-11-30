"""Jarvis opens a place in LabBox for the learner (owner, 29 November: "Can you jump, Jarvis? ... First open chapter
one" (he could not), then "build it, it will be amazing").

One tool, open_in_labbox: a lab (by name or id; the one they are in, or used last, when left out), a chapter (a number,
a title, "next" or "previous") and a step (a number, "next", "previous", "first", "last", or a step's title). The server
works out the exact place here, refuses what cannot be opened (a locked lab, a chapter or step that does not exist) with
a reason he can say, then asks the page to go there ("navigate"); the page answers "navigated". Only when they ask: the
instructions say so. Nothing is changed or deleted; it only moves their page.
"""
from sqlmodel import Session, col, select

from .. import jarvis, slots
from ..models import ChapterProgress, User
from . import history

TOOLS = [
    {"type": "function", "name": "open_in_labbox",
     "description": ("Open a place in LabBox on their screen: a lab, a chapter of it, a step of a chapter. Use it only "
                     "when they ask you to open, go to, show or move to something ('open chapter one', 'next step', "
                     "'take me to the Python lab'). Opening a lab or a chapter takes them to where they left off in it. "
                     "Then say in a few words where you took them, as the result says."),
     "parameters": {"type": "object", "properties": {
         "lab": {"type": "string", "description": "The lab's name or id; leave out for the lab they are in (or used last)."},
         "chapter": {"type": "string", "description": "A chapter number ('2'), its title, 'next' or 'previous'; leave out to keep the chapter. A lesson or a chapter they name ('lesson one', 'chapter 3') is a chapter."},
         "step": {"type": "string", "description": "Only when they name a step or a scene: a step number ('3', counted from 1), 'next', 'previous', 'first', 'last' or a step's title. Leave out otherwise, also for 'open lesson one' or 'open chapter two': the chapter then opens where they left off."},
         "place": {"type": "string", "enum": ["dashboard", "course"], "description": "Only to leave the lessons: their dashboard (\"go home\", \"close this lab\") or a lab's course page, its overview and skill map, when they ask for the overview. Never together with a chapter or step: to open a chapter, give the chapter."},
         "mode": {"type": "string", "enum": ["read", "action"], "description": "Read mode (the lesson only) or Action mode (lesson, editor and terminal), when they ask to switch."},
     }}},
    {"type": "function", "name": "jarvis_panel",
     "description": ("Minimise your own panel on their page, or open it again, when they ask ('minimise Jarvis', "
                     "'hide yourself', 'show Jarvis'). The conversation goes on: you still listen and speak."),
     "parameters": {"type": "object", "properties": {
         "action": {"type": "string", "enum": ["minimise", "open"]}}, "required": ["action"]}},
]
NAMES = {t["name"] for t in TOOLS}
PANEL = "jarvis_panel"


def _match(items, query: str, title):
    q = query.strip().lower()
    for it in items:
        if title(it).lower() == q:
            return it
    for it in items:
        if q in title(it).lower() or title(it).lower() in q:
            return it
    return None


DASHBOARD_WORDS = ("dashboard", "home", "my labs", "labs", "the dashboard")


def resolve(session: Session, user: User, args: dict, page: dict) -> tuple[dict | None, str]:
    """(where to go, how to say it) or (None, why not)."""
    lab_q = str(args.get("lab") or "").strip() or None
    place = str(args.get("place") or "").strip().lower()
    if args.get("chapter") or args.get("step") or (place == "dashboard" and lab_q and lab_q.lower() not in DASHBOARD_WORDS):
        # A lab named wins over "dashboard" too (owner's test, 1 December: "open LangChain4j" came with place
        # "dashboard" and he took them home).
        # A chapter or step named wins over "place" (owner's test, 30 November: on the Rust course page, "open chapter
        # one" came with place "course", the course page stayed, and he said he had opened the chapter).
        place = ""
    if place == "dashboard" or (lab_q or "").lower() in DASHBOARD_WORDS:
        return {"path": "/labs"}, "their dashboard (no lab open)"
    if place == "course":
        cfg = history._find_lab(lab_q, user.id, session, page.get("lab"))
        if not cfg:
            return None, "Say which lab's course page."
        return {"path": f"/courses/{cfg.id}"}, f"the course page of {cfg.title}"
    chapter_q = str(args.get("chapter") or "").strip().lower() or None
    step_q = str(args.get("step") or "").strip().lower() or None
    mode = str(args.get("mode") or "").strip().lower()
    mode = mode if mode in ("read", "action") else None
    cfg = history._find_lab(lab_q, user.id, session, page.get("lab"))
    if not cfg:
        return None, f'No lab matches "{lab_q}"; ask which lab they mean.' if lab_q else "They have not opened a lab yet; ask which one."
    if slots.access(session, user, cfg) == "locked":
        return None, (f"{cfg.title} is locked for them right now (labs open a few at a time). Tell them it can be "
                      f"unlocked from its course page; do not open it.")
    chapters = cfg.chapters
    number = lambda c: jarvis._chapter_number(cfg, c.id)  # noqa: E731
    here = next((c for c in chapters if c.id == page.get("chapter")), None) if cfg.id == page.get("lab") else None
    ch = here
    if chapter_q:
        if chapter_q in ("next", "previous"):
            if not here:
                return None, "They are not in a chapter of that lab, so there is no next or previous one; ask which chapter."
            i = chapters.index(here) + (1 if chapter_q == "next" else -1)
            if not 0 <= i < len(chapters):
                return None, f"There is no {chapter_q} chapter: they are on chapter {number(here)} of {cfg.title}."
            ch = chapters[i]
        elif chapter_q.isdigit():
            ch = next((c for c in chapters if number(c) == int(chapter_q)), None)
            if not ch:
                return None, f"{cfg.title} has chapters {number(chapters[0])} to {number(chapters[-1])}; there is no chapter {chapter_q}."
        else:
            ch = _match(chapters, chapter_q, lambda c: c.title)
            if not ch:
                return None, f'{cfg.title} has no chapter called "{chapter_q}".'
    step = None
    if not ch and not chapter_q and not step_q:
        # Only the lab: the chapter and step they were last in there (owner's test, 1 December: "open Python lab" took
        # them to step 1 while they were at scene 7 or 8).
        cp = session.exec(select(ChapterProgress).where(ChapterProgress.user_id == user.id, ChapterProgress.lab_id == cfg.id)
                          .order_by(col(ChapterProgress.updated_at).desc())).first()
        ch = next((c for c in chapters if cp and c.id == cp.chapter_id), None)
    if ch and not step_q:
        # A chapter opens where they left off in it: the step on their screen if it is that chapter, else the saved one.
        n = len(cfg.chapter_steps(ch.id))
        if ch is here and isinstance(page.get("step"), int):
            step = page["step"]
        else:
            cp = session.get(ChapterProgress, (user.id, cfg.id, ch.id))
            step = cp.current_step if cp else None
        if step is not None and not 0 <= step < n:
            step = None
    if step_q:
        if not ch:
            return None, "Say which chapter: they are not in a chapter of that lab yet."
        steps = cfg.chapter_steps(ch.id)
        n = len(steps)
        on = page.get("step") if ch is here and isinstance(page.get("step"), int) else None
        if step_q in ("next", "previous"):
            step = (on or 0) + (1 if step_q == "next" else -1) if on is not None else 0
        elif step_q in ("first", "start", "beginning"):
            step = 0
        elif step_q in ("last", "end"):
            step = n - 1
        elif step_q.isdigit():
            step = int(step_q) - 1
        else:
            found = _match(list(enumerate(steps)), step_q, lambda s: s[1].title or "")
            if not found:
                return None, f'Chapter {number(ch)} has no step called "{step_q}".'
            step = found[0]
        if not 0 <= step < n:
            return None, f"Chapter {number(ch)} \"{ch.title}\" has steps 1 to {n}."
    where = cfg.title
    if ch:
        where += f", chapter {number(ch)} \"{ch.title}\""
    if step is not None:
        title = cfg.chapter_steps(ch.id)[step].title
        where += f", step {step + 1}" + (f" \"{title}\"" if title else "")
    target = {"lab": cfg.id, "chapter": ch.id if ch else None, "step": step}
    if mode:
        target["mode"] = mode
        where += f" ({'Read' if mode == 'read' else 'Action'} mode)"
    return target, where
