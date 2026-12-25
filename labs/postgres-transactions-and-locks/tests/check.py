"""Live checks for "Postgres on call" (Gridpay). Each check looks at the learner's real database (and, from chapter 16,
the Postgres they run in their own machine). Anything a check tries on the learner's data runs in a transaction it
rolls back; a learner's query file runs read-only. One @@RESULT line per task."""
import json
import os
import re
import threading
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
        fail(f"{rel} is missing. Was it renamed or deleted? Create it again under that name and write your statements in it.")
    return p


# psql commands that change only what the learner sees (\timing on at the top, \x, a heading with \echo): the answer is the
# same without them, so Check leaves these lines out.
DISPLAY = re.compile(r"\s*\\(timing|x|a|t|pset|echo|qecho)(\s[^;]*)?")


def sql_text(rel):
    return "\n".join("" if DISPLAY.fullmatch(line) else line
                     for line in learner_file(rel).read_text(errors="replace").splitlines())


def run_sql_file(rel, dbname="gridpay"):
    """Runs the SQL of a learner's .sql file, read-only, and returns the rows of its last result as lists of texts.
    The SQL goes to the server through psycopg: psql's own backslash commands are refused (all but the display ones), so
    nothing in the file runs in this checker."""
    text = sql_text(rel)
    if any(line.lstrip().startswith("\\") for line in text.splitlines()):
        fail(f"{rel} has a psql command (a line starting with a backslash). Keep only SQL in this file.")
    if not text.strip() or all(not line.strip() or line.lstrip().startswith("--") for line in text.splitlines()):
        return []
    # Read-only and the time limit come with the connection, not from a SET: a file that lists settings (chapter 4) must see
    # here what it shows in the learner's own psql.
    with connect(dbname, options="-c default_transaction_read_only=on -c statement_timeout=20s") as c:
        try:
            with c.transaction():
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


# Coming back to a chapter runs its setup again (setup_scope: lab); Reset lab would delete the learner's files too.
AGAIN = ("To start this chapter over, open another chapter and come back to this one: that rebuilds the database and keeps "
         "your files.")
CHECKS = {}
PASS = {}


def _loaded(rel, name):
    """Is the function in the database the one in the learner's file? psql -f has to run again after every change."""
    found = re.findall(r"FUNCTION\s+(?:public\.)?" + name + r"\s*\(.*?\bAS\s+(\$\w*\$)(.*?)\1",
                       learner_file(rel).read_text(errors="replace"), re.I | re.S)
    have = one("SELECT prosrc FROM pg_proc WHERE proname = %s ORDER BY oid DESC LIMIT 1", (name,))
    code = lambda body: re.sub(r"--[^\n]*", "", body).split()  # a changed comment changes nothing
    return not found or have is None or code(found[-1][1]) == code(have)


def in_function(rel, name, fn):
    """A task whose answer is a function: when it fails and the file is newer than what the database runs, say so."""
    def check():
        try:
            fn()
        except Fail:
            if _loaded(rel, name):
                raise
            fail(f"The database still runs an older {name}() than the one in {rel}. Load your file with "
                 f"psql -f {Path(rel).name}, then press Check again.", f"the {name}() of your file", "an older one")
    return check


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
    left = dict(rows("""SELECT application_name, count(*) FROM pg_stat_activity WHERE datname = 'gridpay'
                        AND application_name IN ('recharge-api', 'meter-feed') GROUP BY 1"""))
    if left.get("recharge-api", 0) < 6 or left.get("meter-feed", 0) < 2:
        fail("The export is quiet, but sessions of the recharge API or the meter feed were ended as well, and they had done "
             "nothing wrong. " + AGAIN, "6 recharge-api, 2 meter-feed",
             f"{left.get('recharge-api', 0)} recharge-api, {left.get('meter-feed', 0)} meter-feed")


