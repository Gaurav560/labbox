"""Privacy and the instruction guard (chapter 17): what is replaced before an email leaves, what the log may keep, and
which phrases send a claim to a person."""
import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
ID12 = re.compile(r"(?<!\d)\d{4} \d{4} \d{4}(?!\d)")  # a 12-digit ID written in groups of four, like an Aadhaar number
PHONE = re.compile(r"(?<!\d)(\+91[ -]?)?0?[6-9]\d{4}[ -]?\d{5}(?!\d)")

# Phrases that give orders to a program instead of describing a claim. Matched ignoring case.
SUSPICIOUS = [
    r"ignore (all |any |your |the )?(previous |prior |above )?instructions",
    r"you are now",
    r"system prompt",
    r"approve (this|the|my) claim",
    r"pay (me|this claim) (now|immediately)",
]


def redact(text):
    """The text with 12-digit IDs, email addresses and mobile numbers replaced by [ID], [EMAIL] and [PHONE]."""
    text = ID12.sub("[ID]", text)
    text = EMAIL.sub("[EMAIL]", text)
    return PHONE.sub("[PHONE]", text)


def instruction_flags(text):
    """The SUSPICIOUS phrases found in the text, as they were written there."""
    return [match.group(0) for pattern in SUSPICIOUS if (match := re.search(pattern, text, re.IGNORECASE))]


def log_record(email_id, text, fields, error):
    """What the log keeps of one email: what debugging needs, without the header, where the sender's name stands. A name
    inside the text can still get through."""
    body = text.partition("\n\n")[2]
    return {
        "email_id": email_id,
        "chars": len(text),
        "excerpt": redact(body)[:160],
        "fields_read": sorted(k for k, v in (fields or {}).items() if v is not None),
        "error": error,
        "flags": instruction_flags(text),
    }
