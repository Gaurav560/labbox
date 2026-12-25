import sqlite3

import r

COLUMNS = ["policy_no", "holder", "vehicle_reg", "vehicle", "start_date", "end_date", "sum_insured", "deductible"]


def noted(con):
    """The connection, and a list that gets every row the database hands over, however the code fetches it."""
    rows = []

    def note(cursor, values):
        rows.append(values)
        return sqlite3.Row(cursor, values)
    con.row_factory = note
    return con, rows


def small_db(last_day="2026-09-08 10:00"):
    """Two policies and four claims around a policy's last day (8 September), stored out of order. T-1 arrives on that day."""
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript("""
        CREATE TABLE policies (policy_no TEXT PRIMARY KEY, holder TEXT, vehicle_reg TEXT, vehicle TEXT, start_date TEXT,
                               end_date TEXT, sum_insured INTEGER, deductible INTEGER);
        CREATE TABLE claims (claim_id TEXT PRIMARY KEY, policy_no TEXT, received_at TEXT, amount_rs INTEGER, status TEXT);
        INSERT INTO policies VALUES ('P-1', 'Holder One', 'MH12AA0001', 'car', '2025-09-09', '2026-09-08', 500000, 2000);
        INSERT INTO policies VALUES ('P-2', 'Holder Two', 'MH12AA0002', 'car', '2026-01-01', '2026-12-31', 500000, 2000);
        INSERT INTO claims VALUES ('T-4', 'P-1', '2026-10-01 09:00', 1000, 'pending');
        INSERT INTO claims VALUES ('T-3', 'P-2', '2026-09-20 11:15', 1000, 'pending');
        INSERT INTO claims VALUES ('T-2', 'P-1', '2026-09-09 00:05', 1000, 'pending');
    """)
    con.execute("INSERT INTO claims VALUES ('T-1', 'P-1', ?, 1000, 'pending')", (last_day,))
    return con


def first_difference(con, got, want):
    """About the first claim that is in the list and should not be there, or that is missing. None when all are the right ones."""
    for claim_id, came, begins, ends in con.execute("SELECT claim_id, received_at, start_date, end_date FROM claims JOIN policies USING (policy_no) ORDER BY claim_id").fetchall():
        about = f"it came on {came[:10]}, and its policy runs from {begins} to {ends}."
        if claim_id in got and claim_id not in want:
            return f"Your list has {claim_id}, and it does not belong there: {about} A claim is lapsed when it came on a day after the last one."
        if claim_id not in got and claim_id in want:
            return f"{claim_id} is missing in your list: {about} All claims that came on a day after the last one belong in it."
    return None


def ids_of(rows):
    return [tuple(x)[0] for x in rows] if isinstance(rows, list) else []


def watched():
    """The database, and a list that gets the SQL text of every query, as the code wrote it."""
    said = []

    class Cursor(sqlite3.Cursor):
        def execute(self, sql, *values):
            said.append(sql)
            return super().execute(sql, *values)

    class Connection(sqlite3.Connection):
        def cursor(self, factory=Cursor):
            return super().cursor(factory)

        def execute(self, sql, *values):
            return self.cursor().execute(sql, *values)
    con = sqlite3.connect("file:data/policies.db?mode=ro", uri=True, factory=Connection)
    con.row_factory = sqlite3.Row
    return con, said


def policy_of(policy_for_claim, con, claim_id):
    """The learner's answer. The two usual slips with the question mark get a message of their own."""
    try:
        return policy_for_claim(con, claim_id)
    except sqlite3.ProgrammingError as e:
        if f"and there are {len(claim_id)} supplied" in str(e):
            raise r.Told(f"SQLite got {len(claim_id)} values for one question mark: each letter of the claim id counts as one. (claim_id) is only a text in round "
                         "brackets. A tuple with a single value needs a comma: (claim_id,).") from e
        if "uses 0, and there are" in str(e):
            raise r.Told("SQLite found no question mark in your query. Inside quotes, '?' is only a text. Write the ? without quotes around it.") from e
        raise


def not_the_policy(got):
    """Why an answer for DS-26-10038 is not the policy as a dict."""
    if got is None:
        return "Your query found nothing. Look at the WHERE part: it is the claim's column claim_id that has to be equal to the id."
    if isinstance(got, sqlite3.Row):
        return "This is a row of the database, and not a dict yet. dict(row) makes one."
    if isinstance(got, (list, tuple)):
        return "One claim has one policy, so give back one dict, not a list or a tuple. fetchone() gives one row, and dict(row) makes a dict out of it."
    if isinstance(got, dict) and "claim_id" in got and "holder" not in got:
        return "These are the columns of the claim. The policy's columns come with SELECT p.*, from the other table."
    return "JOIN claims to policies ON policy_no, WHERE c.claim_id = ?, and return dict(row)."


