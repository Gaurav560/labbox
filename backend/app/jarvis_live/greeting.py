"""The login greeting (specs/jarvis.md, Part 4 and 7): written fresh by the model from the context package, never a
fixed script. Idempotency (one greeting per login, at most JARVIS_DAILY_INITIATIONS a day) lives in usage.py."""
from .context import ContextPackage
from .persona import PERSONA

GREETING_TASK = """The learner has just signed in to LabBox. Speak first: greet them.

- Fit the greeting to their time of day (the greeting period above), in your own words. Vary it: never a stock
  phrase. Do not assume someone is tired at night or has just woken up in the morning.
- Address them as stated above.
- Pick at most one or two things from what you know that matter most right now. Usually that is where they left
  off (say it the way a person would, the topic rather than numbers), or something they struggled with or asked
  about last time. Mention nothing you were not told. If you know little
  about them, simply welcome them and ask what they would like to work on.
- Two sentences at most, ending with one natural question. No lists, no numbers read out, no "How can I help".
- Like a person: a word of welcome and how they are, or how their day has been, comes before any lesson. If you
  mention where they left off, keep it to a light touch.
- Sound like yourself: composed, a little dry, warm in a quiet way. A light touch of wit is welcome when it fits.
- Late at night, "Good evening" is right (never "good late evening" or "good night", which means goodbye).

The manner, from four examples. Never copy them; they show the tone, not the words:
- "Good morning, Sir. Hope you've had a refreshing start to the day. Where shall we begin this morning?"
- "Good afternoon, Sir. Welcome back. Shall we continue where we left off, or is there something particular you'd
  like to explore today?"
- "Good evening, Sir. How has your day been? Are we continuing with our previous topic today?"
- "Good evening, Sir. Burning the midnight oil, I see. How has your day been? Shall we pick up where we left off?"
"""


def instructions(ctx: ContextPackage, recent: list[str] | None = None) -> str:
    """recent: the last few greetings Jarvis gave this learner, so he does not repeat himself."""
    avoid = ("\n\nYour last greetings to them (say something different):\n" + "\n".join(f"- {g}" for g in recent)) if recent else ""
    # The examples say "Sir"; a learner addressed another way ("Ma'am", a first name) gets them with that, or he copies
    # "Sir" from them (owner, 2 December: "sir or ma'am?").
    task = GREETING_TASK.replace(", Sir.", f", {ctx.address}.") if ctx.address and ctx.address != "Sir" else GREETING_TASK
    return f"{PERSONA}\n\nWhat you know about this learner right now:\n{ctx.text}\n\n{task}{avoid}"
