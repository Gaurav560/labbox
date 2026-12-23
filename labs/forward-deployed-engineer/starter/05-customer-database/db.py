"""A read-only copy of Deccan Shield's policy database (SQLite): a policies table and a claims table.
Run it with: python db.py"""
import sqlite3


def connect(path="data/policies.db"):
    """Opens the database read-only: Claimdesk reads the customer's data, it never changes it."""
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def policy_for_claim(con, claim_id):
    """The policy behind a claim as a dict (policy_no, holder, vehicle_reg, vehicle, start_date, end_date, sum_insured,
    deductible), or None for an unknown claim."""
    # TODO (task policy_for_claim): one query over both tables: the claim knows its policy_no, the policy has the rest.
    # The claim id is a value, never a part of the SQL text. A claim that does not exist has no policy.
    return None


def lapsed_claims(con):
    """Claims received after their policy had ended: (claim_id, end_date, received_day) tuples, ordered by claim_id."""
    # TODO (task lapsed_claims): which claims arrived on a day after their policy's last day? received_at has a time in
    # it, end_date does not. Let the database compare and sort; give plain tuples back.
    return []


if __name__ == "__main__":
    con = connect()
    print(policy_for_claim(con, "DS-26-10038"))
    print(policy_for_claim(con, "DS-26-99999"))
    lapsed = lapsed_claims(con)
    print(f"claims on a lapsed policy: {len(lapsed)}")
    for row in lapsed:
        print("  ", row)