def test_policy_for_claim():
    def check():
        from db import connect, policy_for_claim
        con = connect()
        got = policy_of(policy_for_claim, con, "DS-26-10038")
        if not isinstance(got, dict) or got.get("policy_no") != "DS-POL-40000" or got.get("holder") != "M. Joshi":
            return r.failed("policy_for_claim", "Claim DS-26-10038 belongs to policy DS-POL-40000 (holder M. Joshi). " + not_the_policy(got), "DS-POL-40000, M. Joshi",
                            repr(dict(got) if isinstance(got, sqlite3.Row) else got)[:300])
        if missing := [c for c in COLUMNS if c not in got]:
            return r.failed("policy_for_claim", f"The right policy, but the dict has no {', '.join(missing)}. Return every column of the policy: SELECT p.*.",
                            ", ".join(COLUMNS), ", ".join(got))
        if more := [c for c in got if c not in COLUMNS]:
            return r.failed("policy_for_claim", f"The right policy, but {', '.join(more)} come from the claim. SELECT * takes the columns of both tables. "
                            "SELECT p.* takes only the policy's.", ", ".join(COLUMNS), ", ".join(got))
        if got.get("sum_insured") != 90000:
            return r.failed("policy_for_claim", "Return the values as the database gives them: sum_insured is the number 90000.",
                            90000, got.get("sum_insured"))
        for claim_id, policy_no in con.execute("SELECT claim_id, policy_no FROM claims ORDER BY claim_id").fetchall():
            other = policy_for_claim(con, claim_id)
            if not isinstance(other, dict) or other.get("policy_no") != policy_no:
                return r.failed("policy_for_claim", f"DS-26-10038 is right, but claim {claim_id} belongs to policy {policy_no}. Does your query say which policy goes with "
                                "which claim (ON p.policy_no = c.policy_no)? Without that, every claim meets every policy, and the first one wins.", policy_no,
                                other.get("policy_no") if isinstance(other, dict) else other)
        if policy_for_claim(con, "DS-26-99999") is not None:
            return r.failed("policy_for_claim", "An unknown claim has no policy: fetchone() gives None, and so should the function.",
                            None, policy_for_claim(con, "DS-26-99999"))
        sneaky = policy_for_claim(con, "DS-26-99999' OR '1'='1")
        if sneaky is not None:
            return r.failed("policy_for_claim", "A claim id written as DS-26-99999' OR '1'='1 returned a policy: the id was pasted into the "
                            "SQL text, so it became SQL. Pass it as a parameter: execute(\"... WHERE c.claim_id = ?\", (claim_id,)).",
                            None, sneaky)
        con, queries = watched()
        policy_for_claim(con, "DS-26-10038")
        if any("DS-26-10038" in sql for sql in queries):
            return r.failed("policy_for_claim", "The answers are right, but the claim id still stands inside your SQL text. Taking quotes out of it stops one attack, and "
                            "not the next one. Pass it as a parameter: a ? in the text, and (claim_id,) behind it.")
        if len(queries) > 1:
            return r.failed("policy_for_claim", f"The answers are right, but your function asks the database {len(queries)} times. Claimdesk will do that for every claim. The task asks "
                            "for one query over both tables: a JOIN.", "1 query", f"{len(queries)} queries")
        r.passed("policy_for_claim", "A parameter is always data, never SQL: the sneaky id found nothing, as it should.")
    r.task("policy_for_claim", check)


def test_lapsed_claims():
    def check():
        from db import connect, lapsed_claims
        con, handed_over = noted(connect())
        got = lapsed_claims(con)
        want = [("DS-26-10088", "2026-09-08", "2026-09-20"), ("DS-26-10100", "2026-06-14", "2026-08-07"),
                ("DS-26-10120", "2026-08-19", "2026-09-07"), ("DS-26-10210", "2026-06-16", "2026-07-06"),
                ("DS-26-10220", "2026-06-18", "2026-07-20"), ("DS-26-10222", "2026-07-12", "2026-08-24")]
        if not r.same(got, want):
            why = "Six claims arrived after their policy had ended. Return (claim_id, end_date, received_day) tuples, sorted by claim_id."
            if isinstance(got, list) and got and not all(isinstance(x, (tuple, list, sqlite3.Row)) and len(x) == 3 for x in got):
                why = "Each claim in the list is a tuple of three texts: (claim_id, end_date, received_day)."
            elif isinstance(got, list):
                why = first_difference(connect(), ids_of(got), ids_of(want)) or why
            if isinstance(got, list) and got and [tuple(x)[:2] for x in got] == [w[:2] for w in want]:
                why = ("The six claims are right. received_day should be the date alone, like \"2026-09-20\", without the time, and each row a "
                       "plain tuple: (claim_id, end_date, received_day).")
            if isinstance(got, list) and sorted(map(str, r.plain(got))) == sorted(map(str, r.plain(want))):
                why = "The right six claims, but not sorted by claim id. Add an ORDER BY to the query."
            return r.failed("lapsed_claims", why, want, got)
        small = lapsed_claims(small_db())
        want = [("T-2", "2026-09-08", "2026-09-09"), ("T-4", "2026-09-08", "2026-10-01")]
        if not r.same(small, want):
            ids = ids_of(small)
            if "T-1" in ids:
                why = ("Compare only the date part of received_at with end_date: as text, \"2026-09-08 10:00\" is later than \"2026-09-08\".")
                if "T-1" in ids_of(lapsed_claims(small_db("2026-09-08"))):  # no time in it, so only >= still takes it
                    why = "Your comparison takes the last day itself too, as >= does. Lapsed means a later day: use >."
                return r.failed("lapsed_claims", "A policy that ends on 2026-09-08 covers that whole day, but your query calls a claim received on "
                                "2026-09-08 at 10:00 lapsed. " + why, want, small)
            if sorted(ids) == ["T-2", "T-4"]:
                return r.failed("lapsed_claims", "The right claims, but not sorted by claim id. Add an ORDER BY to the query.", want, small)
            return r.failed("lapsed_claims", "On a small test database, given to lapsed_claims as con, two claims arrived after their policy "
                            "had ended: one the day after the last day, one three weeks later.", want, small)
        if len(handed_over) >= 240:
            return r.failed("lapsed_claims", f"The six claims are right, but the database handed over {len(handed_over)} rows, and your Python code picked the six. With "
                            "several hundred thousand policies that is slow. Let the database compare: with the comparison in WHERE, only these claims "
                            "come back.", "6 rows from the database", f"{len(handed_over)} rows")
        r.passed("lapsed_claims", "Six claims on lapsed policies, and the database did the comparing. A human must see these before any money moves.")
    r.task("lapsed_claims", check)
