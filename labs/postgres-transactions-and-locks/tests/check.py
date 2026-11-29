"""Live checks for "Postgres on call" (Gridpay). Each check looks at the learner's real database (and, from chapter 16,
the Postgres they run in their own machine). Anything a check tries on the learner's data runs in a transaction it
rolls back; a learner's query file runs read-only. One @@RESULT line per task."""
import json
import os
import time
from pathlib import Path

import psycopg
from psycopg import errors

W = Path("/check/workspace")
CHAPTER = os.environ.get("LABBOX_CHAPTER", "")
TASKS = {t for t in os.environ.get("LABBOX_TASKS", "").split(",") if t}
PG = dict(host="db", user="postgres", password="labpass", connect_timeout=5)


class Fail(Exception):
    def __init__(self, message, expected=None, actual=None):
        super().__init__(message)
        self.expected, self.actual = expected, actual


def fail(message, expected=None, actual=None):
    raise Fail(message, expected, actual)


def report(task, passed, message, expected=None, actual=None):
    r = {"task": task, "passed": passed, "message": message}
    if expected is not None:
        r["expected"], r["actual"] = str(expected)[:200], str(actual)[:200]
    print("@@RESULT " + json.dumps(r), flush=True)


def connect(dbname="gridpay", **kw):
    try:
        return psycopg.connect(**{**PG, **kw}, dbname=dbname, autocommit=True, application_name="labbox-check")
    except psycopg.OperationalError as e:
        fail(f"Could not connect to the database ({str(e).splitlines()[0]}). Wait a few seconds and press Check again.")


def rows(sql, params=None, dbname="gridpay"):
    with connect(dbname) as c:
        return c.execute(sql, params).fetchall()


def one(sql, params=None, dbname="gridpay"):
    r = rows(sql, params, dbname)
    return r[0][0] if r else None


class Rollback(Exception):
    pass


def trial(fn, dbname="gridpay"):
    """Runs fn(conn) in a transaction that is always rolled back; returns what fn returns."""
    out = None
    with connect(dbname) as c:
        try:
            with c.transaction():
                c.execute("SET LOCAL lock_timeout = '2s'")
                c.execute("SET LOCAL statement_timeout = '10s'")
                out = fn(c)
                raise Rollback
        except Rollback:
            pass
    return out


def learner_file(rel):
    p = W / rel
    if not p.is_file():
        fail(f"{rel} is missing. Open the chapter's folder; Reset lab brings the file back.")
    return p


def run_sql_file(rel, dbname="gridpay"):
    """Runs the SQL of a learner's .sql file, read-only, and returns the rows of its last result as lists of texts.
    The SQL goes to the server through psycopg: psql's own backslash commands are refused, so nothing in the file
    runs in this checker."""
    p = learner_file(rel)
    text = p.read_text(errors="replace")
    if any(line.lstrip().startswith("\\") for line in text.splitlines()):
        fail(f"{rel} has a psql command (a line starting with a backslash). Keep only SQL in this file.")
    if not text.strip() or all(not line.strip() or line.lstrip().startswith("--") for line in text.splitlines()):
        return []
    with connect(dbname) as c:
        try:
            with c.transaction():
                c.execute("SET TRANSACTION READ ONLY")
                c.execute("SET LOCAL statement_timeout = '20s'")
                cur = c.execute(text)
                result = []
                while True:
                    if cur.description is not None:
                        result = [["" if v is None else str(v) for v in row] for row in cur.fetchall()]
                    if not cur.nextset():
                        break
                raise Rollback
        except Rollback:
            return result
        except errors.ReadOnlySqlTransaction:
            fail(f"{rel} tried to change something; this file should only read.")
        except psycopg.Error as e:
            fail(f"{rel} stops with an error: {str(e).splitlines()[0]}. Run it yourself with psql -f and read the message.")


CHECKS = {}
PASS = {}


def chapter(chapter_id, **tasks):
    CHECKS[chapter_id] = tasks


# ---------- chapter 1: your first night on call ----------

def find_sessions():
    for _ in range(10):  # a job that lost its connection reconnects after 3 seconds
        found = rows("""SELECT state, backend_start, query FROM pg_stat_activity
                        WHERE datname = 'gridpay' AND application_name = 'statement-export'""")
        if found:
            break
        time.sleep(0.5)
    if not found:
        fail("The statement export has no session at all right now. Wait a few seconds and press Check again.")
    state, started, query = found[0]
    first = one("SELECT min(backend_start) FROM pg_stat_activity WHERE application_name IN ('recharge-api', 'meter-feed')")
    restarted = first is not None and (started - first).total_seconds() > 2
    if state == "active" and restarted:
        fail("The export is running again from the start: its whole session was ended (pg_terminate_backend), and this "
             "job reconnects after a lost connection. Stop only its query, with pg_cancel_backend.",
             "the export idle after a cancel", "active again, on a new connection")
    if state == "active":
        fail("The statement export's query is still running. Find its pid in pg_stat_activity and cancel that query.",
             "state idle", "state active")
    if state != "idle":
        fail("The export session should be idle after its query was cancelled.", "idle", state)


def size_report():
    got = run_sql_file("01-on-call/sizes.sql")
    want = rows("""SELECT relname, pg_size_pretty(pg_total_relation_size(oid)) FROM pg_class
                   WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace
                   ORDER BY pg_total_relation_size(oid) DESC""")
    names = [r[0] for r in got]
    if not got:
        fail("sizes.sql printed no rows yet. Write the query below the TODO.")
    if sorted(names) != sorted(w[0] for w in want):
        fail("Each row should start with a table's name, one row per table of Gridpay.",
             ", ".join(sorted(w[0] for w in want)), ", ".join(names))
    if names != [w[0] for w in want]:
        hint = ""
        if any(len(r) > 1 and r[-1].endswith(("kB", "MB", "bytes")) for r in got):
            hint = (" If you ordered by the pg_size_pretty column, Postgres sorted the text ('6040 kB' comes before "
                    "'18 MB'); order by pg_total_relation_size(...) itself, the number.")
        fail("The biggest table should come first." + hint, ", ".join(w[0] for w in want), ", ".join(names))
    for r, (name, total) in zip(got, want):
        if total not in r:
            fail(f"The row for {name} should show its total size (table and indexes): {total}.", total, " | ".join(r))
    if any(len(r) != 4 for r in got):
        fail("Four columns, please: table_name, table_size, indexes_size, total_size.", 4, len(got[0]))


PASS["find_sessions"] = "The runaway export's query is cancelled and its session kept: the gentle tool first."
PASS["size_report"] = "A size report, biggest first, with the table, its indexes and the total."
chapter("on-call", find_sessions=find_sessions, size_report=size_report)


# ---------- run ----------

def main():
    chapters = [CHAPTER] if CHAPTER else list(CHECKS)
    for ch in chapters:
        for task, fn in CHECKS.get(ch, {}).items():
            if TASKS and task not in TASKS:
                continue
            try:
                fn()
                report(task, True, PASS.get(task, "ok"))
            except Fail as e:
                report(task, False, "Not yet: " + str(e), e.expected, e.actual)
            except Exception as e:  # a bug in the check itself, or something the learner broke badly
                report(task, False, f"The check could not finish: {type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}")


main()
