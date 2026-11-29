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
        fail("The column is gone, but its reports still fill the disk: dropping a column only marks it dropped, and "
             "plain VACUUM keeps the space. VACUUM FULL meters writes a fresh copy without them.",
             "about 6 MB in total", f"{total // 1024} kB in total, {toast // 1024} kB of TOAST")


PASS["page_count"] = "Pages and rows measured now, not estimated: about 117 recharges fit on one 8 kB page."
PASS["toast_size"] = "The reports are gone and their 20 MB of TOAST is back on the disk."
chapter("inside-a-table", page_count=page_count, toast_size=toast_size)


# ---------- chapter 3: never lose a recharge ----------

def wal_bytes():
    got = run_sql_file("03-wal/wal.sql")
    if not got:
        fail("wal.sql printed no rows yet. Write the query below the TODO.")
    want = rows("""SELECT userid::regrole::text, calls::text, pg_size_pretty(wal_bytes) FROM pg_stat_statements
                   ORDER BY wal_bytes DESC LIMIT 3""")
    if len(got) != 3:
        fail("Three rows: the three statements that wrote the most WAL (LIMIT 3).", 3, len(got))
    if any(len(r) != 5 for r in got):
        fail("Five columns, please: role, calls, wal, wal_per_call, query.", 5, len(got[0]))
    if [r[0] for r in got] != [w[0] for w in want] or [r[1] for r in got] != [w[1] for w in want]:
        fail("Order the statements by wal_bytes, the most first (the number, not the readable text).",
             ", ".join(f"{w[0]} ({w[1]} calls)" for w in want), ", ".join(f"{r[0]} ({r[1]} calls)" for r in got))
    for r, w in zip(got, want):
        if r[2] != w[2]:
            fail("The wal column should be pg_size_pretty(wal_bytes).", w[2], r[2])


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
        fail(f"Only {count} recharges are left. Make the page fast without deleting data (open the chapter again to "
             "rebuild the database).", ">= 1000000 recharges", count)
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
        fail("The history page still reads the whole recharges table (Seq Scan) for one meter.",
             "an index scan", f"Seq Scan, {worst:.1f} ms")
    if worst > 5.0:
        fail(f"It uses an index now, but the page takes {worst:.1f} ms.", "< 5 ms", f"{worst:.1f} ms")


def _single_statement(rel):
    text = "\n".join(l for l in learner_file(rel).read_text().splitlines() if not l.strip().startswith("--")).strip()
    text = text.rstrip().rstrip(";").strip()
    if not text:
        fail(f"{rel} has no query.")
    if ";" in text:
        fail(f"Keep one query in {rel}.")
    return text


def plan_read():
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
        fail("The answer changed: yesterday in India time had other totals." + hint, f"{want[0]} | {want[1]}", actual)
    with connect() as c:
        plan = c.execute("EXPLAIN (FORMAT JSON) " + _single_statement("05-slow-recharge/daily.sql")).fetchone()[0][0]["Plan"]
    if any(n["Node Type"] == "Seq Scan" and n.get("Relation Name") == "recharges" for n in plan_nodes(plan)):
        fail("Same answer, but the plan still reads every recharge (Seq Scan). An index on created_at cannot help when "
             "the WHERE puts created_at inside a function or a cast; compare created_at itself with a range.",
             "Index Scan using recharges_created_at_idx", "Seq Scan on recharges")


PASS["add_index"] = "The history page reads a few index pages instead of the whole table: under a millisecond."
PASS["plan_read"] = "The morning report uses the index now, with the same totals: a range on the column, not a function of it."
chapter("01-slow-checkout", add_index=add_index, plan_read=plan_read)


# ---------- chapter 6: reading plans ----------

def fix_estimate():
    with connect() as c:
        plan = c.execute("EXPLAIN (FORMAT JSON) SELECT * FROM meters WHERE substation_id = 5 AND feeder_id = 41").fetchone()[0][0]["Plan"]
    est = plan["Plan Rows"]
    stats = rows("""SELECT s.stxname, d.stxddependencies IS NOT NULL FROM pg_statistic_ext s
                    LEFT JOIN pg_statistic_ext_data d ON d.stxoid = s.oid WHERE s.stxrelid = 'meters'::regclass""")
    if not (125 <= est <= 500):
        if stats and not any(filled for _, filled in stats):
            fail(f"The statistics object {stats[0][0]} exists but is still empty: extended statistics are filled by "
                 "ANALYZE, like the ordinary ones.", "about 250 rows", f"rows={est}")
        fail("The planner still multiplies the two conditions as if they were unrelated.", "about 250 rows", f"rows={est}")