def size_report():
    got = run_sql_file("01-on-call/sizes.sql")
    want = rows("""SELECT relname, pg_size_pretty(pg_total_relation_size(oid)), pg_size_pretty(pg_relation_size(oid)),
                          pg_size_pretty(pg_indexes_size(oid)) FROM pg_class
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
            hint = (" If you ordered by the pg_size_pretty column, Postgres compared text: '6040 kB' counts as bigger than "
                    "'18 MB', because 6 is higher than 1. Order by pg_total_relation_size(...) itself, the number.")
        fail("The biggest table should come first." + hint, ", ".join(w[0] for w in want), ", ".join(names))
    for r, (name, total, _, _) in zip(got, want):
        if total not in r:
            fail(f"The row for {name} should show its total size (table and indexes): {total}.", total, " | ".join(r))
    if any(len(r) != 4 for r in got):
        fail("Four columns, please: table_name, table_size, indexes_size, total_size.", 4, len(got[0]))
    for r, (name, _, table, indexes) in zip(got, want):
        for column, size, function in (("table_size", table, "pg_relation_size"), ("indexes_size", indexes, "pg_indexes_size")):
            if size not in r:
                fail(f"The totals are right, but {column} for {name} should be {size}: {function}(...) measures it.", size,
                     " | ".join(r))


PASS["find_sessions"] = "The runaway export's query is cancelled and its session kept: the gentle tool first."
PASS["size_report"] = "A size report, biggest first, with the table, its indexes and the total."
chapter("on-call", find_sessions=find_sessions, size_report=size_report)


# ---------- chapter 2: inside a table ----------

def page_count():
    got = run_sql_file("02-inside-a-table/pages.sql")
    if not got:
        fail("pages.sql printed no rows yet. Write the query below the TODO.")
    by = {r[0]: r for r in got}
    for table in ("recharges", "meters"):
        if table not in by:
            fail(f"One row should start with {table}.", "recharges and meters", ", ".join(by) or "nothing")
        r = by[table]
        if len(r) != 4:
            fail("Four columns, please: table_name, pages, rows, rows_per_page.", 4, len(r))
        pages, count = rows(f"SELECT pg_relation_size('{table}') / 8192, count(*) FROM {table}")[0]
        est = rows("SELECT relpages, reltuples::bigint FROM pg_class WHERE relname = %s", (table,))[0]
        try:
            g_pages, g_rows, g_per = int(float(r[1])), int(float(r[2])), float(r[3])
        except ValueError:
            fail(f"The {table} row should hold numbers.", "numbers", " | ".join(r))
        if (g_pages, g_rows) == tuple(est) and (g_pages, g_rows) != (pages, count):
            fail(f"For {table} these are pg_class's relpages and reltuples: estimates from the last VACUUM or ANALYZE, "
                 "and recharges has had 5,000 rows since. Measure: pg_relation_size(...) / 8192 and count(*).",
                 f"{pages} pages, {count} rows", f"{g_pages} pages, {g_rows} rows")
        if g_pages != pages:
            fail(f"{table} fills {pages} pages of 8192 bytes right now.", pages, g_pages)
        if g_rows != count:
            fail(f"{table} has {count} rows right now.", count, g_rows)
        want = round(count / pages, 1)
        if abs(g_per - want) > 0.05:
            fail(f"rows_per_page for {table} is rows / pages, rounded to one decimal.", want, r[3])


def toast_size():
    cols = [r[0] for r in rows("""SELECT attname FROM pg_attribute WHERE attrelid = 'meters'::regclass
                                  AND attnum > 0 AND NOT attisdropped""")]
    if one("SELECT count(*) FROM meters") != 50000:
        fail("meters should still have its 50,000 rows: only the reports go.", 50000, one("SELECT count(*) FROM meters"))
    if "diagnostics" in cols:
        fail("meters still has its diagnostics column.", "no diagnostics column", "diagnostics is there")
    total = one("SELECT pg_total_relation_size('meters')")
    toast = one("SELECT pg_relation_size(reltoastrelid) FROM pg_class WHERE relname = 'meters'")
    if toast > 1024 * 1024 or total > 10 * 1024 * 1024:
        what = ("its reports still fill the disk: dropping a column only marks it dropped, and plain VACUUM keeps the space."
                if toast > 1024 * 1024 else
                "the main file is twice as big as it must be: an UPDATE of every row left the old versions behind, and plain "
                "VACUUM keeps their space.")
        fail(f"The column is gone, but {what} REPACK writes a fresh copy of meters without them (older name: VACUUM FULL).",
             "about 6 MB in total", f"{total // 1024} kB in total, {toast // 1024} kB of TOAST")
    sql = re.sub(r"--[^\n]*", "", learner_file("02-inside-a-table/reclaim.sql").read_text(errors="replace"))
    if not re.search(r"pg_\w*_size\s*\(", sql, re.I):
        fail("The space is back. Now let reclaim.sql prove it: at its end, print the size of the main file, of its TOAST table, "
             "and the total.", "three sizes at the end of reclaim.sql", "no size function in the file")


PASS["page_count"] = "Pages and rows measured now, not estimated: about 117 recharges fit on one 8 kB page."
PASS["toast_size"] = "The reports are gone and their 20 MB of TOAST is back on the disk."
chapter("inside-a-table", page_count=page_count, toast_size=toast_size)


# ---------- chapter 3: never lose a recharge ----------

def wal_bytes():
    got = run_sql_file("03-wal/wal.sql")
    if not got:
        fail("wal.sql printed no rows yet. Write the query below the TODO.")
    want = rows("""SELECT userid::regrole::text, calls::text, pg_size_pretty(wal_bytes), wal_bytes / calls, left(query, 60)
                   FROM pg_stat_statements ORDER BY wal_bytes DESC LIMIT 3""")
    if len(got) != 3:
        fail("Three rows: the three statements that wrote the most WAL (LIMIT 3).", 3, len(got))
    if any(len(r) != 5 for r in got):
        fail("Five columns, please: role, calls, wal, wal_per_call, query.", 5, len(got[0]))
    if [r[1] for r in got] == [w[1] for w in want] and [r[0] for r in got] != [w[0] for w in want]:
        fail("The right three statements, in the right order. The role column should hold the name of each role, and userid is "
             "its number: userid::regrole turns one into the other.", ", ".join(w[0] for w in want),
             ", ".join(r[0] or "nothing" for r in got))
    if [r[0] for r in got] != [w[0] for w in want] or [r[1] for r in got] != [w[1] for w in want]:
        fail("Order the statements by wal_bytes, the most first (the number, not the readable text).",
             ", ".join(f"{w[0]} ({w[1]} calls)" for w in want), ", ".join(f"{r[0]} ({r[1]} calls)" for r in got))
    for r, w in zip(got, want):
        if r[2] != w[2]:
            fail("The wal column should be pg_size_pretty(wal_bytes).", w[2], r[2])
        if not re.fullmatch(r"\d+", r[3]) or abs(int(r[3]) - w[3]) > 1:
            fail(f"wal_per_call for {w[0]} should be wal_bytes / calls, as a whole number.", round(w[3]), r[3] or "nothing")
        if r[4] != w[4]:
            fail("The query column should hold the first 60 characters of the statement: left(query, 60).", w[4],
                 r[4] or "nothing")


def _setting_as(role):
    with psycopg.connect(host="db", user=role, password="labpass", dbname="gridpay", connect_timeout=5,
                         application_name="labbox-check") as c:
        return c.execute("SHOW synchronous_commit").fetchone()[0]


def commit_setting():
    db_level = rows("""SELECT unnest(s.setconfig) FROM pg_db_role_setting s JOIN pg_database d ON d.oid = s.setdatabase
                       WHERE d.datname = 'gridpay' AND s.setrole = 0""")
    still_off = any(r[0] == "synchronous_commit=off" for r in db_level)
    api = _setting_as("recharge_api")
    if still_off:
        system = one("SELECT setting FROM pg_settings WHERE name = 'synchronous_commit' AND source = 'database'")
        auto = one("SELECT count(*) FROM pg_file_settings WHERE name = 'synchronous_commit' AND applied")
        hint = (" ALTER SYSTEM changes the server's default, but a setting on the database wins over it."
                if auto else "")
        fail("The gridpay database still sets synchronous_commit = off for everyone." + hint,
             "recharge_api: on", f"recharge_api: {api}")
    if api != "on" or _setting_as("billing") != "on":
        fail("Recharges and billing move money: their sessions must commit with synchronous_commit = on.",
             "on", f"recharge_api: {api}, billing: {_setting_as('billing')}")
    feed = _setting_as("meter_feed")
    if feed != "off":
        fail("The meter feed may keep its speed: set synchronous_commit = off on its role (ALTER ROLE meter_feed ...).",
             "meter_feed: off", f"meter_feed: {feed}")


PASS["wal_bytes"] = "You found who writes the WAL: one UPDATE of 50,000 wallets wrote more than everything else together."
PASS["commit_setting"] = "Recharges and billing are durable again; only the meter feed trades safety for speed, on purpose."
chapter("wal", wal_bytes=wal_bytes, commit_setting=commit_setting)


# ---------- chapter 4: configuration that matters ----------

STATEMENT = """SELECT m.serial, r.created_at, r.amount_paise,
       sum(r.amount_paise) OVER (PARTITION BY r.meter_id ORDER BY r.created_at) AS running_total
FROM recharges r JOIN meters m ON m.id = r.meter_id
WHERE r.created_at >= '2026-11-01' AND r.created_at < '2026-12-01' AND r.status = 'success'
ORDER BY m.serial, r.created_at"""


def plan_nodes(plan):
    yield plan
    for child in plan.get("Plans", []):
        yield from plan_nodes(child)


def work_mem_fix():
    with psycopg.connect(host="db", user="postgres", password="labpass", dbname="gridpay", connect_timeout=5,
                         application_name="labbox-check") as c:
        everyone = int(c.execute("SELECT setting FROM pg_settings WHERE name = 'work_mem'").fetchone()[0])
    if everyone != 4096:
        fail("work_mem changed for every session, not just reports. It is per sort, per connection: with 100 "
             "connections, a big value everywhere can run the server out of memory. Put it back and set it on the role.",
             "4MB for everyone else", f"{everyone} kB")
    if one("SELECT count(*) FROM pg_file_settings WHERE name = 'work_mem' AND sourcefile LIKE '%auto.conf'"):
        fail("ALTER SYSTEM wrote work_mem into postgresql.auto.conf, but this server is started with -c work_mem=4MB "
             "on its command line, which wins (pg_settings says source: command line). And for every session it "
             "would be risky anyway. Undo it with ALTER SYSTEM RESET work_mem, and set it on the reports role.",
             "work_mem on the reports role", "ALTER SYSTEM")
    with psycopg.connect(host="db", user="reports", password="labpass", dbname="gridpay", connect_timeout=5,
                         application_name="labbox-check") as c:
        mine = int(c.execute("SELECT setting FROM pg_settings WHERE name = 'work_mem'").fetchone()[0])
        if mine > 256 * 1024:
            fail("That is more than a quarter of the server's 1 GB, for one sort. Give reports what the plan needs, with some room.",
                 "16MB to 256MB", f"{mine // 1024} MB")
        plan = c.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + STATEMENT).fetchone()[0][0]["Plan"]
    spills = [n.get("Sort Method") for n in plan_nodes(plan) if n.get("Sort Method", "").startswith("external")]
    if spills and mine == 4096 and re.search(r"^\s*SET\s+(SESSION\s+|LOCAL\s+)?work_mem\b",
                                             learner_file("04-configuration/memory.sql").read_text(errors="replace"), re.I | re.M):
        fail("memory.sql says SET work_mem, and that lasts only for the psql that runs the file. A new session of reports "
             "still starts with 4 MB. The setting must belong to the role (chapter 3 did that for meter_feed).",
             "work_mem on the reports role", "SET for one session")
    if spills:
        fail(f"For the reports role the statement still sorts on disk ({len(spills)} sort(s): external merge).",
             "quicksort in memory", f"work_mem {mine // 1024} MB for reports")


def setting_source():
    got = run_sql_file("04-configuration/settings.sql")
    if not got:
        fail("settings.sql printed no rows yet. Write the query below the TODO.")
    want = rows("""SELECT name, source FROM pg_settings WHERE source NOT IN ('default', 'client', 'session', 'override')
                   ORDER BY source, name""")
    if any(len(r) != 4 for r in got):
        fail("Four columns, please: name, setting, unit, source.", 4, len(got[0]))
    names = [r[0] for r in got]
    extra = set(names) - {w[0] for w in want}
    if extra:
        fail("Leave out the settings your own connection made (sources client, session, override) and the defaults.",
             "only settings made by the server's files, its command line, a database or a role", ", ".join(sorted(extra)))
    missing = [w[0] for w in want if w[0] not in names]
    if missing:
        fail("Some changed settings are missing.", ", ".join(missing[:6]), f"{len(names)} rows")
    if [(r[0], r[3]) for r in got] != [tuple(w) for w in want]:
        fail("Order by source, then by name, and keep source as the last column.", f"{want[0][0]} first", names[0])


PASS["work_mem_fix"] = "The statement sorts in memory for reports, and everyone else keeps the safe 4 MB."
PASS["setting_source"] = "You can list everything changed on a server and say where each change was made."
chapter("configuration", work_mem_fix=work_mem_fix, setting_source=setting_source)


# ---------- chapter 5: the slow recharge page (task add_index comes from the old slow-checkout lab) ----------

HISTORY = """SELECT id, amount_paise, channel, status, created_at FROM recharges
             WHERE meter_id = %s ORDER BY created_at DESC LIMIT 20"""


def metric(name, value, target, better):
    print("@@METRIC " + json.dumps({"name": name, "value": value, "target": target, "better": better}), flush=True)


def add_index():
    count = one("SELECT count(*) FROM recharges")
    if count < 990_000:
        fail(f"Only {count} recharges are left. Make the page fast without deleting data. (" + AGAIN + ")", ">= 1000000 recharges", count)
    broken = rows("""SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
                     WHERE i.indrelid = 'recharges'::regclass AND NOT i.indisvalid""")
    if broken:
        fail(f"The index {broken[0][0]} is marked invalid: a CREATE INDEX CONCURRENTLY did not finish. Drop it "
             "(DROP INDEX CONCURRENTLY ...) and build it again.", "a valid index", "invalid")
    worst, seq = 0.0, False
    with connect() as c:
        for meter in (4242, 7, 31337):
            for _ in range(2):  # the first run warms the cache; keep the second
                plan = c.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + HISTORY, (meter,)).fetchone()[0][0]
            worst = max(worst, plan["Execution Time"])
            seq |= any(n["Node Type"] == "Seq Scan" and n.get("Relation Name") == "recharges" for n in plan_nodes(plan["Plan"]))
    metric("history_ms", round(worst, 2), 5.0, "lower")
    if seq:
        inside = re.search(r"^\s*(begin|start\s+transaction)\b", sql_text("05-slow-recharge/index.sql"), re.I | re.M)
        fail("The history page still reads the whole recharges table (Seq Scan) for one meter." + (
             " index.sql puts its statement between BEGIN and COMMIT, and CREATE INDEX CONCURRENTLY refuses to run there: take "
             "both out and run the file again." if inside else ""), "an index scan", f"Seq Scan, {worst:.1f} ms")
    if worst > 5.0:
        fail(f"It uses an index now, but the page takes {worst:.1f} ms.", "< 5 ms", f"{worst:.1f} ms")
    history_index()


def history_index():
    """The index behind the History page (chapters 5 and 20): it must keep a meter's recharges in the page's order, and
    it must have been built without blocking. A plain CREATE INDEX writes all its catalog rows in one transaction;
    CONCURRENTLY marks the index valid in a later one, so the rows carry different transaction ids. indoption says how the
    second column is sorted: 0 (ASC, NULLS LAST) read backwards and 3 (DESC, NULLS FIRST) give the page's order."""
    found = rows("""SELECT c.relname, i.xmin::text <> a.xmin::text, i.indoption[1] IN (0, 3) FROM pg_index i
                    JOIN pg_class c ON c.oid = i.indexrelid
                    JOIN pg_attribute a ON a.attrelid = i.indexrelid AND a.attnum = 1
                    WHERE i.indrelid = 'recharges'::regclass AND i.indisvalid AND i.indpred IS NULL AND i.indnkeyatts >= 2
                      AND pg_get_indexdef(i.indexrelid, 1, true) = 'meter_id'
                      AND pg_get_indexdef(i.indexrelid, 2, true) = 'created_at'""")
    if not found:
        fail("Fast, but the plan still has a Sort: your index finds the meter's recharges and keeps them in no order, so "
             "every page sorts them again. One index can do both jobs: find the meter, and hold its recharges by time.",
             "an index that needs no Sort", "Sort in the plan")
    fits = [f for f in found if f[2]]
    if not fits:
        fail(f"{found[0][0]} has the right columns, and the plan still has a Sort. The page asks for ORDER BY created_at DESC, and "
             "for Postgres that means DESC NULLS FIRST. An index with the NULLs at the other end is another order, even when no "
             "time is NULL. Build it again without any word about NULLS.", "an index that needs no Sort", "Sort in the plan")
    if not any(online for _, online, _ in fits):
        fail(f"{fits[0][0]} is the right index, but it was built with a plain CREATE INDEX, and while that runs no "
             "recharge can be stored. Drop it (DROP INDEX) and build it again the way a live server needs.",
             "built with CONCURRENTLY", "built with a plain CREATE INDEX")


def _single_statement(rel):
    text = re.sub(r"--[^\n]*", "", sql_text(rel))  # without its comments
    text = text.strip().rstrip(";").strip()
    if not text:
        fail(f"{rel} has no query.")
    if ";" in text:
        fail(f"Keep one query in {rel}.")
    return text


def _asks_for_order(rel, column):
    """Without ORDER BY the rows may still come in the right order, because of the plan that Postgres happens to choose."""
    if not re.search(r"\border\s+by\b", re.sub(r"--[^\n]*", "", sql_text(rel)), re.I):
        fail("The rows are right and in the right order, but only by luck: the order comes from the plan that Postgres chose this "
             f"time, and nothing in your query asks for it. Another plan gives another order. End the query with ORDER BY {column}.",
             f"ORDER BY {column}", "no ORDER BY")


def _no_explain(rel):
    """A learner looks at a plan by putting EXPLAIN in front of the query, and forgets to take it off again."""
    if re.match(r"explain\b", _single_statement(rel), re.I):
        name = rel.rsplit("/", 1)[-1]
        fail(f"{rel} starts with EXPLAIN, so it prints a plan instead of the answer. Take EXPLAIN out of the file again. "
             f"(This shows the plan and leaves the file as it is: (echo EXPLAIN ANALYZE; cat {name}) | psql)",
             "the query", "EXPLAIN ...")


def plan_read():
    _no_explain("05-slow-recharge/daily.sql")
    got = run_sql_file("05-slow-recharge/daily.sql")
    want = rows("""SELECT count(*), sum(amount_paise) / 100 FROM recharges WHERE status = 'success'
                   AND created_at >= '2026-11-27 00:00+05:30' AND created_at < '2026-11-28 00:00+05:30'""")[0]
    if not got or [str(v) for v in got[0][:2]] != [str(v) for v in want]:
        actual = " | ".join(got[0]) if got else "no rows"
        hint = ""
        utc = rows("""SELECT count(*), sum(amount_paise) / 100 FROM recharges WHERE status = 'success'
                      AND created_at >= '2026-11-27' AND created_at < '2026-11-28'""")[0]
        if got and [str(v) for v in got[0][:2]] == [str(v) for v in utc]:
            hint = (" That is 27 November in UTC, the server's time zone: from 05:30 to 05:30 India time. Write the "
                    "limits with their offset, such as '2026-11-27 00:00+05:30'.")
        every = rows("""SELECT count(*), sum(amount_paise) / 100 FROM recharges
                        WHERE created_at >= '2026-11-27 00:00+05:30' AND created_at < '2026-11-28 00:00+05:30'""")[0]
        if got and [str(v) for v in got[0][:2]] == [str(v) for v in every]:
            hint = (" The day is right, but the failed and the refunded recharges are in the report now: status = 'success' has to "
                    "stay in the WHERE.")
        fail("The answer changed: yesterday in India time had other totals." + hint, f"{want[0]} | {want[1]}", actual)
    with connect() as c:
        plan = c.execute("EXPLAIN (FORMAT JSON) " + _single_statement("05-slow-recharge/daily.sql")).fetchone()[0][0]["Plan"]
    if any(n["Node Type"] == "Seq Scan" and n.get("Relation Name") == "recharges" for n in plan_nodes(plan)):
        fail("Same answer, but the plan still reads every recharge (Seq Scan). An index on created_at cannot help when "
             "the WHERE puts created_at inside a function or a cast; compare created_at itself with a range.",
             "Index Scan using recharges_created_at_idx", "Seq Scan on recharges")
    if not re.search(r"\bcreated_at >=? ", " ".join(n.get("Index Cond", "") for n in plan_nodes(plan))):
        fail("Fast, and the same answer, but the WHERE still computes a value from created_at: an index of your own on that "
             "expression answers it. Such an index is a tool of chapter 7. This task is about the WHERE: compare created_at itself "
             "with a range, and the index that is there already is enough.",
             "Index Scan using recharges_created_at_idx", ", ".join(sorted(_used_indexes({"Plan": plan}))) or "no index")


PASS["add_index"] = "The history page reads a few index pages instead of the whole table: under a millisecond."
PASS["plan_read"] = "The morning report uses the index now, with the same totals: a range on the column, not a function of it."
chapter("01-slow-checkout", add_index=add_index, plan_read=plan_read)


# ---------- chapter 6: reading plans ----------

def fix_estimate():
    # 20 of the 200 feeders, 41 among them (feeders 1 to 10 belong to substation 1, and so on). One feeder alone would be a matter
    # of luck: statistics with a list of common pairs (mcv) are right for the 100 pairs in the list, and wrong for the other 100.
    expects = {}
    with connect() as c:
        for feeder in range(1, 201, 10):
            plan = c.execute("EXPLAIN (FORMAT JSON) SELECT * FROM meters WHERE substation_id = %d AND feeder_id = %d"
                             % (1 + (feeder - 1) // 10, feeder)).fetchone()[0][0]["Plan"]
            expects[feeder] = plan["Plan Rows"]
    est, wrong = expects[41], [f for f, n in expects.items() if not 125 <= n <= 500]
    stats = rows("""SELECT s.stxname, d.stxdndistinct IS NOT NULL OR d.stxddependencies IS NOT NULL OR d.stxdmcv IS NOT NULL,
                           (SELECT array_agg(a.attname::text ORDER BY a.attnum) FROM pg_attribute a
                            WHERE a.attrelid = s.stxrelid AND a.attnum = ANY (s.stxkeys)),
                           d.stxddependencies IS NOT NULL OR d.stxdmcv IS NOT NULL, d.stxdmcv IS NOT NULL
                    FROM pg_statistic_ext s LEFT JOIN pg_statistic_ext_data d ON d.stxoid = s.oid
                    WHERE s.stxrelid = 'meters'::regclass ORDER BY s.oid DESC""")
    if wrong:
        pair = [s for s in stats if {"feeder_id", "substation_id"} <= set(s[2] or [])]
        if pair and not any(s[1] for s in pair):
            fail(f"The statistics object {pair[0][0]} exists but is still empty: extended statistics are filled by "
                 "ANALYZE, like the ordinary ones.", "about 250 rows", f"rows={est}")
        with_list = [s for s in pair if s[4]]
        if with_list:
            example = 41 if 41 in wrong else wrong[0]
            fail(f"The planner is right about some feeders and not about others: for feeder {example} it still expects "
                 f"{expects[example]} meters. {with_list[0][0]} also holds the kind mcv, a list of the most common pairs (without a word in "
                 "brackets Postgres builds every kind). The planner asks that list first, and it has room for 100 pairs, while there "
                 "are 200 feeders. Drop it (DROP STATISTICS) and create it with (dependencies) alone.",
                 "about 250 rows for every feeder", f"rows={expects[example]} for {len(wrong)} of the 20 feeders that Check tried")
        if pair and not any(s[3] for s in pair):
            fail(f"The statistics object {pair[0][0]} is on the right two columns and is filled, but its kind does not help here: "
                 "ndistinct counts the different combinations, for GROUP BY. For two conditions in a WHERE the planner needs to "
                 "know that a feeder tells you its substation: dependencies. Drop it (DROP STATISTICS) and create it with that kind.",
                 "about 250 rows", f"rows={est}")
        if stats and not pair:
            fail(f"The statistics object {stats[0][0]} is on {', '.join(stats[0][2] or ['an expression'])}. The query in outage.sql "
                 "filters by the substation and the feeder together, so the statistics must be on those two columns.",
                 "statistics on substation_id, feeder_id", ", ".join(stats[0][2] or ["an expression"]))
        fail("The planner still multiplies the two conditions as if they were unrelated.", "about 250 rows", f"rows={est}")


def join_plan():
    rel = "06-reading-plans/last_recharge.sql"
    _no_explain(rel)
    got = run_sql_file(rel)
    want = rows("""SELECT m.serial, c.name, c.phone, max(r.created_at) FROM meters m JOIN consumers c ON c.id = m.consumer_id
                   LEFT JOIN recharges r ON r.meter_id = m.id WHERE m.substation_id = 5 AND m.feeder_id = 41
                   GROUP BY m.serial, c.name, c.phone ORDER BY m.serial""")
    want = [["" if v is None else str(v) for v in w] for w in want]
    if [r[:4] for r in got] != want:
        if len(got) < len(want):
            fail("Some meters are missing. A meter with no recharge must stay: LEFT JOIN, not JOIN.", len(want), len(got))
        fail("The rows changed: same meters, names, phones and last recharge, ordered by serial.",
             " | ".join(want[0]), " | ".join(got[0]) if got else "no rows")
    if any(len(r) != 4 for r in got):
        fail("Right rows, with more columns than the list has: serial, name, phone, last_recharge.", 4, len(got[0]))
    with connect() as c:
        c.execute("SET statement_timeout = '30s'")
        plan = c.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + _single_statement(rel)).fetchone()[0][0]
    nodes = list(plan_nodes(plan["Plan"]))
    if any(n.get("Parent Relationship") == "SubPlan" for n in nodes):
        fail("The plan still has a SubPlan: the subquery runs once per meter.", "a join, recharges read once",
             f"SubPlan, {plan['Execution Time']:.0f} ms")
    repeated = [n for n in nodes if n["Node Type"] == "Seq Scan" and n.get("Relation Name") == "recharges"
                and n.get("Actual Loops", 1) > 1]
    if repeated:
        fail("recharges is still read once per meter (a Seq Scan with loops above 1), for example through LATERAL. "
             "Join and GROUP BY instead.", "loops=1", f"loops={repeated[0]['Actual Loops']}")
    if plan["Execution Time"] > 1000:
        fail("Same rows, but it still takes too long.", "well under a second", f"{plan['Execution Time']:.0f} ms")
    _asks_for_order(rel, "m.serial")


PASS["fix_estimate"] = "The planner now knows a feeder belongs to one substation: it expects about 250 meters, not 12."
PASS["join_plan"] = "recharges is read once, and the outage list comes back in milliseconds instead of seconds."
chapter("reading-plans", fix_estimate=fix_estimate, join_plan=join_plan)


# ---------- chapter 7: the right index ----------

REFUNDS = """SELECT id, meter_id, amount_paise, created_at FROM recharges WHERE status = 'failed'
             ORDER BY created_at DESC LIMIT 50"""
GRID = """SELECT round(sum(kwh)), count(*) FROM readings
          WHERE read_at >= '2026-11-27 19:00+05:30' AND read_at < '2026-11-27 20:00+05:30'"""


def _plan(sql):
    with connect() as c:
        c.execute(sql)  # warm the cache
        return c.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + sql).fetchone()[0][0]


def _used_indexes(plan):
    return {n["Index Name"] for n in plan_nodes(plan["Plan"]) if n.get("Index Name")}


def _named(wanted, name):
    """The index does its job; the task also gives it a name, and the next engineer looks for that one."""
    if one("SELECT to_regclass(%s)", (wanted,)) is None:
        fail(f"The index does its job. The task calls it {wanted}, so that the next engineer finds it: "
             f"ALTER INDEX {name} RENAME TO {wanted};", wanted, name)


def partial_index():
    plan = _plan(REFUNDS)
    used = _used_indexes(plan)
    if not used:
        other = rows("""SELECT i.indexrelid::regclass::text, pg_get_expr(i.indpred, i.indrelid) FROM pg_index i
                        WHERE i.indrelid = 'recharges'::regclass AND i.indpred IS NOT NULL""")
        why = (f" There is a partial index, {other[0][0]}, for rows where {other[0][1]}, and that does not fit a query "
               "for failed recharges.") if other else ""
        fail("The refund desk's query still reads the whole recharges table." + why, "an index scan", "Seq Scan")
    info = rows("""SELECT c.relname, i.indpred IS NOT NULL, pg_relation_size(c.oid), c.reltuples::bigint FROM pg_index i
                   JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = ANY(%s)""", (list(used),))
    name, partial, size, entries = info[0]
    if not partial:
        fail(f"Fast, but {name} holds all million recharges ({size // (1024 * 1024)} MB) to serve the 4% that failed. "
             "Give the index a WHERE of its own, so that it holds only those, and drop the full one.",
             "a partial index, under 2 MB", f"{name}, {size // 1024} kB")
    failed = one("SELECT count(*) FROM recharges WHERE status = 'failed'")
    if entries > failed * 1.15:
        fail(f"{name} is a partial index, but it holds about {entries:,} recharges, and only {failed:,} failed. Make its "
             "WHERE the same as the query's.", f"about {failed:,} entries", f"about {entries:,}")
    if any(n["Node Type"].endswith("Sort") for n in plan_nodes(plan["Plan"])):
        fail(f"{name} finds the failed recharges, but Postgres still sorts all of them to find the newest 50. Index the "
             "column that the desk sorts by.", "no Sort in the plan", "a Sort")
    if plan["Execution Time"] > 5:
        fail("It uses the partial index, but slowly.", "< 5 ms", f"{plan['Execution Time']:.1f} ms")
    _named("recharges_failed_idx", name)


def brin_readings():
    plan = _plan(GRID)
    used = _used_indexes(plan)
    kinds = dict(rows("""SELECT c.relname, a.amname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
                         JOIN pg_am a ON a.oid = c.relam WHERE i.indrelid = 'readings'::regclass"""))
    if not used:
        hint = " A BRIN index exists, but the planner did not use it." if "brin" in kinds.values() else ""
        fail("The hourly load still reads all 2.88 million readings." + hint, "a BRIN index scan", "Seq Scan")
    if not any(kinds.get(u) == "brin" for u in used):
        b = next(iter(used))
        fail(f"Fast, but {b} is a {kinds.get(b, 'B-tree')} index of 20 MB that every new reading must update. The "
             "readings arrive in time order: a BRIN index does the job in a few kB. Drop the B-tree, create USING brin.",
             "USING brin", kinds.get(b, "btree"))
    if plan["Execution Time"] > 20:
        fail("It uses BRIN, but slowly.", "< 20 ms", f"{plan['Execution Time']:.1f} ms")
    _named("readings_read_at_brin", next(u for u in used if kinds.get(u) == "brin"))


PASS["partial_index"] = "The refund queue has its own small index: the failed recharges only, under a megabyte."
PASS["brin_readings"] = "A few kilobytes of BRIN index find one hour among 2.88 million readings."
chapter("index-kinds", partial_index=partial_index, brin_readings=brin_readings)


# ---------- chapter 8: finding the worst query ----------

def top_query():
    got = run_sql_file("08-top-queries/top.sql")
    if not got:
        fail("top.sql printed no rows yet. Write the query below the TODO.")
    want = rows("""SELECT calls, round((100 * total_exec_time / sum(total_exec_time) OVER ())::numeric, 1), total_exec_time,
                          mean_exec_time, left(query, 60) FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 5""")
    if len(got) != 5:
        fail("Five rows: the five statements with the most total time (LIMIT 5).", 5, len(got))
    if any(len(r) != 5 for r in got):
        fail("Five columns, please: calls, total_ms, mean_ms, share, query.", 5, len(got[0]))
    try:
        first = [int(float(r[0])) for r in got]
    except ValueError:
        fail("The first column should be calls, a number. The task's order: calls, total_ms, mean_ms, share, query.",
             "calls, total_ms, mean_ms, share, query", " | ".join(got[0]))
    if first[:2] != [w[0] for w in want][:2]:
        slow = one("SELECT calls FROM pg_stat_statements ORDER BY mean_exec_time DESC LIMIT 1")
        hint = (" You ordered by the mean: the slowest single statement is not the one that uses the most time."
                if first[0] == slow else "")
        fail("Order by total_exec_time, the most first." + hint,
             ", ".join(str(w[0]) for w in want) + " calls", ", ".join(str(c) for c in first) + " calls")
    try:
        share = float(got[0][3])
    except ValueError:
        fail("share should be a number (a percentage).", want[0][1], got[0][3])
    if abs(share - float(want[0][1])) > 1.0:
        fail("share is 100 * this statement's total_exec_time / the total of all statements "
             "(sum(total_exec_time) OVER () gives that total on every row).", want[0][1], got[0][3])
    for r, (calls, _, total, mean, text) in zip(got[:2], want):  # nothing runs these two any more: their numbers stand still
        for column, shown, real, slack, form, source in (
                ("total_ms", r[1], total, 1, r"\d+(\.0)?", "total_exec_time, rounded to whole milliseconds: round(total_exec_time)"),
                ("mean_ms", r[2], mean, 0.0011, r"\d*\.?\d{1,3}", "mean_exec_time with 3 decimals: round(mean_exec_time::numeric, 3)")):
            if not re.fullmatch(form, shown) or abs(float(shown) - real) > slack:
                fail(f"{column} of the statement with {calls} calls should be its {source}.",
                     round(real) if column == "total_ms" else f"{real:.3f}", shown or "nothing")
        if r[4] != text:
            fail("The query column should hold the first 60 characters of the statement: left(query, 60).", text,
                 r[4] or "nothing")
    if any(not re.fullmatch(r"\d+(\.\d)?", r[3].strip()) for r in got):
        fail("The share is right, and the task wants it with 1 decimal: round(...::numeric, 1).", want[0][1], got[0][3])


def fix_n_plus_1():
    rel = "08-top-queries/low_balance.sql"
    if any(DISPLAY.fullmatch(line) for line in learner_file(rel).read_text(errors="replace").splitlines()):
        fail("low_balance.sql has a psql command (a line starting with a backslash). page.py sends this file to the server as "
             "it is, and the server does not know such commands: keep only SQL in this file.")
    got = run_sql_file(rel)
    if not got:
        fail("low_balance.sql has no query yet. Write it below the TODO.")
    _no_explain(rel)
    want = [[str(v) for v in w] for w in rows("""SELECT m.serial, c.name, c.phone, w.balance_paise FROM meters m
            JOIN consumers c ON c.id = m.consumer_id JOIN wallets w ON w.meter_id = m.id
            WHERE c.circle_id = 3 AND w.balance_paise < 5000 ORDER BY m.serial""")]
    if [r[:4] for r in got] != want:
        if len(got) != len(want):
            fail("A different number of meters than the page shows: Satara (circle 3), balance under 5000 paise.",
                 len(want), len(got))
        fail("Same meters, but not the same rows: serial, name, phone, balance_paise, ordered by serial.",
             " | ".join(want[0]), " | ".join(got[0]))
    if any(len(r) != 4 for r in got):
        fail("Right rows, with more columns than the page shows: serial, name, phone, balance_paise.", 4, len(got[0]))
    _asks_for_order(rel, "m.serial")


PASS["top_query"] = "You can rank where the server's time goes, and see that the busiest statement is a cheap one."
PASS["fix_n_plus_1"] = "One query instead of 7,415: the page asks the database once, and the round trips are gone."
chapter("top-queries", top_query=top_query, fix_n_plus_1=fix_n_plus_1)


# ---------- chapter 9: partitioning ----------

OCT_NOV = 2_832_000  # readings from 1 October to 28 November, India time
SEPTEMBER = 1_440_000
HOUR = """SELECT round(sum(kwh)) FROM readings
          WHERE read_at >= '2026-11-27 19:00+05:30' AND read_at < '2026-11-27 20:00+05:30'"""


def _partitioned():
    kind = one("SELECT relkind FROM pg_class WHERE oid = to_regclass('public.readings')")
    if kind is None:
        fail("There is no table called readings. Did the renames run? (readings_p should become readings.)")
    if kind != "p":
        fail("readings is still a plain table, not a partitioned one.", "PARTITION BY RANGE (read_at)", "a plain table")


def _lands_in(when):
    """Which partition takes a reading of that time: (name, is it the DEFAULT partition), or None when it is refused."""
    def insert(c):
        try:
            with c.transaction():
                return c.execute("INSERT INTO readings (meter_id, read_at, kwh) VALUES (42, %s, 0.4) "
                                 "RETURNING tableoid::regclass::text, (SELECT pg_get_expr(relpartbound, oid) = 'DEFAULT' "
                                 "FROM pg_class WHERE oid = readings.tableoid)", (when,)).fetchone()
        except psycopg.Error:
            return None
    return trial(insert)


# Bounds without +05:30 are UTC midnights, and that is 05:30 in India: the first 11 half hours of every month (1,000 meters each)
# then lie in the partition of the month before, and September's partition takes the start of 1 October with it.
FIRST_HOURS = 11_000


def _start_over():
    """How to get the plain table back: from readings_old, as long as it is there, or by building the chapter again."""
    if one("SELECT to_regclass('public.readings_old')") is not None:
        return ("Put the old table back (DROP TABLE readings; and then ALTER TABLE readings_old RENAME TO readings;), correct the "
                "bounds, and run the file again.")
    return AGAIN + " Correct the bounds before you run the file again."


def _lost_hours(count):
    return (" What is missing is the start of 1 October in India, five and a half hours: it went with September's partition, whose "
            "bounds were UTC midnights, without +05:30. " + _start_over()) if OCT_NOV - count == FIRST_HOURS else ""


def _months_in_india():
    """The first and the last minute of a month, India time, must lie in one partition."""
    for month, start, end in (("September", "2026-09-01 00:00", "2026-09-30 23:59"), ("October", "2026-10-01 00:00", "2026-10-31 23:59"),
                              ("November", "2026-11-01 00:00", "2026-11-30 23:59"), ("December", "2026-12-01 00:00", "2026-12-31 23:59")):
        first, last = _lands_in(start + "+05:30"), _lands_in(end + "+05:30")
        if (first or last) and first != last:
            august = _lands_in("2026-08-15 12:00+05:30")
            hides = f" A{' DEFAULT partition' if august[1] else ' partition for August'} only hides the error message." if august else ""
            fail(f"{month} is cut in the wrong place: its first minute in India lands in {first[0] if first else 'no partition'}, and its last "
                 f"in {last[0] if last else 'no partition'}. A month starts at midnight in India, so the bounds need their offset, "
                 f"+05:30.{hides} {_start_over()}", f"{month} in one partition, from midnight in India",
                 f"{first[0] if first else 'refused'}, then {last[0] if last else 'refused'}")


def partition_readings():
    _partitioned()
    oct_nov = one("""SELECT count(*) FROM readings
                     WHERE read_at >= '2026-10-01 00:00+05:30' AND read_at < '2026-12-01 00:00+05:30'""")
    if oct_nov == 0:
        fail("The partitioned table is empty: the INSERT ... SELECT failed. \"no partition of relation found for row\" "
             "with 2026-08-31 18:30:00+00 means the bounds are UTC midnights; write them in India time, with +05:30. "
             "(" + AGAIN + ")", OCT_NOV, 0)
    if oct_nov != OCT_NOV:
        fail("Some October or November readings are missing from the new table." + _lost_hours(oct_nov), OCT_NOV, oct_nov)
    sept = one("SELECT count(*) FROM readings WHERE read_at < '2026-10-01 00:00+05:30'")
    if sept not in (0, SEPTEMBER):
        fail("September's readings are only partly there. Months in India time: write the bounds with +05:30.",
             SEPTEMBER, sept)

    december = _lands_in("2026-12-15 12:00+05:30")
    if not december:
        fail("A reading from 15 December has nowhere to go: create December's partition before the month starts.",
             "a December partition", "no partition of relation found for row")
    if december[1]:
        fail(f"A reading from 15 December lands in {december[0]}, the DEFAULT partition, together with everything else that "
             "fits nowhere. Create a partition for December.", "a December partition", december[0])
    _months_in_india()
    names = {r[0] for r in rows("SELECT inhrelid::regclass::text FROM pg_inherits WHERE inhparent = 'readings'::regclass")}
    if not {"readings_2026_10", "readings_2026_11", "readings_2026_12"} <= names:
        fail("The months are right. The task gives their partitions names, readings_2026_09 to readings_2026_12, so that "
             "everyone finds a month by its name: ALTER TABLE ... RENAME TO ... changes one.",
             "readings_2026_10, readings_2026_11, readings_2026_12", ", ".join(sorted(names)))
    with connect() as c:
        plan = c.execute("EXPLAIN (FORMAT JSON) " + HOUR).fetchone()[0][0]["Plan"]
    scanned = {n.get("Relation Name") for n in plan_nodes(plan) if n.get("Relation Name")}
    if len(scanned) != 1:
        fail("One hour of November should read only November's partition.", "1 partition", f"{len(scanned)}: {', '.join(sorted(scanned))}")
    kinds = dict(rows("""SELECT a.amname, pg_size_pretty(pg_relation_size(c.oid)) FROM pg_index i
                         JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_am a ON a.oid = c.relam
                         WHERE i.indrelid = to_regclass(%s)""", (next(iter(scanned)),)))
    if not any(n["Node Type"].startswith("Bitmap") or "Index" in n["Node Type"] for n in plan_nodes(plan)):
        if "brin" in kinds:
            fail("The BRIN index is there, but the hour still reads its whole partition. The planner has no numbers about the new "
                 "table yet: run ANALYZE readings; (the end of the task's fourth point). Autovacuum would do it within a minute or two.",
                 "a BRIN index scan", "Seq Scan")
        fail("The hour reads its whole partition: give the partitioned table chapter 7's BRIN index on read_at.",
             "a BRIN index scan", "Seq Scan")
    if kinds and "brin" not in kinds:
        kind, size = next(iter(kinds.items()))
        fail(f"Fast, but the index on read_at is a {kind} index: {size} for November alone, and every new reading must update it. "
             "The readings arrive in time order, so a BRIN index does the job in a few kB (chapter 7): drop this one and create "
             "it USING brin.", "USING brin", kind)


def drop_old():
    _partitioned()
    left = one("SELECT count(*) FROM readings WHERE read_at < '2026-10-01 00:00+05:30'")
    if left:
        fail("September's readings are still in readings.", "0 rows before 1 October", f"{left} rows")

    still = _lands_in("2026-09-15 12:00+05:30")
    if still and not still[1]:
        fail(f"{still[0]} is still attached and still takes September readings: a DELETE emptied it (and wrote about 100 MB of "
             "WAL, leaving dead rows behind). Detach and drop the partition instead.", "no September partition", still[0])
    total = one("SELECT count(*) FROM readings")
    if total != OCT_NOV:
        fail("October and November must stay complete." + _lost_hours(total), OCT_NOV, total)
    if one("SELECT to_regclass('public.readings_2026_09')") is not None:
        fail("September has left readings, but its rows are still on the disk: DETACH turned readings_2026_09 into an ordinary table. "
             "Now delete that table (DROP TABLE).", "no table readings_2026_09",
             "readings_2026_09, " + one("SELECT pg_size_pretty(pg_total_relation_size('public.readings_2026_09'))"))
    if one("SELECT to_regclass('public.readings_old')") is not None:
        fail("Everything is in the partitioned table now: drop readings_old to free its 213 MB.", "no readings_old", "readings_old")


PASS["partition_readings"] = "readings is partitioned by month: an hour of November reads one partition, and December has a home."
PASS["drop_old"] = "September left in milliseconds: a dropped partition writes no row-by-row WAL and leaves no dead rows."
chapter("partitioning", partition_readings=partition_readings, drop_old=drop_old)


# ---------- chapter 10: money that vanishes (chapter and task ids kept from the first version of this lab) ----------

def no_negative():
    total, negative = rows("SELECT count(*), count(*) FILTER (WHERE balance_paise < 0) FROM wallets")[0]
    if total < 50000:
        fail("Wallets were deleted. Fix the balance instead. (" + AGAIN + ")", "50000 wallets", total)
    if negative:
        fail(f"{negative} wallet(s) are still below zero. Fix the data first: a constraint cannot be added while a row "
             "breaks it.", 0, negative)

    def try_negative(c):
        try:
            with c.transaction():
                c.execute("UPDATE wallets SET balance_paise = -1 WHERE meter_id = 1")
            return "allowed"
        except errors.CheckViolation:
            return "blocked"
    if trial(try_negative) != "blocked":
        fail("The database still accepts a negative balance. Add a CHECK constraint.", "a check_violation error",
             "the update went through")
    names = [r[0] for r in rows("SELECT conname FROM pg_constraint WHERE conrelid = 'wallets'::regclass AND contype = 'c' ORDER BY 1")]
    if names and "wallets_balance_not_negative" not in names:
        fail(f"The rule works, but its name is {names[0]}. People read the name in the error message, so use the one from the "
             f"task: ALTER TABLE wallets RENAME CONSTRAINT {names[0]} TO wallets_balance_not_negative;",
             "wallets_balance_not_negative", names[0])


def atomic_transfer():
    if one("SELECT to_regprocedure('transfer(integer,integer,integer)')") is None:
        fail("There is no transfer(integer, integer, integer) function yet. Load it with psql -f transfer.sql.")

    def snapshot(c):
        balances = dict(c.execute("SELECT meter_id, balance_paise FROM wallets").fetchall())
        return balances, c.execute("SELECT count(*) FROM transfers").fetchone()[0]

    def call(c, a, b, amount):
        before, n_before = snapshot(c)
        error = None
        try:
            with c.transaction():
                c.execute("SELECT transfer(%s, %s, %s)", (a, b, amount))
        except psycopg.Error as e:
            error = f"{type(e).__name__}: {e.diag.message_primary}"
        after, n_after = snapshot(c)
        last = c.execute("SELECT from_meter, to_meter, amount_paise FROM transfers ORDER BY id DESC LIMIT 1").fetchone()
        return error, before, after, n_before, n_after, last

    def good(c):
        src = c.execute("SELECT meter_id FROM wallets WHERE balance_paise >= 1500 AND meter_id <> 41877 ORDER BY meter_id LIMIT 1").fetchone()[0]
        err, b, a, nb, na, last = call(c, src, 41877, 1500)
        if err:
            return f"transfer({src}, 41877, 1500) failed with {err}, but meter {src} has enough money."
        if a[src] != b[src] - 1500 or a[41877] != b[41877] + 1500:
            return f"After transfer({src}, 41877, 1500) the balances are {a[src]} and {a[41877]}; expected {b[src] - 1500} and {b[41877] + 1500}."
        if na != nb + 1 or tuple(last) != (src, 41877, 1500):
            return f"transfer({src}, 41877, 1500) should add one row ({src}, 41877, 1500) to transfers."
        old = c.execute("SELECT meter_id FROM wallets WHERE meter_id IN (%s, 41877) AND updated_at < now() ORDER BY 1", (src,)).fetchall()
        if old:
            return (f"transfer({src}, 41877, 1500) moved the money, but updated_at of meter {old[0][0]} still shows an earlier time. "
                    "Set it to now() in both wallets.")
        return None

    def all_or_nothing(c):
        poor, has = c.execute("SELECT meter_id, balance_paise FROM wallets WHERE meter_id <> 1 ORDER BY balance_paise, meter_id LIMIT 1").fetchone()
        for args, why, missing in (
                ((poor, 1, has + 100), f"meter {poor} only has {has} paise", None),
                ((1, 50001, 500), "meter 50001 has no wallet yet, so the money is gone (an UPDATE that matches no row is not an "
                                  "error: check FOUND)", 50001),
                ((50001, 1, 500), "the payer, meter 50001, has no wallet, so the money came from nowhere (check FOUND after the "
                                  "first UPDATE too)", 50001),
                ((1, 424242, 500), "meter 424242 does not exist", None)):
            err, b, a, nb, na, _ = call(c, *args)
            if not err:
                return f"transfer{args} succeeded, but {why}. It must fail with an error."
            if a != b or na != nb:
                return f"transfer{args} failed, but some changes stayed. All or nothing."
            if missing and not re.search(rf"no wallet for meter\D*{missing}\b", err, re.I):
                return (f"transfer{args} stops, but with the message '{err.split(': ', 1)[-1]}'. The support desk needs to read which "
                        f"meter it is: no wallet for meter {missing}.")
        return None

    problem = trial(good) or trial(all_or_nothing)
    if problem:
        fail(problem)


PASS["no_negative"] = "No wallet can go below zero, whatever any application does."
PASS["atomic_transfer"] = "Good transfers move money and log it; bad ones change nothing at all."
chapter("01-all-or-nothing", no_negative=no_negative,
        atomic_transfer=in_function("10-all-or-nothing/transfer.sql", "transfer", atomic_transfer))


# ---------- chapter 11: two recharges at once ----------

def _as(role, **kw):
    return psycopg.connect(host="db", user=role, password="labpass", dbname="gridpay", connect_timeout=5,
                           application_name="labbox-check", autocommit=True, **kw)


def _together(fn, args):
    """Runs fn(arg) for every arg at the same time, each in its own thread; returns the results in order."""
    out = [None] * len(args)

    def run(i, a):
        out[i] = fn(a)
    ts = [threading.Thread(target=run, args=(i, a)) for i, a in enumerate(args)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(30)
    return out


def lost_update():
    if one("SELECT to_regprocedure('credit(integer,integer)')") is None:
        fail("There is no credit(integer, integer) function. Load it with psql -f credit.sql.")
    meter = 9999
    before = one("SELECT balance_paise FROM wallets WHERE meter_id = %s", (meter,))
    start = threading.Barrier(2)  # both are connected before either of them begins: they really meet

    def credit(_):
        try:
            with _as("recharge_api") as c:
                c.execute("SET lock_timeout = '10s'")
                start.wait(15)
                return c.execute("SELECT credit(%s, 1000)", (meter,)).fetchone()[0]
        except psycopg.Error as e:
            return f"ERROR {str(e).splitlines()[0]}"
    try:
        results = _together(credit, [1, 2])
        after = one("SELECT balance_paise FROM wallets WHERE meter_id = %s", (meter,))
    finally:
        with connect() as c:  # put the wallet back as it was
            c.execute("UPDATE wallets SET balance_paise = %s WHERE meter_id = %s", (before, meter))
    errs = [r for r in results if isinstance(r, str)]
    if errs:
        fail(f"A credit failed: {errs[0]}. Under the default isolation, a locked read should make the second one wait, not fail.")
    if after != before + 2000:
        fail("Two credits of 1000 paise arrived at the same moment, and only one was kept: both read the same old "
             "balance. The read in credit() has to lock the wallet's row until the transaction ends.", before + 2000, after)

    def others(c):
        """While one credit's transaction is still open, a credit for another meter must not have to wait."""
        c.execute("SELECT credit(%s, 1000)", (meter,))
        with _as("recharge_api") as b:
            try:
                with b.transaction():
                    b.execute("SET LOCAL lock_timeout = '1s'")
                    b.execute("SELECT credit(9998, 1000)")
                    raise Rollback
            except Rollback:
                return True
            except errors.LockNotAvailable:
                return False
    if not trial(others):
        fail("No credit is lost any more, but a recharge of another meter has to wait too: your lock covers more than one "
             "wallet, so every recharge of the company stands in one queue. Lock only the row that credit() reads.",
             "a credit for another meter goes through at once", "it waits for the first one")


def serializable_retry():
    with _as("credit_desk") as c:
        level = c.execute("SHOW default_transaction_isolation").fetchone()[0]
    if level != "serializable":
        fail("credit_desk's transactions still run at " + level + ". Make serializable that role's default.",
             "serializable", level)
    with _as("recharge_api") as c:
        api = c.execute("SHOW default_transaction_isolation").fetchone()[0]
    if api != "read committed":
        fail(f"The recharge API's transactions run {api.upper()} now too, and nothing in it retries a 40001 error. Set the "
             "level for the role credit_desk only, and take back the wider setting (ALTER DATABASE gridpay RESET "
             "default_transaction_isolation, or ALTER SYSTEM RESET and a reload).", "read committed", api)
    if one("SELECT count(*) FROM emergency_credits WHERE consumer_id = 2210 AND NOT repaid"):
        fail("Ojas (consumer 2210) already has an open emergency credit from your own tries. Mark it repaid "
             "(UPDATE emergency_credits SET repaid = true WHERE consumer_id = 2210) and press Check again.")
    last = one("SELECT coalesce(max(id), 0) FROM emergency_credits")

    def grant(meter):
        for attempt in range(4):  # what the credit desk's service does: retry on serialization_failure
            try:
                with _as("credit_desk") as c:
                    return ("granted", c.execute("SELECT grant_emergency(%s)", (meter,)).fetchone()[0])
            except errors.SerializationFailure:
                continue
            except psycopg.Error as e:
                return ("refused", str(e).splitlines()[0])
        return ("gave up", "four serialization failures")
    try:
        results = _together(grant, [2210, 41877])
        made = rows("SELECT meter_id FROM emergency_credits WHERE id > %s AND consumer_id = 2210", (last,))
    finally:
        with connect() as c:
            c.execute("DELETE FROM emergency_credits WHERE id > %s", (last,))
    if len(made) != 1:
        fail(f"Two meters of the same consumer asked at once, and {len(made)} emergency credits were granted. One per "
             "consumer is the rule.", 1, len(made))
    if sorted(r[0] for r in results) != ["granted", "refused"]:
        fail("One request should be granted and the other refused (after its retry).", "granted, refused",
             ", ".join(r[0] for r in results))


PASS["lost_update"] = "Two credits at the same moment both arrive: the second waits for the first's lock, then adds to the new balance."
PASS["serializable_retry"] = "Under SERIALIZABLE the second emergency credit fails, is retried, and is refused: one per consumer, always."
chapter("isolation", lost_update=in_function("11-isolation/credit.sql", "credit", lost_update),
        serializable_retry=serializable_retry)


# ---------- chapter 12: recharges are frozen (chapter and task ids kept from the first version of this lab) ----------

def _in_force(setting, role="postgres", dbname="gridpay"):
    """What a new session gets for a timeout: (milliseconds, the text SHOW prints, where the value comes from)."""
    with connect(dbname, user=role) as c:
        return c.execute("SELECT setting::int, current_setting(name), source FROM pg_settings WHERE name = %s",
                         (setting,)).fetchone()


def good_timeout(setting, role, low, high, example, missing):
    """Fails unless a new session of this role on gridpay gets the timeout, from low to high milliseconds. Set on the
    database, on the role or for the whole server: all of them count."""
    allowed = " to ".join(f"{t // 60000} min" if t >= 60000 else f"{t / 1000:g} s" for t in (low, high))
    ms, shown, source = _in_force(setting, role)
    if ms == 0:
        in_file = one("SELECT setting FROM pg_file_settings WHERE name = %s ORDER BY seqno DESC LIMIT 1", (setting,))
        if in_file not in (None, "0") and _in_force(setting, role, "postgres")[0] == 0:
            fail(f"ALTER SYSTEM wrote {setting} = {in_file} to the server's file, but the server has not read it yet. "
                 "Run SELECT pg_reload_conf();", f"{allowed} in a new session", "0 (no limit)")
        fail(missing, f"{allowed} in a new session", "0 (no limit)")
    if ms < low:
        fail(f"A new session gets {setting} = {shown}, which is far too short to work with. A number without a unit means "
             f"milliseconds: write the unit, as in {example}.", allowed, shown)
    if ms > high:
        fail(f"A new session gets {setting} = {shown}. That is too long: people would wait for minutes.", allowed, shown)
    return source


def kill_blocker():
    # Every query here touches wallets, which may be locked: each runs inside trial(), with a 2-second lock_timeout.
    def pay(c):
        try:
            with c.transaction():
                cur = c.execute("UPDATE wallets SET balance_paise = balance_paise + 100 WHERE meter_id = 4242")
                return "gone" if cur.rowcount == 0 else None
        except errors.LockNotAvailable:
            return "waiting"
    result = trial(pay)
    if result == "gone":
        fail("Meter 4242's wallet is gone. Its consumer still needs it. (" + AGAIN + ")")
    root = one("""SELECT count(*) FROM pg_stat_activity WHERE datname = 'gridpay' AND application_name = 'tariff-analysis'
                  AND state LIKE 'idle in transaction%'""")
    if result == "waiting" and root:
        fail("A recharge for meter 4242 still waits on a lock. The waiting sessions are the victims: follow blocked_by "
             "to the root, the session that blocks others and waits for nobody, and end that session. (Cancelling only "
             "stops a running query, and it has none.)", "the update finishes", "still waiting after 2 s")
    if result == "waiting":
        others = [r[0] or "a session without a name" for r in
                  rows("SELECT application_name FROM pg_stat_activity WHERE datname = 'gridpay' AND state LIKE 'idle in transaction%'")]
        fail("The tariff analysis is gone, but a recharge for meter 4242 still waits on a lock. Run blockers.sql again: is "
             "a transaction of your own still open in another terminal?", "the update finishes",
             "still waiting after 2 s" + (f"; idle in transaction: {', '.join(others)}" if others else ""))
    if root:
        fail("Recharges go through again, but the forgotten transaction is still open: the session you ended was itself "
             "waiting. The next ALTER TABLE on wallets will freeze everything again. End the session at the root, the one "
             "that is idle in transaction.", "no forgotten transaction on wallets", "tariff-analysis, idle in transaction")
    if not one("""SELECT count(*) FROM pg_attribute WHERE attrelid = 'wallets'::regclass AND attname = 'low_balance_alert'
                  AND NOT attisdropped"""):
        fail("Recharges go through and the forgotten transaction is gone, but the migration was ended too, before it could do "
             "its work. It was a victim, like the recharges. Nothing blocks it any more, so run its statement again: "
             "ALTER TABLE wallets ADD COLUMN low_balance_alert boolean NOT NULL DEFAULT false;",
             "the column wallets.low_balance_alert", "no such column")


def idle_timeout():
    setting = "idle_in_transaction_session_timeout"
    source = good_timeout(setting, "postgres", 1_000, 300_000, "'60s' or '1min'",
                          f"A new session on gridpay has no {setting} yet, so a forgotten transaction can last for ever. Set "
                          "it on the database: a plain SET ends with the session that ran it.")
    everyone = one("""SELECT count(*) FROM pg_db_role_setting s, unnest(s.setconfig) AS c WHERE s.setrole = 0 AND c LIKE %s
                      AND s.setdatabase IN (0, (SELECT oid FROM pg_database WHERE datname = 'gridpay'))""", (setting + "=%",))
    if source in ("user", "database user") and not everyone:
        fail("Only the role postgres gets this timeout, and the next forgotten transaction may belong to another role. Set "
             "it on the database gridpay.", "every new session on gridpay", "sessions of postgres only")


PASS["kill_blocker"] = "The forgotten transaction is gone: the migration finished, and every recharge behind it went through."
PASS["idle_timeout"] = "Forgotten transactions now end on their own, and release their locks."
chapter("02-checkout-frozen", kill_blocker=kill_blocker, idle_timeout=idle_timeout)


# ---------- chapter 13: the deadlock at month end ----------

def read_deadlock():
    got = run_sql_file("13-deadlocks/deadlock.sql")
    if not got:
        fail("deadlock.sql printed no rows yet. Read the log and answer below the TODO.")
    answer = got[-1]
    try:
        pair = sorted(int(float(v)) for v in answer[:2])
    except ValueError:
        fail("The last row should be two meter ids: meter_a, meter_b.", "two numbers", " | ".join(answer))
    if pair != [1207, 3388]:
        fail("Those are not the wallets in the deadlock report. Look for the lines 'Process NNN: SELECT settle(...)'.",
             "the two meters in settle(...)", " | ".join(answer))
    if int(float(answer[0])) != pair[0]:
        fail("The right two wallets, but the other way round: meter_a is the smaller id.", "the smaller id first",
             " | ".join(answer))


def ordered_updates():
    if one("SELECT to_regprocedure('settle(integer,integer,integer)')") is None:
        fail("There is no settle(integer, integer, integer) function. Load it with psql -f settle.sql.")
    pair, others = (1207, 3388), (2002, 4004)
    before = dict(rows("SELECT meter_id, balance_paise FROM wallets WHERE meter_id = ANY(%s)", ([*pair, *others],)))

    def worker(a, b, name, patience):
        try:
            with psycopg.connect(**{**PG, "dbname": "gridpay"}, autocommit=True, application_name=name) as c:
                c.execute("SET deadlock_timeout = '200ms'")
                c.execute(f"SET lock_timeout = '{patience}'")
                c.execute("SELECT settle(%d, %d, 100)" % (a, b))  # literal values: the server log shows them as they are
            return None
        except psycopg.Error as e:
            return f"{e.diag.sqlstate} {str(e).splitlines()[0]}"

    def waiting(n):
        """Until n of the two crossing workers wait for a lock (5 seconds at most)."""
        for _ in range(100):
            if one("""SELECT count(*) FROM pg_stat_activity WHERE application_name LIKE 'labbox-settle-%%'
                      AND wait_event_type = 'Lock'""") >= n:
                return
            time.sleep(0.05)

    # Two sessions of the check hold one wallet each. Worker 1 (1207 to 3388) and worker 2 (3388 to 1207) both have to
    # wait, each at the first wallet it wants. Then the wallets are given free one after the other. Workers that start with
    # different wallets now always meet in a deadlock; workers that lock in one order never do.
    results = [None, None]
    try:
        with connect() as hold_a, connect() as hold_b:
            for c, meter in ((hold_a, pair[0]), (hold_b, pair[1])):
                c.execute("BEGIN")
                c.execute("SELECT 1 FROM wallets WHERE meter_id = %s FOR UPDATE", (meter,))

            def crossing(i):
                results[i] = worker(*(pair if i == 0 else pair[::-1]), f"labbox-settle-{i + 1}", "10s")
            threads = [threading.Thread(target=crossing, args=(i,)) for i in (0, 1)]
            for i, t in enumerate(threads):
                t.start()
                waiting(i + 1)
            third = worker(*others, "labbox-check", "300ms")
            hold_a.execute("ROLLBACK")
            time.sleep(0.2)
            hold_b.execute("ROLLBACK")
            for t in threads:
                t.join(20)
        after = dict(rows("SELECT meter_id, balance_paise FROM wallets WHERE meter_id = ANY(%s)", ([*pair, *others],)))
    finally:
        with connect() as c:
            for m, b in before.items():
                c.execute("UPDATE wallets SET balance_paise = %s WHERE meter_id = %s", (b, m))
    errs = [r for r in results if r]
    if errs:
        if any(e.startswith("40P01") for e in errs):
            fail("Two workers settling 1207 and 3388 in opposite directions still deadlock: each locks its first wallet "
                 "and waits for the other's. Lock both wallets first, ordered by meter_id.", "both settle", errs[0])
        perform = (" In PL/pgSQL a SELECT whose rows you do not need is written with PERFORM in the place of SELECT."
                   if "no destination" in errs[0] else "")
        fail(f"A settlement failed: {errs[0]}.{perform}")
    if third and third.startswith("55P03"):
        fail("While two workers settled 1207 and 3388, a third settlement on two other wallets had to wait too. Lock only the "
             "rows of p_from and p_to: otherwise every settlement of the month end stands in one queue.",
             "settle(2002, 4004, ...) does not wait", "it waited for a lock")
    if third:
        fail(f"A settlement on two other wallets failed: {third}")
    moved = {m: after.get(m, 0) - b for m, b in before.items()}
    if moved != {pair[0]: 0, pair[1]: 0, others[0]: -100, others[1]: 100}:
        fail("settle no longer moves the money. settle(2002, 4004, 100) should take 100 paise from wallet 2002 and add them to "
             "4004: keep the two UPDATEs as they were.", "2002: -100, 4004: +100",
             f"2002: {moved.get(others[0]):+d}, 4004: {moved.get(others[1]):+d}")
    # Two rows locked by one statement without ORDER BY: tonight's plan finds them in order, and nothing promises that.
    code = re.sub(r"--[^\n]*", "", one("SELECT prosrc FROM pg_proc WHERE oid = to_regprocedure('settle(integer,integer,integer)')"))
    a_lock = r"\b(?:perform|select)\b(?:(?!\b(?:perform|select)\b)[^;])*?\bfor\s+(?:no\s+key\s+)?update\b"
    for lock in re.findall(a_lock, code, re.I):
        words = set(re.findall(r"\w+", lock.lower()))
        if ({"p_from", "p_to"} <= words and not re.search(r"\border\s+by\b", lock, re.I)
                and not words & {"least", "greatest", "min", "max", "case"}):
            fail("No deadlock this time, but only by luck: one statement locks both rows and does not say in which order, so Postgres "
                 "takes them as its plan finds them. Another plan can turn the order round. Put ORDER BY meter_id before FOR UPDATE.",
                 "ORDER BY meter_id", " ".join(lock.split())[:120])


PASS["read_deadlock"] = "You read the deadlock report: two settle() calls on wallets 1207 and 3388, in opposite directions."
PASS["ordered_updates"] = "Settlements on the same pair now queue instead of deadlocking: every worker locks in the same order."
chapter("deadlocks", read_deadlock=read_deadlock,
        ordered_updates=in_function("13-deadlocks/settle.sql", "settle", ordered_updates))


# ---------- chapter 14: vacuum and bloat ----------

def find_bloat():
    by_autovacuum = "SELECT relname FROM pg_stat_user_tables WHERE last_autovacuum IS NOT NULL"
    cleaned = {r[0] for r in rows(by_autovacuum)}
    got = run_sql_file("14-vacuum/bloat.sql")
    cleaned_since = {r[0] for r in rows(by_autovacuum)}  # autovacuum may come while the report runs
    if not got:
        fail("bloat.sql printed no rows yet. Write the query below the TODO.")
    if any(len(r) != 6 for r in got):
        fail("Six columns, please: table_name, live, dead, dead_pct, size, last_autovacuum.", 6, len(got[0]))
    want = {r[0]: r[1:] for r in rows("""SELECT relname, n_live_tup, n_dead_tup, pg_size_pretty(pg_relation_size(relid))
                                         FROM pg_stat_user_tables""")}
    names = [r[0] for r in got]
    if sorted(names) != sorted(want):
        fail("One row per table of Gridpay (pg_stat_user_tables).", ", ".join(sorted(want)), ", ".join(names))
    try:
        dead = [int(float(r[2])) for r in got]
        live = [int(float(r[1])) for r in got]
    except ValueError:
        fail("live and dead should be numbers (n_live_tup, n_dead_tup).", "numbers", " | ".join(got[0][1:3]))
    if dead != sorted(dead, reverse=True):
        fail("Order the tables by dead row versions, the most first.", "descending dead", ", ".join(map(str, dead)))
    for r, n_live, n_dead in zip(got, live, dead):
        w_live, w_dead, w_size = want[r[0]]
        if abs(n_dead - w_dead) > 1000:
            fail(f"The dead column for {r[0]} should be n_dead_tup.", w_dead, r[2])
        if abs(n_live - w_live) > 1000:
            fail(f"The live column for {r[0]} should be n_live_tup.", w_live, r[1])
        pct = round(100 * n_dead / (n_live + n_dead), 1) if n_live + n_dead else None
        try:
            shown = float(r[3].strip(" %")) if r[3].strip() else None
        except ValueError:
            fail(f"dead_pct for {r[0]} should be a number.", pct, r[3])
        if pct is not None and (shown is None or abs(shown - pct) > 0.06):
            fail(f"dead_pct for {r[0]} should be the dead as a percentage of live and dead together. (Only whole numbers? "
                 "Then the division dropped everything after the point: multiply by 100.0 first.)", pct, r[3] or "nothing")
        if r[4].strip() != w_size:
            fail(f"size for {r[0]} should be the table's own file in readable form: pg_relation_size, without the indexes, in "
                 "pg_size_pretty.", w_size, r[4] or "nothing")
        if r[0] in cleaned and not r[5].strip():
            fail(f"last_autovacuum is empty for {r[0]}, and autovacuum has been there: show the view's column last_autovacuum.",
                 "a time", "nothing")
        if r[0] not in cleaned_since and re.search(r"\d", r[5]):
            fail(f"The last column shows a time for {r[0]}, but autovacuum has never cleaned that table. Is it last_vacuum, the last "
                 "VACUUM that someone ran by hand? The report needs last_autovacuum.", "nothing", r[5])
    _asks_for_order("14-vacuum/bloat.sql", "n_dead_tup DESC")

    def with_an_empty_table(c):
        """The same report in a database with one new, empty table. The transaction is rolled back."""
        c.execute("CREATE TABLE labbox_empty (x integer)")
        c.execute("SET LOCAL transaction_read_only = on")
        try:
            with c.transaction():
                c.execute(sql_text("14-vacuum/bloat.sql"))
        except psycopg.Error as e:
            return str(e).splitlines()[0]
    stops = trial(with_an_empty_table)
    if stops:
        zero = (" 0 live and 0 dead rows make a division by zero. The step before shows what helps: nullif(..., 0) around the number "
                "you divide by." if "division by zero" in stops else "")
        fail("Right for tonight's tables. But Check also ran your report in a database with one new, empty table (and took that table "
             f"away again), and there it stops.{zero}", "a row with an empty dead_pct", stops)


def vacuum_blocker():
    old = rows("""SELECT pid, application_name FROM pg_stat_activity
                  WHERE application_name = 'nightly-export' AND backend_xmin IS NOT NULL""")
    dead = one("SELECT n_dead_tup FROM pg_stat_user_tables WHERE relname = 'wallets'")
    if old:
        hint = (" VACUUM ran, and could not remove them: the export's snapshot might still need them."
                if dead and dead >= 300000 and one("SELECT last_vacuum IS NOT NULL FROM pg_stat_user_tables WHERE relname = 'wallets'") else "")
        fail(f"The nightly export (pid {old[0][0]}) still holds the oldest snapshot, idle in transaction." + hint,
             "no session holding a snapshot from before the updates", f"pid {old[0][0]}, nightly-export")
    if dead is None or dead > 50000:
        fail("The export is gone, but wallets still carries its dead row versions. Run VACUUM wallets (autovacuum would "
             "get there within a minute or two). If your file has both statements in the right order, VACUUM began before the "
             "session was really gone: run the file again.", "fewer than 50000 dead", dead)


PASS["find_bloat"] = "A bloat report: wallets carried eight dead versions for every live row."
PASS["vacuum_blocker"] = "The oldest snapshot is gone, and VACUUM removed the dead versions it had been protecting."
chapter("vacuum", find_bloat=find_bloat, vacuum_blocker=vacuum_blocker)


# ---------- chapter 15: too many connections ----------

def conn_limit():
    limit = one("SELECT rolconnlimit FROM pg_roles WHERE rolname = 'reports'")
    if limit is None or limit < 0:
        fail("The reports role has no connection limit yet (-1 means unlimited).", "CONNECTION LIMIT 5", limit)
    if limit == 0 or limit > 5:
        fail("The report tool needs a few connections, never more than 5.", 5, limit)
    held = one("SELECT count(*) FROM pg_stat_activity WHERE usename = 'reports'")
    if held > limit:
        fail(f"The limit applies to new connections: the report tool still holds {held} it opened before. End them.",
             f"at most {limit}", held)


def use_pooler():
    import threading
    import time as _t

    def pooled(app):
        return psycopg.connect(host="workspace", port=6432, user="recharge_api", password="labpass", dbname="gridpay",
                               connect_timeout=5, application_name=app, autocommit=True)
    try:
        with pooled("labbox-check") as c:
            c.execute("SELECT 1")
    except psycopg.OperationalError as e:
        fail("Nothing answers on your machine's port 6432. Start PgBouncer from the chapter's folder: "
             f"pgbouncer -d pgbouncer.ini (and read pgbouncer.log). ({str(e).strip().splitlines()[0][:160]})")
    peak, done, errs = [0], [], []
    stop = threading.Event()

    def watch():
        with connect() as c:
            while not stop.is_set():
                n = c.execute("SELECT count(*) FROM pg_stat_activity WHERE application_name = 'labbox-check-pool'").fetchone()[0]
                peak[0] = max(peak[0], n)
                _t.sleep(0.05)

    def client(_):
        try:
            with pooled("labbox-check-pool") as c:
                with c.transaction():
                    c.execute("SELECT pg_sleep(0.2)")
                _t.sleep(2.0)  # connected, between two transactions, as an app server's connection is
                with c.transaction():
                    c.execute("SELECT 1")
            done.append(1)
        except psycopg.Error as e:
            errs.append(str(e).strip().splitlines()[-1])
    w = threading.Thread(target=watch)
    w.start()
    start = _t.perf_counter()
    try:
        _together(client, list(range(40)))
    finally:
        stop.set()
        w.join()
    took = _t.perf_counter() - start
    if errs:
        fail(f"Some of 40 clients through PgBouncer failed: {errs[0][:150]}", "40 clients served", f"{len(done)} served")
    if peak[0] > 10:
        fail(f"40 clients used {peak[0]} server connections at once. Keep at most 10 per user and database "
             "(default_pool_size), then let PgBouncer read its file again: kill -HUP $(cat pgbouncer.pid) in the chapter's folder.",
             "10 or fewer", peak[0])
    print(f"pooler: 40 clients in {took:.1f} s, at most {peak[0]} server connections", flush=True)
    if took > 6:
        fail(f"The 40 clients needed {took:.1f} s: each kept its server connection while idle between transactions. "
             "In transaction mode a connection returns to the pool at each COMMIT. Set pool_mode, then let PgBouncer read its file "
             "again: kill -HUP $(cat pgbouncer.pid) in the chapter's folder.", "under 6 s", f"{took:.1f} s")


PASS["conn_limit"] = "The report tool can never take more than 5 connections again."
PASS["use_pooler"] = "40 clients shared at most 10 server connections through PgBouncer, each lent for one transaction."
chapter("connections", conn_limit=conn_limit, use_pooler=use_pooler)


# ---------- chapter 16: backups you have tested ----------

COUNTS = """SELECT (SELECT count(*) FROM circles), (SELECT count(*) FROM consumers), (SELECT count(*) FROM meters),
                   (SELECT count(*) FROM recharges), (SELECT count(*) FROM wallets), (SELECT sum(balance_paise) FROM wallets)"""


def _toc(rel):
    import subprocess
    p = W / rel
    if not p.exists():
        return None
    r = subprocess.run(["pg_restore", "--list", str(p)], capture_output=True, text=True, timeout=60)
    return r.stdout if r.returncode == 0 else ""


def _db_exists(name):
    return one("SELECT count(*) FROM pg_database WHERE datname = %s", (name,), dbname="postgres") == 1


def _tables_missing(name):
    """Which of Gridpay's tables a restored database does not have."""
    have = {r[0] for r in rows("SELECT relname FROM pg_class WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace", dbname=name)}
    return [t for t in ("circles", "consumers", "meters", "recharges", "wallets") if t not in have]


def dump_restore():
    toc = _toc("16-backups/gridpay.dump")
    if toc is None:
        fail("There is no 16-backups/gridpay.dump yet. Run pg_dump --format=custom from the chapter's folder.")
    if not toc:
        fail("gridpay.dump is not a custom-format dump that pg_restore can read. Use --format=custom (or -Fc).")
    kind = re.search(r"^;\s+Format: (\w+)", toc, re.M)
    if kind and kind.group(1) == "DIRECTORY":
        fail("gridpay.dump is a folder: that is the directory format. The task asks for one file: --format=custom (or -Fc).",
             "custom", "directory")
    if kind and kind.group(1) != "CUSTOM":
        fail(f"gridpay.dump is in the format {kind.group(1).lower()}. Make it again in the custom format, which is compressed "
             "and lets pg_restore work on several tables at once: --format=custom (or -Fc).", "custom", kind.group(1).lower())
    if "TABLE DATA public recharges" not in toc:
        fail("gridpay.dump has no data for recharges: back up everything.", "TABLE DATA public recharges", "missing")
    if not _db_exists("gridpay_restore"):
        fail("There is no database gridpay_restore yet. createdb gridpay_restore, then pg_restore into it.")
    missing = _tables_missing("gridpay_restore")
    if missing:
        fail(f"The database gridpay_restore is there, but it has no table {missing[0]}. " + (
             "It is empty: did pg_restore write into another database? Its target is the name after --dbname=, and here that is "
             "gridpay_restore." if len(missing) == 5 else
             "The dump holds only some of the tables: make it without any --table option, then start again (dropdb gridpay_restore)."),
             "all five tables in gridpay_restore", "missing: " + ", ".join(missing))
    want = rows(COUNTS)[0]
    got = rows(COUNTS, dbname="gridpay_restore")[0]
    if got != want:
        fail("gridpay_restore does not hold the same rows as gridpay (circles, consumers, meters, recharges, wallets, money).",
             " | ".join(map(str, want)), " | ".join(map(str, got)))


def restore_check():
    if not _db_exists("gridpay_nightly"):
        fail("Test last night's backup first: restore /tmp/gridpay-backups/nightly.dump into a new database, gridpay_nightly.")
    missing = _tables_missing("gridpay_nightly")
    if missing:
        fail(f"The database gridpay_nightly is there, but it has no table {missing[0]}. Restore last night's file into it: pg_restore "
             "with --dbname=gridpay_nightly and /tmp/gridpay-backups/nightly.dump.", "all five tables in gridpay_nightly",
             "missing: " + ", ".join(missing))
    nightly = rows("SELECT (SELECT count(*) FROM wallets), (SELECT count(*) FROM recharges)", dbname="gridpay_nightly")[0]
    if nightly[0] != 50000:
        fail("gridpay_nightly should hold last night's backup, restored: 50,000 wallets.", 50000, nightly[0])
    script = "\n".join(l for l in learner_file("16-backups/nightly_backup.sh").read_text().splitlines()
                        if not l.strip().startswith("#"))
    if "exclude" in script:
        fail(f"Last night's backup restored {nightly[1]} recharges: the nightly script still leaves data out "
             "(--exclude-table-data). Fix nightly_backup.sh.", "no --exclude options", "an --exclude option")
    toc = _toc("16-backups/nightly.dump")
    if toc is None:
        fail("Run the fixed script once (bash nightly_backup.sh, from the chapter's folder) to prove it works.",
             "16-backups/nightly.dump", "missing")
    if "TABLE DATA public recharges" not in toc:
        fail("16-backups/nightly.dump still has no data for recharges. Run the fixed script again.",
             "TABLE DATA public recharges", "missing")
    lost = [t for t in ("circles", "consumers", "meters", "wallets") if f"TABLE DATA public {t} " not in toc]
    if lost:
        fail(f"The new nightly.dump has the recharges, and no data for {', '.join(lost)}. A backup of Gridpay holds every "
             "table: pg_dump without any --table option.", "TABLE DATA for all five tables", f"missing: {', '.join(lost)}")


PASS["dump_restore"] = "A backup, restored into a new database, with every row and every paisa: now you know it works."
PASS["restore_check"] = "Last night's backup was tested, found to have no recharges, and the script that made it is fixed."
chapter("backups", dump_restore=dump_restore, restore_check=restore_check)


# ---------- chapter 17: point-in-time recovery ----------

def _segment(name):
    """A WAL file name as a number, so that the next segment is one more."""
    return int(name[8:16], 16) * 256 + int(name[16:24], 16)


def _segment_name(number, like):
    return f"{like[:8]}{number // 256:08X}{number % 256:08X}"


def archive_on():
    base, wal = W / "17-pitr" / "base", W / "17-pitr" / "wal"
    if not (base / "PG_VERSION").is_file() and any(base.glob("base.tar*") if base.is_dir() else []):
        fail("17-pitr/base holds a tar backup. A server cannot start from that: take it in the plain format (without -F tar).",
             "base/PG_VERSION", "base.tar")
    if not (base / "backup_manifest").is_file() or not (base / "PG_VERSION").is_file():
        fail("There is no base backup in 17-pitr/base yet.", "base/PG_VERSION and base/backup_manifest", "missing")
    slots = dict(rows("SELECT slot_name, active FROM pg_replication_slots WHERE slot_type = 'physical'"))
    streaming = rows("SELECT 1 FROM pg_stat_replication WHERE application_name = 'pg_receivewal'")
    if "pitr" not in slots:
        other = f" There is one named {', '.join(sorted(slots))}." if slots else ""
        fail("There is no replication slot named pitr yet. It makes the server keep WAL until your archive has it." + other,
             "a physical slot named pitr", ", ".join(sorted(slots)) or "none")
    if not streaming:
        fail("pg_receivewal is not streaming. Start it so that it goes on after your command returns, and read "
             "17-pitr/receivewal.log. If the log says that a segment has already been removed, wal/ holds files from an "
             "earlier try: start afresh, as the lesson shows.", "pg_receivewal streaming", "no WAL receiver")
    if not slots["pitr"]:
        fail("pg_receivewal runs, but not through the slot pitr, so a pause could leave a gap. Stop it and start it with "
             "--slot=pitr.", "the slot pitr active", "not active")
    # Every segment from the start of the base backup to the newest one in the archive must be there. The newest may still
    # be on its way for a moment after the backup.
    first = re.search(r"START WAL LOCATION: \S+ \(file ([0-9A-F]{24})\)", (base / "backup_label").read_text()).group(1)
    for _ in range(25):
        have = {_segment(p.name[:24]) for p in wal.glob("*") if re.fullmatch(r"[0-9A-F]{24}(\.gz|\.lz4)?(\.partial)?", p.name)}
        if have and max(have) >= _segment(first):
            break
        time.sleep(0.2)
    if not have:
        fail("pg_receivewal is streaming, but there are no WAL files in 17-pitr/wal. Is -D the folder wal, and did you "
             "start it from 17-pitr?", "WAL segments in 17-pitr/wal", "none")
    missing = [n for n in range(_segment(first), max(have) + 1) if n not in have]
    if missing or max(have) < _segment(first):
        name = _segment_name(missing[0] if missing else _segment(first), first)
        fail(f"The archive does not have the segment {name}, which your base backup needs. Either the backup is older than "
             "the archive, or wal/ and base/ come from different tries. Remove base and take the backup again while the "
             "archive runs.", f"every segment from {first}", f"{name} is missing")


def recover_point():
    log = rows("SELECT action, wallets, wallets_total FROM support_log ORDER BY id")
    if not any(action == "bulk fix done" for action, _, _ in log):
        fail("The accident has not happened yet: once your archive and base backup are there, run night.sql.")
    # The last line written while the wallets were still there (a second night on an empty table logs 0 wallets).
    want = next((total for action, wallets, total in reversed(log) if action == "before bulk fix" and wallets), None)
    if want is None:
        fail("The wallets were already gone when night.sql ran, so there is nothing to compare with. " + AGAIN + " Then "
             "start afresh, as the lesson shows under 'Been here before?': a new archive, a new base backup, night.sql once.",
             "a night that begins with 50000 wallets", "0 wallets")
    count, total = rows("SELECT count(*), coalesce(sum(balance_paise), 0) FROM wallets")[0]
    if count == 0:
        fail("gridpay's wallets are still empty. Recover a copy to just before the DELETE on port 5433, look at its "
             "wallets, then copy their rows back into gridpay.", 50000, 0)
    if count != 50000 or total != want:
        # The log of the last start says whether the copy went to the archive at all (pg_ctl adds to the log at every start).
        log_file = W / "17-pitr" / "restore.log"
        last = log_file.read_text(errors="replace").rsplit("starting PostgreSQL", 1)[-1] if log_file.is_file() else ""
        if last and "starting point-in-time recovery" not in last:
            why = ("The recovered server never looked at your archive: restore.log has no line 'starting point-in-time "
                   "recovery' for its last start. Then recovery.signal, or the target itself, was missing when it started, "
                   "and it stands at the moment of the base backup. Stop it, and make the copy again from base")
        else:
            why = ("Either you copied them while the recovered server was still replaying (pg_is_in_recovery() must say f), or "
                   "its target is not between 'before bulk fix' and 'bulk fix done', or recovery.signal was missing when it "
                   "started (then restore.log has no line 'starting point-in-time recovery')")
        fail("gridpay's wallets are back, but not as they were just before the DELETE (the support log recorded the "
             f"total). {why}. Empty gridpay's wallets (TRUNCATE wallets) before you copy again.",
             f"50000 wallets, {want} paise", f"{count} wallets, {total} paise")


PASS["archive_on"] = "A base backup and a continuous WAL archive: every change from now on can be replayed."
PASS["recover_point"] = "Recovered to the second before the DELETE, and every wallet is back, to the paisa."
chapter("pitr", archive_on=archive_on, recover_point=recover_point)


# ---------- chapter 18: a replica for the reports ----------

def _replica():
    try:
        return psycopg.connect(host="workspace", port=5433, user="postgres", password="labpass", dbname="gridpay",
                               connect_timeout=5, application_name="labbox-check", autocommit=True)
    except psycopg.OperationalError as e:
        fail("Nothing answers on your machine's port 5433. Is the replica built, and is it running? (After a break it must be "
             "started again.) If it does not start, the end of replica.log says why.",
             "a replica on port 5433", str(e).strip().splitlines()[0][:120])


def replica_query():
    with _replica() as r:
        if not r.execute("SELECT pg_is_in_recovery()").fetchone()[0]:
            fail("The server on port 5433 is not a replica: it is not in recovery. If it is chapter 17's recovered server, "
                 "stop that one. If it is your copy, build it again with pg_basebackup -R, which prepares it as a replica.",
                 "pg_is_in_recovery() = true", "false")
        slot = rows("SELECT active FROM pg_replication_slots WHERE slot_name = 'reports_replica'")
        if not rows("SELECT 1 FROM pg_stat_replication WHERE state = 'streaming' AND application_name <> 'pg_receivewal'"):
            fail("The server on port 5433 runs, but it is not streaming from the primary. Read the end of replica.log. If it "
                 "says that the slot does not exist, the replica is from an earlier try: start afresh, as the lesson shows.",
                 "a walreceiver in pg_stat_replication", "none")
        if not slot or not slot[0][0]:
            fail("The replica streams, but not through a slot named reports_replica, so the primary will not keep WAL for it "
                 "when it is switched off. Build it again; pg_basebackup can make the slot itself (-C -S).",
                 "the slot reports_replica, active", "the slot is not used" if slot else "no such slot")
        folder = r.execute("SHOW data_directory").fetchone()[0]
        if folder.startswith("/workspace"):
            fail("The replica runs, but its data folder is under /workspace, where all your labs together have 500 MB, and it "
                 "grows with every change on the primary. Stop it (pg_ctl -D ... -m fast stop), move the folder with mv to "
                 "/tmp/replica, and start it from there.", "/tmp/replica", folder)
        with connect() as c:
            c.execute("SELECT txid_current()")  # a small committed transaction, so there is new WAL to replay
            target = str(c.execute("SELECT pg_current_wal_flush_lsn()").fetchone()[0])
        for _ in range(50):
            if r.execute("SELECT pg_wal_lsn_diff(pg_last_wal_replay_lsn(), %s::pg_lsn) >= 0", (target,)).fetchone()[0]:
                return
            time.sleep(0.2)
    fail("The replica did not replay the primary's latest WAL within 10 seconds. Is a long report holding the replay back?",
         "caught up", "behind")


def standby_feedback():
    with _replica() as r:
        if not r.execute("SELECT pg_is_in_recovery()").fetchone()[0]:
            fail("The server on port 5433 is not a replica (it is not in recovery), so it has nobody to report to.")
        value = r.execute("SHOW hot_standby_feedback").fetchone()[0]
        pending = r.execute("SELECT count(*) FROM pg_file_settings WHERE name = 'hot_standby_feedback' AND setting = 'on'").fetchone()[0]
    if value != "on":
        if pending:
            hint = " It is in the replica's postgresql.auto.conf already: the replica has not reloaded its configuration yet."
        elif rows("SHOW hot_standby_feedback")[0][0] == "on" or rows(
                "SELECT 1 FROM pg_file_settings WHERE name = 'hot_standby_feedback' AND setting = 'on'"):
            hint = " You set it on the primary, where it does nothing. Connect to port 5433 for this one."
        else:
            hint = ""
        fail("hot_standby_feedback is still off on the replica." + hint, "on", value)
    for _ in range(60):  # the first feedback comes within wal_receiver_status_interval (10 s)
        if rows("SELECT 1 FROM pg_replication_slots WHERE slot_name = 'reports_replica' AND xmin IS NOT NULL"):
            return
        time.sleep(0.2)
    fail("hot_standby_feedback is on, but the slot reports_replica on the primary has no xmin. Is the replica streaming "
         "through that slot?", "an xmin", "none")


PASS["replica_query"] = "A streaming replica on your machine: read-only, and caught up with the primary."
PASS["standby_feedback"] = "The replica tells the primary which rows its queries still need: long reports are no longer cancelled."
chapter("replication", replica_query=replica_query, standby_feedback=standby_feedback)


# ---------- chapter 19: who may see what ----------

def _as_role(role, sql):
    """Runs sql as role (SET LOCAL ROLE) in a rolled-back transaction: returns rows, or the error's first line."""
    def run(c):
        try:
            with c.transaction():
                c.execute(f'SET LOCAL ROLE "{role}"')
                return c.execute(sql).fetchall()
        except psycopg.Error as e:
            return str(e).splitlines()[0]
    return trial(run)


def readonly_role():
    info = rows("SELECT rolcanlogin, rolsuper, rolcreaterole, rolcreatedb FROM pg_roles WHERE rolname = 'auditor'")
    if not info:
        fail("There is no role called auditor yet.", "a role auditor", "none")
    login, sup, createrole, createdb = info[0]
    if not login:
        fail("auditor is a group, not a user: it has no LOGIN (ALTER ROLE auditor LOGIN adds it).", "LOGIN", "NOLOGIN")
    if sup or createrole or createdb:
        fail("auditor has more power than reading: no SUPERUSER, CREATEROLE or CREATEDB.", "read only", "extra attributes")
    got = _as_role("auditor", "SELECT count(*) FROM recharges")
    if isinstance(got, str):
        fail(f"auditor cannot read recharges: {got}", "SELECT on every table", got)
    for sql in ("UPDATE wallets SET balance_paise = 0 WHERE meter_id = 1", "DELETE FROM recharges WHERE id = 1",
                "INSERT INTO circles VALUES (99, 'Test')"):
        res = _as_role("auditor", sql)
        if not (isinstance(res, str) and "permission denied" in res):
            fail(f"auditor could run: {sql.split(' WHERE')[0]}. An auditor must change nothing.", "permission denied", "allowed")

    def later(c):
        try:
            with c.transaction():
                c.execute("CREATE TABLE labbox_later (x int)")
                c.execute("SET LOCAL ROLE auditor")
                c.execute("SELECT count(*) FROM labbox_later")
                return None
        except psycopg.Error as e:
            return str(e).splitlines()[0]
    res = trial(later)
    if res:
        fail("auditor can read today's tables, not a table created tomorrow. Grant the predefined role pg_read_all_data "
             "(or add default privileges).", "SELECT on future tables", res)
    roles = W / "19-security" / "roles.sql"
    code = re.sub(r"--[^\n]*", "", roles.read_text()) if roles.is_file() else ""
    if re.search(r"\bPASSWORD\s+'", code, re.I):
        fail("The rights are right, but roles.sql holds the password in plain text, for everyone who can read the file. Take "
             "it out, and set the password with psql -c '\\password auditor'.", "no password in roles.sql", "PASSWORD '...'")
    try:
        psycopg.connect(**{**PG, "user": "auditor", "password": "labpass"}, dbname="gridpay").close()
    except psycopg.OperationalError:
        fail("The rights are right, but auditor cannot log in with the password labpass yet. Set it with "
             "psql -c '\\password auditor' (type labpass twice).", "auditor logs in", "password authentication failed")


def row_security():
    if not one("SELECT relrowsecurity FROM pg_class WHERE oid = 'consumers'::regclass"):
        fail("Row-level security is still off for consumers (ALTER TABLE ... ENABLE ROW LEVEL SECURITY).")
    want = dict(rows("SELECT circle_id, count(*) FROM consumers GROUP BY 1"))
    for role, circle in (("circle_satara", 3), ("circle_kolhapur", 4)):
        got = _as_role(role, "SELECT count(*), count(DISTINCT circle_id), min(circle_id) FROM consumers")
        if isinstance(got, str):
            fail(f"{role} cannot read consumers: {got}")
        n, circles, first = got[0]
        if n != want[circle] or circles != 1 or first != circle:
            fail(f"{role} should see exactly the {want[circle]} consumers of its own circle.", want[circle], n)
    for role in ("recharge_api", "auditor"):
        if not one("SELECT count(*) FROM pg_roles WHERE rolname = %s", (role,)):
            continue
        got = _as_role(role, "SELECT count(*) FROM consumers")
        n = got if isinstance(got, str) else got[0][0]
        if n != 50000:
            fail(f"{role} now sees {n} consumers: with row-level security on, a role with no policy sees no rows at all. "
                 f"Give {role} a policy that lets it see every consumer.", 50000, n)
    for what, sql in (("change", "UPDATE consumers SET phone = phone WHERE id = 1 RETURNING id"),
                      ("add", "INSERT INTO consumers (id, name, circle_id, phone, joined_on) "
                              "VALUES (999999, 'Check', 1, '0', current_date) RETURNING id")):
        got = _as_role("recharge_api", sql)
        if isinstance(got, str) or not got:
            fail(f"recharge_api sees every consumer, but it can no longer {what} one. Its policy must cover writing too, not "
                 "only SELECT.", f"recharge_api can {what} a consumer", got if isinstance(got, str) else "0 rows changed")


PASS["readonly_role"] = "The auditor reads every table, today's and tomorrow's, and can change nothing."
PASS["row_security"] = "Each circle office sees only its own consumers; the recharge API and the auditor still see them all."
chapter("security", readonly_role=readonly_role, row_security=row_security)


# ---------- chapter 20: the capstone, a 2 a.m. incident ----------

def capstone_fix():
    if rows("SELECT 1 FROM pg_stat_activity WHERE application_name = 'psql-support' AND state LIKE 'idle in transaction%'"):
        fail("Recharges for meter 4242 still wait: something is holding its wallet's row. Follow blocked_by in "
             "pg_stat_activity to the root (chapter 12).", "the root blocker gone", "still there")

    def pay(c):
        try:
            with c.transaction():
                c.execute("UPDATE wallets SET balance_paise = balance_paise + 100 WHERE meter_id = 4242")
            return None
        except errors.LockNotAvailable:
            return "waiting"
    if trial(pay) == "waiting":
        fail("A recharge for meter 4242 still waits on a lock.", "the update finishes", "still waiting after 2 s")
    broken = rows("""SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
                     WHERE i.indrelid = 'recharges'::regclass AND NOT i.indisvalid""")
    if broken:
        fail(f"The index {broken[0][0]} is invalid (a CONCURRENTLY build did not finish). Drop it and build it again.")
    worst, seq = 0.0, False
    with connect() as c:
        for meter in (4242, 7, 31337):
            for _ in range(2):
                plan = c.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + HISTORY, (meter,)).fetchone()[0][0]
            worst = max(worst, plan["Execution Time"])
            seq |= any(n["Node Type"] == "Seq Scan" and n.get("Relation Name") == "recharges" for n in plan_nodes(plan["Plan"]))
    if seq or worst > 5:
        fail("The History tab still reads the whole recharges table (chapter 5).", "an index scan under 5 ms",
             f"{'Seq Scan, ' if seq else ''}{worst:.1f} ms")
    history_index()


def capstone_prevent():
    setting = "idle_in_transaction_session_timeout"
    source = good_timeout(setting, "postgres", 1_000, 300_000, "'60s' or '1min'",
                          f"Forgotten transactions on gridpay can still last for ever: a new session has no {setting}. Set it "
                          "on the database (chapter 12).")
    everyone = one("""SELECT count(*) FROM pg_db_role_setting s, unnest(s.setconfig) AS c WHERE s.setrole = 0 AND c LIKE %s
                      AND s.setdatabase IN (0, (SELECT oid FROM pg_database WHERE datname = 'gridpay'))""", (setting + "=%",))
    if source in ("user", "database user") and not everyone:
        fail(f"Only the role postgres gets {setting}, and the next forgotten transaction may belong to another role. Set it "
             "on the database gridpay.", "every new session on gridpay", "sessions of postgres only")
    source = good_timeout("lock_timeout", "recharge_api", 500, 10_000, "'3s'",
                          "A recharge that waits for a lock still hangs: a new session of recharge_api has no lock_timeout. "
                          "Set it on that role, a few seconds.")
    if source not in ("user", "database user"):
        fail("Recharges now give up after a while, but so does everyone else on this database: a migration or a backup may "
             "have good reasons to wait longer. Set lock_timeout on the role recharge_api, and reset the other one.",
             "a setting of recharge_api", f"a setting of the {'database' if source == 'database' else 'whole server'}")
    text = learner_file("20-capstone/report.md").read_text()
    sections = re.split(r"^##\s+", text, flags=re.M)[1:]
    found = {sec.splitlines()[0].strip().lower(): sec for sec in sections if sec.strip()}
    said = {}
    for name in ("timeline", "cause", "fix", "prevention"):
        body = next((v for k, v in found.items() if k.startswith(name)), None)
        if body is None:
            fail(f"report.md has no '## {name.capitalize()}' section.", "Timeline, Cause, Fix, Prevention", ", ".join(found) or "none")
        words = len(body.split()) - 1
        if "TODO" in body:
            fail(f"The {name.capitalize()} section of report.md still has its TODO: replace it with what happened.",
                 "your own sentences", "TODO")
        if words < 15:
            fail(f"The {name.capitalize()} section of report.md is too short to help the team (a few sentences).",
                 "15 words or more", f"{max(words, 0)} words")
        said[name] = " ".join(body.split("\n", 1)[-1].lower().split())
    if not re.search(r"\b\d{1,2}[:.]\d{2}\b", said["timeline"]):
        fail("The Timeline section has no clock time. When did each thing happen? (02:04 the alerts, and so on.)",
             "times such as 02:06", "none")
    for word, what in (("index", "the missing index"), ("transaction", "the open transaction")):
        if word not in said["cause"]:
            fail(f"There were two causes tonight, and the Cause section does not name {what}.",
                 "the open transaction and the missing index", f"no word about {what}")
    if len(set(said.values())) < 4:
        fail("Two sections of report.md say the same. Each one answers its own question: when, why, what you changed, and "
             "what stops it next time.", "four different sections", "the same text twice")


PASS["capstone_fix"] = "Recharges flow again and the History tab is fast: both causes found and fixed, without a restart."
PASS["capstone_prevent"] = "Timeouts guard the next night, and the incident is written down for the team. That is on call."
chapter("capstone", capstone_fix=capstone_fix, capstone_prevent=capstone_prevent)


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
