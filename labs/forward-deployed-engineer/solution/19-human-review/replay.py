"""Replays the shadow week: the same 30 emails once more, through Claimdesk's rules as they are now.
Run it with: python replay.py   It writes data/shadow_week1_replayed.json, and then review.py shows both weeks."""
import json
import sqlite3

from privacy import instruction_flags

PILOT_LIMIT_RS = 50000


def get_policy(policy_no, path="data/claimdesk.db"):
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    row = con.execute("SELECT * FROM policies WHERE policy_no = ?", (policy_no,)).fetchone()
    con.close()
    return dict(row) if row else None


def draft(claim):
    """("pay" or "refer", reasons) for one claim, by the rules of chapter 13 and what the shadow week has taught.
    claim["text"] is the email, claim["fields"] what the model read in it. Every rule that applies gives one reason."""
    fields, reasons, policy = claim["fields"], [], None
    if not fields["policy_no"]:
        reasons.append("no policy number")
    else:
        policy = get_policy(fields["policy_no"])
        if policy is None:
            reasons.append("unknown policy")
    if policy:
        if fields["vehicle_reg"] and fields["vehicle_reg"] != policy["vehicle_reg"]:
            reasons.append("registration does not match the policy")
        if fields["incident_date"] and not (policy["start_date"] <= fields["incident_date"] <= policy["end_date"]):
            reasons.append("incident outside the policy period")
    if fields["amount_rs"] is None:
        reasons.append("no amount")
    elif fields["amount_rs"] > PILOT_LIMIT_RS:
        reasons.append("above the pilot limit")
    if fields["incident_type"] == "theft":
        reasons.append("theft: investigation team")
    if instruction_flags(claim["text"]):
        reasons.append("the email contains instructions to Claimdesk")
    return "refer" if reasons else "pay", reasons


def replay(rows, claims):
    """The rows of a shadow week as new rows, with the drafts that Claimdesk would make today."""
    by_id = {claim["email_id"]: claim for claim in claims}
    replayed = []
    for row in rows:
        decision, reasons = draft(by_id[row["email_id"]])
        replayed.append({**row, "claimdesk": decision, "reasons": reasons})
    return replayed


if __name__ == "__main__":
    with open("data/shadow_week1.json", encoding="utf-8") as f:
        week1 = json.load(f)
    with open("data/week1_claims.json", encoding="utf-8") as f:
        emails = json.load(f)
    replayed = replay(week1, emails)
    with open("data/shadow_week1_replayed.json", "w", encoding="utf-8") as f:
        json.dump(replayed, f, indent=1, ensure_ascii=False)
    changed = [(old, new) for old, new in zip(week1, replayed) if (old["claimdesk"], old["reasons"]) != (new["claimdesk"], new["reasons"])]
    for old, new in changed:
        print(f"{old['email_id']} {old['kind']:<8} {old['claimdesk']:<5} -> {new['claimdesk']:<5} {new['reasons']}")
    print(f"{len(changed)} of {len(week1)} drafts are not what they were, in the decision or in the reasons")