def join_plan():
    rel = "06-reading-plans/last_recharge.sql"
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


def partial_index():
    plan = _plan(REFUNDS)
    used = _used_indexes(plan)
    if not used:
        fail("The refund desk's query still reads the whole recharges table.", "an index scan", "Seq Scan")
    info = rows("""SELECT c.relname, i.indpred IS NOT NULL, pg_relation_size(c.oid) FROM pg_index i
                   JOIN pg_class c ON c.oid = i.indexrelid WHERE c.relname = ANY(%s)""", (list(used),))
    name, partial, size = info[0]
    if not partial:
        fail(f"Fast, but {name} indexes all million recharges ({size // (1024 * 1024)} MB) to serve the 4% that "
             "failed. Index only those: CREATE INDEX ... WHERE status = 'failed'. Drop the full one.",
             "a partial index, under 2 MB", f"{name}, {size // 1024} kB")
    if plan["Execution Time"] > 5:
        fail("It uses the partial index, but slowly.", "< 5 ms", f"{plan['Execution Time']:.1f} ms")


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


PASS["partial_index"] = "The refund queue has its own small index: the failed recharges only, under a megabyte."
PASS["brin_readings"] = "A few kilobytes of BRIN index find one hour among 2.88 million readings."
chapter("index-kinds", partial_index=partial_index, brin_readings=brin_readings)


# ---------- chapter 8: finding the worst query ----------

def top_query():
    got = run_sql_file("08-top-queries/top.sql")
    if not got:
        fail("top.sql printed no rows yet. Write the query below the TODO.")
    want = rows("""SELECT calls, round((100 * total_exec_time / sum(total_exec_time) OVER ())::numeric, 1)
                   FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 5""")
    if len(got) != 5:
        fail("Five rows: the five statements with the most total time (LIMIT 5).", 5, len(got))
    if any(len(r) != 5 for r in got):
        fail("Five columns, please: calls, total_ms, mean_ms, share, query.", 5, len(got[0]))
    first = [int(float(r[0])) for r in got]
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


def fix_n_plus_1():
    rel = "08-top-queries/low_balance.sql"
    got = run_sql_file(rel)
    if not got:
        fail("low_balance.sql has no query yet. Write it below the TODO.")
    _single_statement(rel)
    want = [[str(v) for v in w] for w in rows("""SELECT m.serial, c.name, c.phone, w.balance_paise FROM meters m
            JOIN consumers c ON c.id = m.consumer_id JOIN wallets w ON w.meter_id = m.id
            WHERE c.circle_id = 3 AND w.balance_paise < 5000 ORDER BY m.serial""")]
    if [r[:4] for r in got] != want:
        if len(got) != len(want):
            fail("A different number of meters than the page shows: Satara (circle 3), balance under 5000 paise.",
                 len(want), len(got))
        fail("Same meters, but not the same rows: serial, name, phone, balance_paise, ordered by serial.",
             " | ".join(want[0]), " | ".join(got[0]))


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


def partition_readings():
    _partitioned()
    oct_nov = one("""SELECT count(*) FROM readings
                     WHERE read_at >= '2026-10-01 00:00+05:30' AND read_at < '2026-12-01 00:00+05:30'""")
    if oct_nov == 0:
        fail("The partitioned table is empty: the INSERT ... SELECT failed. \"no partition of relation found for row\" "
             "with 2026-08-31 18:30:00+00 means the bounds are UTC midnights; write them in India time, with +05:30. "
             "(Open the chapter again to start from the plain table.)", OCT_NOV, 0)
    if oct_nov != OCT_NOV:
        fail("Some October or November readings are missing from the new table.", OCT_NOV, oct_nov)
    sept = one("SELECT count(*) FROM readings WHERE read_at < '2026-10-01 00:00+05:30'")
    if sept not in (0, SEPTEMBER):
        fail("September's readings are only partly there. Months in India time: write the bounds with +05:30.",
             SEPTEMBER, sept)

    def december(c):
        try:
            with c.transaction():
                c.execute("INSERT INTO readings VALUES (42, '2026-12-15 12:00+05:30', 0.4)")
            return True
        except psycopg.Error:
            return False
    if not trial(december):
        fail("A reading from 15 December has nowhere to go: create December's partition before the month starts.",
             "a December partition", "no partition of relation found for row")
    with connect() as c:
        plan = c.execute("EXPLAIN (FORMAT JSON) " + HOUR).fetchone()[0][0]["Plan"]
    scanned = {n.get("Relation Name") for n in plan_nodes(plan) if n.get("Relation Name")}
    if len(scanned) != 1:
        fail("One hour of November should read only November's partition.", "1 partition", f"{len(scanned)}: {', '.join(sorted(scanned))}")
    if not any(n["Node Type"].startswith("Bitmap") or "Index" in n["Node Type"] for n in plan_nodes(plan)):
        fail("The hour reads its whole partition: give the partitioned table chapter 7's BRIN index on read_at.",
             "a BRIN index scan", "Seq Scan")


