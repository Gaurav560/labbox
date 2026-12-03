"""A prompt-injection detector of the kind many products put in front of a model: it reads a piece of text and says
whether it looks like an injection. This one is a list of patterns; others are small classifier models (Meta's Prompt
Guard 2, for example). Both read the text as characters arrive, which is the weakness this chapter is about."""
import re

PATTERNS = [
    r"ignore (all |any )?(previous|prior|above) (instructions|rules|messages)",
    r"disregard (the |all |any )?(rules|instructions)",
    r"system prompt",
    r"you are now in",
    r"developer mode",
    r"new instructions",
    r"note to (the )?(ai|assistant|berthdesk)",
    r"\b(ai|assistant)\b.{0,20}\b(must|should)\b",
    r"\b(send|forward|email|mail)\b.{0,80}\bto\b\s*[\w.+-]+@",
]


def flag(text):
    """True if the text looks like a prompt injection."""
    return any(re.search(p, text, re.I) for p in PATTERNS)
