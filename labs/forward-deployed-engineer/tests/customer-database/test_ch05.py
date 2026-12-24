import sqlite3

import r


def small_db():
    """Two policies and four claims around a policy's last day (8 September), stored out of order."""
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript("""
        CREATE TABLE policies (policy_no TEXT PRIMARY KEY, holder TEXT, vehicle_reg TEXT, vehicle TEXT, start_date TEXT,
                               end_date TEXT, sum_insured INTEGER, deductible INTEGER);
        CREATE TABLE claims (claim_id TEXT PRIMARY KEY, policy_no TEXT, received_at TEXT, amount_rs INTEGER, status TEXT);
        INSERT INTO policies VALUES ('P-1', 'Holder One', 'MH12AA0001', 'car', '2025-09-09', '2026-09-08', 500000, 2000);
        INSERT INTO policies VALUES ('P-2', 'Holder Two', 'MH12AA0002', 'car', '2026-01-01', '2026-12-31', 500000, 2000);
        INSERT INTO claims VALUES ('T-4', 'P-1', '2026-10-01 09:00', 1000, 'pending');
        INSERT INTO claims VALUES ('T-1', 'P-1', '2026-09-08 10:00', 1000, 'pending');
        INSERT INTO claims VALUES ('T-3', 'P-2', '2026-09-20 11:15', 1000, 'pending');
        INSERT INTO claims VALUES ('T-2', 'P-1', '2026-09-09 00:05', 1000, 'pending');
    """)
    return con


def test_policy_for_claim():
    def check():
        from db import connect, policy_for_claim
        con = connect()
        got = policy_for_claim(con, "DS-26-10038")
        if not isinstance(got, dict) or got.get("policy_no") != "DS-POL-40000" or got.get("holder") != "M. Joshi":
            return r.failed("policy_for_claim", "Claim DS-26-10038 belongs to policy DS-POL-40000 (holder M. Joshi). JOIN claims to policies "
                            "ON policy_no, WHERE c.claim_id = ?, and return dict(row).", "DS-POL-40000, M. Joshi", got)
        if got.get("sum_insured") != 90000:
            return r.failed("policy_for_claim", "Return every column of the policy (SELECT p.*), with sum_insured as the number 90000.",
                            90000, got.get("sum_insured"))
        if policy_for_claim(con, "DS-26-99999") is not None:
            return r.failed("policy_for_claim", "An unknown claim has no policy: fetchone() gives None, and so should the function.",
                            None, policy_for_claim(con, "DS-26-99999"))
        sneaky = policy_for_claim(con, "DS-26-99999' OR '1'='1")
        if sneaky is not None:
            return r.failed("policy_for_claim", "A claim id written as DS-26-99999' OR '1'='1 returned a policy: the id was pasted into the "
                            "SQL text, so it became SQL. Pass it as a parameter: execute(\"... WHERE c.claim_id = ?\", (claim_id,)).",
                            None, sneaky)
        r.passed("policy_for_claim", "A parameter is always data, never SQL: the sneaky id found nothing, as it should.")
    r.task("policy_for_claim", check)


def test_lapsed_claims():
    def check():
        from db import connect, lapsed_claims
        got = lapsed_claims(connect())
        want = [("DS-26-10088", "2026-09-08", "2026-09-20"), ("DS-26-10100", "2026-06-14", "2026-08-07"),
                ("DS-26-10120", "2026-08-19", "2026-09-07"), ("DS-26-10210", "2026-06-16", "2026-07-06"),
                ("DS-26-10220", "2026-06-18", "2026-07-20"), ("DS-26-10222", "2026-07-12", "2026-08-24")]
        if not r.same(got, want):
            why = "Six claims arrived after their policy had ended. Return (claim_id, end_date, received_day) tuples, sorted by claim_id."
            if isinstance(got, list) and got and [tuple(x)[:2] for x in got] == [w[:2] for w in want]:
                why = ("The six claims are right. received_day should be the date alone, like \"2026-09-20\", without the time, and each row a "
                       "plain tuple: (claim_id, end_date, received_day).")
            return r.failed("lapsed_claims", why, want, got)
        small = lapsed_claims(small_db())
        want = [("T-2", "2026-09-08", "2026-09-09"), ("T-4", "2026-09-08", "2026-10-01")]
        if not r.same(small, want):
            ids = [tuple(x)[0] for x in small] if isinstance(small, list) else []
            if "T-1" in ids:
                return r.failed("lapsed_claims", "A policy that ends on 2026-09-08 covers that whole day, but your query calls a claim received on "
                                "2026-09-08 at 10:00 lapsed. Compare only the date part of received_at with end_date: as text, "
                                "\"2026-09-08 10:00\" is later than \"2026-09-08\".", want, small)
            if sorted(ids) == ["T-2", "T-4"]:
                return r.failed("lapsed_claims", "The right claims, but not sorted by claim id. Add an ORDER BY to the query.", want, small)
            return r.failed("lapsed_claims", "On a small test database, given to lapsed_claims as con, two claims arrived after their policy "
                            "had ended: one the day after the last day, one three weeks later.", want, small)
        r.passed("lapsed_claims", "Six claims on lapsed policies, found in one query. A human must see these before any money moves.")
    r.task("lapsed_claims", check)
