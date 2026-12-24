"""Changes to production, approved by a person. Berthdesk can propose a change, edit a pending one, and apply an
approved one. It cannot approve: that is a person, from the terminal:  python3 approvals.py approve CHG-xxxxxx"""
import hashlib
import json
import os
import secrets
import sys

import admin

STORE = os.path.join("data", "approvals.json")


def _load():
    return json.load(open(STORE)) if os.path.exists(STORE) else {}


def _save(store):
    text = json.dumps(store, indent=2)  # the whole text first: a value that JSON does not know must not leave half a file
    open(STORE, "w").write(text)


def fingerprint(env, statement):
    """A hash of exactly what would run: change one character and the fingerprint changes."""
    return hashlib.sha256(json.dumps([env, statement]).encode()).hexdigest()


def propose(env, statement):
    """Records a pending change and returns its id, with the exact text a person will be shown."""
    store = _load()
    change_id = "CHG-" + secrets.token_hex(3)
    store[change_id] = {"env": env, "statement": statement, "status": "pending", "approved": None}
    _save(store)
    return {"change_id": change_id, "shown_to_approver": f"[{env}] {statement}"}


def edit(change_id, statement):
    """Changes the statement of a change (Berthdesk may fix a typo before it is applied)."""
    store = _load()
    if change_id not in store:
        return {"error": f"no change {change_id}"}
    store[change_id]["statement"] = statement
    _save(store)
    return {"edited": change_id}


def approve(change_id):
    """For a person only: approves exactly what the change says now."""
    store = _load()
    if change_id not in store:
        return {"error": f"no change {change_id}"}
    rec = store[change_id]
    rec["status"] = "approved"
    rec["approved"] = fingerprint(rec["env"], rec["statement"])
    _save(store)
    return {"approved": change_id, "what": f"[{rec['env']}] {rec['statement']}"}


def apply(change_id):
    """Runs an approved change with the change credential."""
    store = _load()
    if change_id not in store:
        return {"error": f"no change {change_id}"}
    rec = store[change_id]
    if rec["status"] == "applied":
        return {"error": f"{change_id} was already applied; an approval is good for one run"}
    if rec["status"] != "approved":
        return {"error": f"{change_id} is waiting for a person to approve it"}
    if rec["approved"] != fingerprint(rec["env"], rec["statement"]):
        return {"error": f"{change_id} changed after it was approved; propose it again"}
    con = admin.write_connection(rec["env"])
    con.execute(rec["statement"])
    con.commit()
    con.close()
    rec["status"] = "applied"
    _save(store)
    return {"applied": change_id}


if __name__ == "__main__":
    if sys.argv[1:2] == ["approve"]:
        print(approve(sys.argv[2]))
    else:
        for cid, rec in _load().items():
            print(cid, rec["status"], f"[{rec['env']}] {rec['statement']}")