def drop_old():
    _partitioned()
    left = one("SELECT count(*) FROM readings WHERE read_at < '2026-10-01 00:00+05:30'")
    if left:
        fail("September's readings are still in readings.", "0 rows before 1 October", f"{left} rows")

    def september(c):
        try:
            with c.transaction():
                c.execute("INSERT INTO readings VALUES (42, '2026-09-15 12:00+05:30', 0.4) RETURNING tableoid::regclass::text")
                return c.execute("SELECT tableoid::regclass::text FROM readings WHERE read_at = '2026-09-15 12:00+05:30'").fetchone()[0]
        except psycopg.Error:
            return None
    still = trial(september)
    if still:
        fail(f"{still} is still attached and still takes September readings: a DELETE emptied it (and wrote 121 MB of "
             "WAL, leaving dead rows behind). Detach and drop the partition instead.", "no September partition", still)
    total = one("SELECT count(*) FROM readings")
    if total != OCT_NOV:
        fail("October and November must stay complete.", OCT_NOV, total)
    if one("SELECT to_regclass('public.readings_old')") is not None:
        fail("Everything is in the partitioned table now: drop readings_old to free its 213 MB.", "no readings_old", "readings_old")


PASS["partition_readings"] = "readings is partitioned by month: an hour of November reads one partition, and December has a home."
PASS["drop_old"] = "September left in milliseconds: a dropped partition writes no row-by-row WAL and leaves no dead rows."
chapter("partitioning", partition_readings=partition_readings, drop_old=drop_old)


# ---------- chapter 10: money that vanishes (chapter and task ids kept from the first version of this lab) ----------

def no_negative():
    total, negative = rows("SELECT count(*), count(*) FILTER (WHERE balance_paise < 0) FROM wallets")[0]
    if total < 50000:
        fail("Wallets were deleted. Fix the balance instead (open the chapter again to rebuild them).", "50000 wallets", total)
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
            error = type(e).__name__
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
        return None

    def all_or_nothing(c):
        poor, has = c.execute("SELECT meter_id, balance_paise FROM wallets WHERE meter_id <> 1 ORDER BY balance_paise, meter_id LIMIT 1").fetchone()
        for args, why in (((poor, 1, has + 100), f"meter {poor} only has {has} paise"),
                          ((1, 50001, 500), "meter 50001 has no wallet yet (an UPDATE that matches no row is not an error: check FOUND)"),
                          ((1, 424242, 500), "meter 424242 does not exist")):
            err, b, a, nb, na, _ = call(c, *args)
            if not err:
                return f"transfer{args} succeeded, but {why}. It must fail with an error."
            if a != b or na != nb:
                return f"transfer{args} failed, but some changes stayed. All or nothing."
        return None

    problem = trial(good) or trial(all_or_nothing)
    if problem:
        fail(problem)


PASS["no_negative"] = "No wallet can go below zero, whatever any application does."
PASS["atomic_transfer"] = "Good transfers move money and log it; bad ones change nothing at all."
chapter("01-all-or-nothing", no_negative=no_negative, atomic_transfer=atomic_transfer)


# ---------- chapter 11: two recharges at once ----------

def _as(role, **kw):
    return psycopg.connect(host="db", user=role, password="labpass", dbname="gridpay", connect_timeout=5,
                           application_name="labbox-check", autocommit=True, **kw)


def _together(fn, args):
    import threading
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

    def credit(_):
        try:
            with _as("recharge_api") as c:
                c.execute("SET lock_timeout = '10s'")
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
             "balance. Lock the row when you read it (FOR UPDATE).", before + 2000, after)


def serializable_retry():
    with _as("credit_desk") as c:
        level = c.execute("SHOW default_transaction_isolation").fetchone()[0]
    if level != "serializable":
        fail("credit_desk's transactions still run at " + level + ". Make serializable that role's default.",
             "serializable", level)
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
chapter("isolation", lost_update=lost_update, serializable_retry=serializable_retry)


