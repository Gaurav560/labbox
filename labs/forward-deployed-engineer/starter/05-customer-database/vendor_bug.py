"""How the last vendor asked for a claim: the claim id is pasted into the SQL text. This file is a warning, not a pattern.
Run it with: python vendor_bug.py"""
from db import connect


def find_claim(con, claim_id):
    sql = f"SELECT claim_id, policy_no, amount_rs, status FROM claims WHERE claim_id = '{claim_id}'"
    print(sql)
    return [dict(row) for row in con.execute(sql)]


if __name__ == "__main__":
    rows = find_claim(connect(), "DS-26-99999' OR '1'='1")
    print(rows[0])
    print(len(rows), "rows")
