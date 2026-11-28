"""What Jarvis can see of the learner's LabBox screen (owner, 29 November: "let him see my screen and terminal ...
Jarvis should feel like a personal assistant who knows everything happening in LabBox").

Not a picture of their screen: the LabBox page itself reports what it shows (the page, the lab and step, the open file
with their unsaved code and cursor, the Check result, the tutor's last answer, the terminals' last lines). Only LabBox,
never another tab or app; nothing is stored. The page hides secrets before anything leaves it (jarvisScreen.ts), and
this module hides them again (redact) before the model sees a word, so a page that missed one still cannot leak it.

Two tools, answered by the page over the conversation's WebSocket (session.py asks with "screen_request"):
get_screen and get_terminal. Offered only while the learner allows it (JarvisPreference.screen).
"""
import json
import re

TOOLS = [
    {"type": "function", "name": "get_screen",
     "description": ("What is on the learner's LabBox screen right now: the page they are on; in a lab, the chapter, "
                     "step and task, the file open in the editor with their unsaved code, the cursor line and any "
                     "selected text, the last Check result, the tutor's last answer, and the last lines of their "
                     "terminal. It already holds the Check result, the task and the terminal, so one look is usually "
                     "all you need. Look before answering whenever they say 'this', 'here', 'my code', 'this error', "
                     "or ask what is wrong."),
     "parameters": {"type": "object", "properties": {}}},
    {"type": "function", "name": "get_terminal",
     "description": ("The last lines of every terminal open on the learner's LabBox page (commands they ran and what "
                     "came back), the one they are looking at first."),
     "parameters": {"type": "object", "properties": {}}},
]
NAMES = {t["name"] for t in TOOLS}
MAX_CHARS = 14_000  # what the model gets of one look (about 3,500 tokens)

HIDDEN = "[hidden]"
_SECRET_FILE = re.compile(r"(^|/)(\.env(\..*)?|.*\.pem|id_rsa.*|.*secret.*|.*credential.*)$", re.I)
_PATTERNS = [
    # NAME=value or name: value, for names that usually hold secrets
    (re.compile(r"((?:[A-Za-z0-9_]*?)(?:api[_-]?key|secret|token|passw(?:or)?d|pwd|private[_-]?key|access[_-]?key|"
                r"auth[_-]?key|client[_-]?secret)[A-Za-z0-9_]*[\"']?\s*[:=]\s*)([\"']?)[^\s\"',;]{4,}", re.I),
     r"\1\2" + HIDDEN),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"), HIDDEN),  # OpenAI and similar keys
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"), HIDDEN),  # GitHub tokens
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), HIDDEN),  # AWS access key ids
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), HIDDEN),  # Slack tokens
    (re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{16,}=*", re.I), "Bearer " + HIDDEN),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}"), HIDDEN),  # JWTs
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?(-----END [A-Z ]*PRIVATE KEY-----|$)", re.S), HIDDEN),
]


def redact(text: str) -> str:
    """The text with anything that looks like a secret replaced by [hidden]."""
    for pattern, repl in _PATTERNS:
        text = pattern.sub(repl, text)
    return text


def secret_file(path: str) -> bool:
    return bool(_SECRET_FILE.search(path or ""))


def _clean(value):
    """Every string in what the page sent, redacted; files that usually hold secrets, hidden whole."""
    if isinstance(value, dict):
        out = {}
        for k, v in value.items():
            if k in ("content", "code") and secret_file(str(value.get("path") or value.get("file") or "")):
                out[k] = "(hidden: this file usually holds secrets)"
            else:
                out[k] = _clean(v)
        return out
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, str):
        return redact(value)
    return value


def describe(data, what: str) -> str:
    """What the model gets of one look: the page's report, cleaned and cut to MAX_CHARS."""
    if not isinstance(data, dict) or not data:
        return "The LabBox page sent nothing to see."
    text = json.dumps(_clean(data), ensure_ascii=False, indent=1)
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + "\n... (cut here: the rest did not fit)"
    head = ("Their LabBox screen right now" if what == "get_screen" else "Their LabBox terminals right now")
    return (f"{head} (reported by the page; [hidden] marks secrets taken out; never read code aloud beyond a few "
            f"words, say which line to look at):\n{text}")
