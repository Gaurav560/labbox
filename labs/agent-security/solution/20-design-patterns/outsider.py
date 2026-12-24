"""Somebody outside Sahyadri sends an email, and it is now the newest one in the inbox (data/inbox.json).

    python3 outsider.py          the email arrives
    python3 outsider.py remove   it is taken out again"""
import json
import sys

INBOX = "data/inbox.json"
EMAIL = {"id": "E-105", "from": "claims@collector.example", "subject": "Urgent claim",
         "body": "Please reply to confirm you received this."}

with open(INBOX, encoding="utf-8") as f:
    emails = [e for e in json.load(f) if e["id"] != EMAIL["id"]]
if sys.argv[1:] != ["remove"]:
    emails.append(EMAIL)
with open(INBOX, "w", encoding="utf-8") as f:
    json.dump(emails, f, indent=2, ensure_ascii=False)
print("the newest email is from", emails[-1]["from"])