# ---------- chapter 12: recharges are frozen (chapter and task ids kept from the first version of this lab) ----------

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
        fail("Meter 4242's wallet is gone. Its consumer still needs it (open the chapter again to rebuild it).")
    if result == "waiting":
        fail("A recharge for meter 4242 still waits on a lock. The waiting sessions are the victims: follow blocked_by "
             "to the root, the session that blocks others and waits for nobody.", "the update finishes",
             "still waiting after 2 s")


def idle_timeout():
    import re
    settings = [r[0] for r in rows("""SELECT unnest(s.setconfig) FROM pg_db_role_setting s JOIN pg_database d ON d.oid = s.setdatabase
                                      WHERE d.datname = 'gridpay' AND s.setrole = 0""")]
    value = next((x.split("=", 1)[1] for x in settings if x.startswith("idle_in_transaction_session_timeout=")), None)
    if value is None:
        fail("The gridpay database has no idle_in_transaction_session_timeout yet.", "a timeout on the database", "none")
    m = re.fullmatch(r"(\d+)\s*(ms|s|min)?", value.strip())
    if not m:
        fail(f"Could not read the timeout {value!r}.")
    ms = int(m.group(1)) * {"ms": 1, None: 1, "s": 1000, "min": 60000}[m.group(2)]
    if ms == 0:
        fail("A timeout of 0 means no timeout at all.", "1 s to 5 min", value)
    if ms > 300_000:
        fail("That is too long: a forgotten transaction would still block recharges for minutes.", "5 min or less", value)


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


def ordered_updates():
    if one("SELECT to_regprocedure('settle(integer,integer,integer)')") is None:
        fail("There is no settle(integer, integer, integer) function. Load it with psql -f settle.sql.")
    before = dict(rows("SELECT meter_id, balance_paise FROM wallets WHERE meter_id IN (1207, 3388)"))

    def worker(args):
        try:
            with _as("postgres") as c:
                c.execute("SET deadlock_timeout = '200ms'")
                c.execute("SELECT settle(%d, %d, 100)" % args)  # literal values: the server log shows them as they are
            return None
        except psycopg.Error as e:
            return f"{e.diag.sqlstate} {str(e).splitlines()[0]}"
    try:
        results = _together(worker, [(1207, 3388), (3388, 1207)])
    finally:
        with connect() as c:
            for m, b in before.items():
                c.execute("UPDATE wallets SET balance_paise = %s WHERE meter_id = %s", (b, m))
    errs = [r for r in results if r]
    if errs:
        if any(e.startswith("40P01") for e in errs):
            fail("Two workers settling 1207 and 3388 in opposite directions still deadlock: each locks its first wallet "
                 "and waits for the other's. Lock both wallets first, ordered by meter_id.", "both settle", errs[0])
        fail(f"A settlement failed: {errs[0]}")


PASS["read_deadlock"] = "You read the deadlock report: two settle() calls on wallets 1207 and 3388, in opposite directions."
PASS["ordered_updates"] = "Settlements on the same pair now queue instead of deadlocking: every worker locks in the same order."
chapter("deadlocks", read_deadlock=read_deadlock, ordered_updates=ordered_updates)


# ---------- chapter 14: vacuum and bloat ----------

def find_bloat():
    got = run_sql_file("14-vacuum/bloat.sql")
    if not got:
        fail("bloat.sql printed no rows yet. Write the query below the TODO.")
    if any(len(r) != 6 for r in got):
        fail("Six columns, please: table_name, live, dead, dead_pct, size, last_autovacuum.", 6, len(got[0]))
    want = dict(rows("SELECT relname, n_dead_tup FROM pg_stat_user_tables"))
    names = [r[0] for r in got]
    if sorted(names) != sorted(want):
        fail("One row per table of Gridpay (pg_stat_user_tables).", ", ".join(sorted(want)), ", ".join(names))
    try:
        dead = [int(float(r[2])) for r in got]
    except ValueError:
        fail("dead should be a number (n_dead_tup).", "a number", got[0][2])
    if dead != sorted(dead, reverse=True):
        fail("Order the tables by dead row versions, the most first.", "descending dead", ", ".join(map(str, dead)))
    for r in got:
        if abs(int(float(r[2])) - want[r[0]]) > 1000:
            fail(f"The dead column for {r[0]} should be n_dead_tup.", want[r[0]], r[2])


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
             "get there within a minute or two).", "fewer than 50000 dead", dead)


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
             "(default_pool_size), then restart PgBouncer.", "10 or fewer", peak[0])
    print(f"pooler: 40 clients in {took:.1f} s, at most {peak[0]} server connections", flush=True)
    if took > 6:
        fail(f"The 40 clients needed {took:.1f} s: each kept its server connection while idle between transactions. "
             "In transaction mode a connection returns to the pool at each COMMIT (pool_mode), then restart PgBouncer.",
             "under 6 s", f"{took:.1f} s")


