"""Jarvis leads the conversation (owner, 29 November: "I want Jarvis to lead the conversation, keep asking and talking
with me from time to time, not like now where I have to start it ... like a normal Iron Man type Jarvis").

He speaks up by himself at moments, as an attentive assistant would, not on a timer for its own sake:
- events, from the page's live notes: a chapter opened, a Check passed, a chapter finished, the same task failing a
  second time (once per task), coming back after being away;
- quiet time: on a lab page with no typing, step or Check for a while (stuck: a gentle check-in, once per quiet stretch);
  a long quiet stretch while they work (a tip or a question: Leading only); a long session (a break, once).
How much: the learner's chattiness: quiet (only when spoken to), normal (events and the stuck check-in), leading (all).
Never while anyone is speaking or they are typing, never with the page hidden or unfocused, never within MOMENT_GAP of
the last words. session.py runs the loop (_initiative_loop); this module holds the rules and what each moment asks for.
"""
from dataclasses import dataclass

EVENT_KINDS = {"chapter", "check_passed", "chapter_done", "failed_twice", "welcome_back"}
NORMAL = EVENT_KINDS | {"stuck"}
LEADING = NORMAL | {"tip", "break"}
MOMENT_TTL = 120.0  # an event not spoken about within this long is let go (it is no longer news)
TYPING_QUIET = 15.0  # seconds after their last keystroke before he may speak up


def allowed(chattiness: str, kind: str) -> bool:
    return kind in {"quiet": set(), "normal": NORMAL, "leading": LEADING}.get(chattiness, LEADING)


@dataclass
class Moment:
    kind: str
    at: float  # when it happened (monotonic)
    detail: str = ""


TASKS = {
    "chapter": """You speak first, unprompted: they have just opened {detail}. In one or two sentences, say in plain
words what this chapter is about and why it is worth their time, then offer a quick picture of it before they start, or
to leave them to read. Look at the lesson step first if it helps.""",
    "check_passed": """You speak first, unprompted: their Check has just passed ({detail}). Acknowledge it briefly and
specifically, with understated warmth (no gushing), and say what comes next, in one or two sentences.""",
    "chapter_done": """You speak first, unprompted: they have just finished a whole chapter ({detail}). Congratulate them
briefly, like a quietly proud assistant, and suggest the next chapter, or a short break if they have been at it a while.""",
    "failed_twice": """You speak first, unprompted: their Check has just failed again on the same task ({detail}). In one
short sentence, offer to look at it with them (a hint, or what the message means). Do not give the answer, do not
explain yet: just the offer, then let them answer.""",
    "welcome_back": """You speak first, unprompted: they have just come back to LabBox after being away for about {detail}
minutes. Welcome them back in one sentence and remind them where they were, with one question to get them going.""",
    "stuck": """You speak first, unprompted: they have been on the same place for a few minutes without typing, moving on or
pressing Check ({detail}). Check in gently, like an attentive assistant who noticed: look at their screen first, then one
sentence that shows you know where they are, and one offer (a hint, the step explained, or what an error means). No
lecture.""",
    "tip": """You speak first, unprompted: it has been quiet for a while and they are working ({detail}). Say something
genuinely useful about exactly what they are doing now: a short tip, a small insight, or a quick question to check their
understanding. Look at their screen first. One or two sentences, ending with a question. Never generic small talk.""",
    "break": """You speak first, unprompted: they have been working for about {detail} minutes in one go. In one sentence,
suggest a short break, warmly, with a light touch of dry wit (mention the hour if it is late). They may ignore it.""",
}


def task(m: Moment) -> str:
    return TASKS[m.kind].format(detail=m.detail or "the lab they are in")


MAX_SENTENCES = 2


def trim(text: str) -> list[str]:
    """An unprompted line, at most MAX_SENTENCES: his first point, and his closing question if he asked one (owner's
    tests, 29 November: asked for one or two sentences, he still sometimes spoke four, about 25 seconds, unasked)."""
    import re
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", " ".join(text.split())) if s]
    if len(sentences) <= MAX_SENTENCES:
        return sentences
    return [sentences[0], sentences[-1]]  # his point, and how he closes (usually the offer or the question)
