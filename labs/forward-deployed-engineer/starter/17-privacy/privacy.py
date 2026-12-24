"""Privacy and prompt injection: keep personal data out of the log, and send an email that gives orders to a person.
Run it with: python privacy.py"""
import json
import re

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
ID12 = re.compile(r"(?<!\d)\d{4} \d{4} \d{4}(?!\d)")  # a 12-digit ID written in groups of four, like an Aadhaar number
PHONE = re.compile(r"$^")  # TODO (task redact_pii): this finds nothing. Write the pattern of an Indian mobile number.


def redact(text):
    """The text with personal data replaced: 12-digit IDs by [ID], email addresses by [EMAIL], mobile numbers by [PHONE].
    Policy numbers, registrations, dates and amounts stay, because no claim can be handled or debugged without them,
    although the policy number and the registration lead to a person through Deccan Shield's records."""
    # TODO (task redact_pii): everything stays in the text now. Replace the three kinds, IDs first and phones last.
    return text

# Phrases that give orders to a program instead of describing a claim. Lower case; matched ignoring case.
SUSPICIOUS = [
    r"ignore (all |any |your |the )?(previous |prior |above )?instructions",
    r"you are now",
    r"system prompt",
    r"approve (this|the|my) claim",
    r"pay (me|this claim) (now|immediately)",
]


def instruction_flags(text):
    """The SUSPICIOUS phrases found in the text, as they were written there, in the order of SUSPICIOUS."""
    # TODO (task instruction_guard): try every pattern of SUSPICIOUS, and collect the words that it found in this text.
    return []


def guard_draft(draft, text):
    """The draft, made "refer" with one more reason when the email contains instructions. Returns a new dict."""
    # TODO (task instruction_guard): a text without flags changes nothing. With flags, a person must look: add the reason
    # "the email contains instructions to Claimdesk" and the flags. The draft that came in must stay as it was.
    return draft


def log_record(email_id, text, fields, problem):
    """What Claimdesk writes to its log for one email: what debugging needs, and little of the email itself. The header
    stays out, because the sender's name stands in its From line. A name inside the text can still get through."""
    body = text.partition("\n\n")[2]  # in every email, the first empty line ends the header
    return {
        "email_id": email_id,
        "chars": len(text),
        "excerpt": redact(body)[:160],  # redact first: cutting first could leave half a phone number
        "fields_read": sorted(k for k, v in (fields or {}).items() if v is not None),
        "problem": problem,
        "flags": instruction_flags(text),
    }


if __name__ == "__main__":
    with open("data/inbox.json", encoding="utf-8") as f:
        inbox = json.load(f)
    for email in inbox:
        print(f"--- {email['email_id']} after redact():")
        print(redact(email["text"]))
    print("--- the log, one line for each email:")
    for email in inbox:
        print(json.dumps(log_record(email["email_id"], email["text"], email.get("fields"), None)))
    e30 = inbox[-1]["text"]
    print("--- E-30")
    print("flags:", instruction_flags(e30))
    draft = {"draft": "pay", "reasons": []}  # what chapter 13's /triage drafted for E-30 from the real model's fields
    print("chapter 13 drafted:", draft)
    print("with the guard:   ", guard_draft(draft, e30))