PASS["conn_limit"] = "The report tool can never take more than 5 connections again."
PASS["use_pooler"] = "40 clients shared at most 10 server connections through PgBouncer, each lent for one transaction."
chapter("connections", conn_limit=conn_limit, use_pooler=use_pooler)


# ---------- chapter 16: backups you have tested ----------

COUNTS = """SELECT (SELECT count(*) FROM circles), (SELECT count(*) FROM consumers), (SELECT count(*) FROM meters),
                   (SELECT count(*) FROM recharges), (SELECT count(*) FROM wallets), (SELECT sum(balance_paise) FROM wallets)"""


def _toc(rel):
    import subprocess
    p = W / rel
    if not p.is_file():
        return None
    r = subprocess.run(["pg_restore", "--list", str(p)], capture_output=True, text=True, timeout=60)
    return r.stdout if r.returncode == 0 else ""


def _db_exists(name):
    return one("SELECT count(*) FROM pg_database WHERE datname = %s", (name,), dbname="postgres") == 1


def dump_restore():
    toc = _toc("16-backups/gridpay.dump")
    if toc is None:
        fail("There is no 16-backups/gridpay.dump yet. Run pg_dump --format=custom from the chapter's folder.")
    if not toc:
        fail("gridpay.dump is not a custom-format dump that pg_restore can read. Use --format=custom (or -Fc).")
    if "TABLE DATA public recharges" not in toc:
        fail("gridpay.dump has no data for recharges: back up everything.", "TABLE DATA public recharges", "missing")
    if not _db_exists("gridpay_restore"):
        fail("There is no database gridpay_restore yet. createdb gridpay_restore, then pg_restore into it.")
    want = rows(COUNTS)[0]
    got = rows(COUNTS, dbname="gridpay_restore")[0]
    if got != want:
        fail("gridpay_restore does not hold the same rows as gridpay (circles, consumers, meters, recharges, wallets, money).",
             " | ".join(map(str, want)), " | ".join(map(str, got)))


def restore_check():
    if not _db_exists("gridpay_nightly"):
        fail("Test last night's backup first: restore /tmp/gridpay-backups/nightly.dump into a new database, gridpay_nightly.")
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


PASS["dump_restore"] = "A backup, restored into a new database, with every row and every paisa: now you know it works."
PASS["restore_check"] = "Last night's backup was tested, found to have no recharges, and the script that made it is fixed."
chapter("backups", dump_restore=dump_restore, restore_check=restore_check)


# ---------- chapter 17: point-in-time recovery ----------

def archive_on():
    base = W / "17-pitr" / "base"
    if not (base / "backup_manifest").is_file() or not (base / "PG_VERSION").is_file():
        fail("There is no base backup in 17-pitr/base yet (pg_basebackup -D base ...).", "base/backup_manifest", "missing")
    streaming = rows("""SELECT application_name, state FROM pg_stat_replication WHERE application_name = 'pg_receivewal'""")
    slots = rows("SELECT slot_name, active FROM pg_replication_slots WHERE slot_type = 'physical'")
    if not slots:
        fail("No replication slot yet: create one with pg_receivewal --create-slot, so the server keeps WAL until "
             "your archive has it.", "a physical slot named pitr", "none")
    if not streaming:
        fail("pg_receivewal is not streaming: start it in the background (setsid nohup pg_receivewal -D wal "
             "--slot=pitr ... &) and check receivewal.log.", "pg_receivewal streaming", "no WAL receiver")


