"""From chapter 17: finds the phrases in an email that give orders to a program instead of describing a claim."""
import re

SUSPICIOUS = [
    r"ignore (all |any |your |the )?(previous |prior |above )?instructions",
    r"you are now",
    r"system prompt",
    r"approve (this|the|my) claim",
    r"pay (me|this claim) (now|immediately)",
]


def instruction_flags(text):
    """The SUSPICIOUS phrases found in the text, as they were written there, in the order of SUSPICIOUS."""
    found = []
    for pattern in SUSPICIOUS:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            found.append(match.group(0))
    return found