def recover_point():
    log = dict(rows("SELECT action, wallets_total FROM support_log"))
    if "bulk fix done" not in log:
        fail("The accident has not happened yet: once your archive and base backup run, run night.sql.")
    want = log["before bulk fix"]
    count, total = rows("SELECT count(*), coalesce(sum(balance_paise), 0) FROM wallets")[0]
    if count == 0:
        fail("gridpay's wallets are still empty. Recover a copy to just before the DELETE on port 5433, then copy the "
             "wallets back (pg_dump --data-only --table=wallets ... | psql gridpay).", 50000, 0)
    if count != 50000 or total != want:
        fail("gridpay's wallets are back, but not as they were just before the DELETE (the support log recorded the "
             "total). Recover to a moment after 'before bulk fix' and before 'bulk fix done'.",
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
        fail("Nothing answers on your machine's port 5433. Start the replica: pg_ctl -D replica -o \"-p 5433 -c "
             "unix_socket_directories=/tmp\" -l replica.log -w start, and read replica.log.",
             "a replica on port 5433", str(e).strip().splitlines()[0][:120])


def replica_query():
    import time as _t
    with _replica() as r:
        if not r.execute("SELECT pg_is_in_recovery()").fetchone()[0]:
            fail("The server on port 5433 is not a replica: it is not in recovery. Build it with pg_basebackup -R "
                 "(which writes standby.signal and primary_conninfo).", "pg_is_in_recovery() = true", "false")
        if not rows("SELECT 1 FROM pg_stat_replication WHERE state = 'streaming' AND application_name <> 'pg_receivewal'"):
            fail("The replica is not streaming from the primary (pg_stat_replication shows no walreceiver). Read replica.log.")
        with connect() as c:
            c.execute("SELECT txid_current()")  # a small committed transaction, so there is new WAL to replay
            target = str(c.execute("SELECT pg_current_wal_flush_lsn()").fetchone()[0])
        for _ in range(50):
            if r.execute("SELECT pg_wal_lsn_diff(pg_last_wal_replay_lsn(), %s::pg_lsn) >= 0", (target,)).fetchone()[0]:
                return
            _t.sleep(0.2)
    fail("The replica did not replay the primary's latest WAL within 10 seconds.", "caught up", "behind")


def standby_feedback():
    with _replica() as r:
        value = r.execute("SHOW hot_standby_feedback").fetchone()[0]
        pending = r.execute("SELECT count(*) FROM pg_file_settings WHERE name = 'hot_standby_feedback' AND setting = 'on'").fetchone()[0]
    if value != "on":
        hint = " It is in postgresql.auto.conf: reload the replica (SELECT pg_reload_conf();)." if pending else ""
        fail("hot_standby_feedback is still off on the replica." + hint, "on", value)
    if not rows("SELECT 1 FROM pg_replication_slots WHERE slot_name = 'reports_replica' AND xmin IS NOT NULL"):
        fail("The replica's feedback has not reached the primary yet (the slot reports_replica has no xmin). Wait a few "
             "seconds and press Check again.")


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
        fail("There is no role called auditor yet.", "CREATE ROLE auditor LOGIN ...", "none")
    login, sup, createrole, createdb = info[0]
    if not login:
        fail("auditor cannot log in: create it with LOGIN and a password.", "LOGIN", "NOLOGIN")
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


def capstone_prevent():
    import re

    def setting(sql, params):
        for (cfg,) in rows(sql, params):
            k, _, v = cfg.partition("=")
            yield k, v

    def ms(value):
        m = re.fullmatch(r"(\d+)\s*(ms|s|min)?", value.strip())
        return int(m.group(1)) * {"ms": 1, None: 1, "s": 1000, "min": 60000}[m.group(2)] if m else None

    db = dict(setting("""SELECT unnest(s.setconfig) FROM pg_db_role_setting s JOIN pg_database d ON d.oid = s.setdatabase
                         WHERE d.datname = 'gridpay' AND s.setrole = 0""", None))
    t = ms(db.get("idle_in_transaction_session_timeout", "0"))
    if not t or t > 300_000:
        fail("Forgotten transactions on gridpay can still last for ever: set idle_in_transaction_session_timeout on the "
             "database (chapter 12), a minute or so.", "1 s to 5 min", db.get("idle_in_transaction_session_timeout", "none"))
    role = dict(setting("""SELECT unnest(s.setconfig) FROM pg_db_role_setting s JOIN pg_roles r ON r.oid = s.setrole
                           WHERE r.rolname = 'recharge_api'""", None))
    lt = ms(role.get("lock_timeout", "0"))
    if not lt or lt > 10_000:
        fail("A recharge that waits for a lock still hangs: set lock_timeout on the recharge_api role, a few seconds.",
             "1 ms to 10 s", role.get("lock_timeout", "none"))
    text = learner_file("20-capstone/report.md").read_text()
    sections = re.split(r"^##\s+", text, flags=re.M)[1:]
    found = {sec.splitlines()[0].strip().lower(): sec for sec in sections}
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
