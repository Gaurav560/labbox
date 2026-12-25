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
PG = dict(host="db", user="postgres", password="labpass", connect_timeout=15)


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


def connect(dbname="gridpay", options="", **kw):
    """A session of Check. It waits for a lock for 20 seconds at most (a transaction that the learner has left open would hold it up for
    ever), and what it runs does not count in pg_stat_statements, where the learner reads in chapters 3 and 8 who does the work. With
    user=... it is a plain session of that role, with exactly the settings that any new session of the role gets."""
    if "user" not in kw:
        options += " -c lock_timeout=20s -c pg_stat_statements.track=none"
    try:
        return psycopg.connect(**{**PG, **kw}, dbname=dbname, options=options.strip(), autocommit=True, application_name="labbox-check")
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


class Rows(list):
    """What a query printed: its rows, each a list of texts, and the names of its columns. For a learner's file also the statement that
    printed them, how many other results the file prints, and the columns that the task does not ask for."""

    def __init__(self, cur=None, statement=""):
        super().__init__()
        self.columns, self.statement, self.others, self.extra = [], statement, 0, []
        if cur is not None and cur.description is not None:
            self.columns = [d.name.lower() for d in cur.description]
            self.extend(["" if v is None else str(v) for v in row] for row in cur.fetchall())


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


# psql's own commands stand on lines that begin with a backslash. These change what the learner sees, or where psql is, and the SQL answers
# the same without them: \timing on, \x, a heading with \echo, \set ON_ERROR_STOP on, \dt+ to compare, \! clear. Check leaves them out.
ASIDE = re.compile(r"\s*\\(?:(?:timing|x|a|t|H|f|C|pset|echo|qecho|warn|set|unset|conninfo|encoding|errverbose|o|q|cd|l\+?|z|d[a-zA-Z]*\+?|"
                   r"s[fv]\+?)(?:\s[^\\]*)?|!.*|c(?:onnect)?(?:\s+(?:gridpay|-))?\s*)")


def sql_text(rel):
    """The SQL of a learner's file. In psql, \\g and \\gx end a statement as a semicolon does."""
    lines = learner_file(rel).read_text(encoding="utf-8-sig", errors="replace").splitlines()
    return "\n".join("" if ASIDE.fullmatch(line) else re.sub(r"\\gx?\s*$", ";", line) for line in lines)


def slip(text, error):
    """What an SQL error means when it comes from one of the usual slips; empty for the others."""
    code = re.sub(r"--[^\n]*", "", text)
    column = re.search(r'column "([^"]+)" does not exist', error)
    near = re.search(r'syntax error at or near "([^"]+)"', error)
    word = near[1] if near else ""
    if column and f'"{column[1]}"' in code:
        return f" Double quotes mark the name of a column or a table. A text goes into single quotes: '{column[1]}'."
    if word in ("psql", "cd", "PGUSER", "$"):
        return " That is a command for the terminal. The file holds only the SQL: no psql, and no quotes round the query."
    if word == ":" and re.search(r"(?<!:):['\"]?[A-Za-z_]", code):
        return " The colon marks a variable of psql, and Check sends the file to the server without psql. Write the value itself in its place."
    if word and re.search(r";\s*" + re.escape(word), code) and word.upper() in (
            "FROM", "WHERE", "AND", "GROUP", "HAVING", "ORDER", "LIMIT", "UNION", "JOIN"):
        return f" A semicolon ends the query, and here one stands in front of {word}. Only the last line needs one."
    if word and re.search(r",\s*" + re.escape(word), code):
        return f" There is a comma too many in front of {word}."
    return ""


# What a file says about transactions is left out: Check runs the file inside one of its own, and takes that one back.
FRAME = re.compile(r"(begin|start|commit|end|rollback|abort|savepoint|release|set\s+((local|session)\s+)?(transaction|characteristics))\b", re.I)
QUERY = re.compile(r"\(|(select|with|values|table)\b", re.I)


def run_statements(c, rel, change=lambda statement: statement):
    """Runs a learner's file as psql -f does, one statement after the other, and returns what its queries print. A plan that was asked for
    beside the report (EXPLAIN) is left out."""
    todo = [s for s in statements(sql_text(rel)) if not FRAME.match(s)]
    if any(QUERY.match(s) for s in todo):
        todo = [s for s in todo if not re.match(r"explain\b", s, re.I)]
    printed = []
    for statement in todo:
        cur = c.execute(change(statement))
        if cur.description is not None:
            printed.append(Rows(cur, statement))
    return printed


def pick(printed, names):
    """The report among the results of a file: the last one that has the task's columns. Without their names, the last with as many columns."""
    fits = ([r for r in printed if names and set(names) <= set(r.columns)] or [r for r in printed if len(r.columns) == len(names)] or printed)
    if not fits:
        return Rows()
    fits[-1].others = len(printed) - 1
    return fits[-1]


def run_sql_file(rel, names=()):
    """Runs the SQL of a learner's .sql file, read-only, and returns the rows of its report as lists of texts (pick() says which result
    that is). The SQL goes to the server through psycopg, without psql, so nothing in the file runs in this checker."""
    text = sql_text(rel)
    own = next((line.strip() for line in text.splitlines() if line.lstrip().startswith("\\")), None)
    if own:
        fail(f"{rel} has a command of psql that Check cannot follow: {own[:60]}. Use that one in your terminal. The file needs only the SQL.")
    # Read-only and the time limit come with the connection, not from a SET: a file that lists settings (chapter 4) must see
    # here what it shows in the learner's own psql.
    with connect(options="-c default_transaction_read_only=on -c statement_timeout=20s") as c:
        try:
            with c.transaction():
                printed = run_statements(c, rel)
                raise Rollback
        except Rollback:
            return pick(printed, names)
        except errors.ReadOnlySqlTransaction:
            fail(f"{rel} tried to change something; this file should only read.")
        except errors.LockNotAvailable:
            raise
        except errors.QueryCanceled:
            fail(f"{rel} had not finished after 20 seconds, so Check stopped it. Run it yourself with psql -f, and look at its plan: does it read a "
                 "big table again and again? If it is quick for you, the computer was only busy: press Check again.")
        except psycopg.Error as e:
            said = str(e).splitlines()[0]
            fail(f"{rel} stops with an error: {said}." + (slip(text, said) or " Run it yourself with psql -f and read the message."))


def in_order(got, names):
    """A task names its columns; it does not say in which order they stand, and a column or two more do no harm (SELECT * is another matter).
    When all the names are there, this puts the rows into the task's order, so that each check can go by the place, and notes the others."""
    if got.columns != names and set(names) <= set(got.columns) and len(got.columns) <= len(names) + 3:
        at = [got.columns.index(n) for n in names]
        got.extra = [n for i, n in enumerate(got.columns) if i not in at]
        got[:] = [[row[i] for i in at] for row in got]
        got.columns = list(names)
    return got


def answer_of(rel, names):
    """The report of a learner's file, its columns in the task's order."""
    return in_order(run_sql_file(rel, names), names)


def plan_of(rel, got, how="FORMAT JSON"):
    """The plan of the query behind a report. The settings that the file makes in front of it (SET timezone, SET work_mem) hold here too."""
    with connect() as c, c.transaction():
        c.execute("SET LOCAL statement_timeout = '30s'")
        for statement in statements(sql_text(rel)):
            if statement == got.statement:
                break
            if re.match(r"(set|reset)\b", statement, re.I) and not FRAME.match(statement):
                c.execute(statement)
        return c.execute(f"EXPLAIN ({how}) {got.statement}").fetchone()[0][0]


def tidy(*notes):
    """The end of a pass message: what could be better in an answer that does its job."""
    notes = [n for n in notes if n]
    return f"{'One thing' if len(notes) == 1 else 'Some things'} could be better: {'; '.join(notes)}." if notes else None


def beside(rel, got):
    """For tidy(): what the file prints and the task does not ask for."""
    more = f"the task does not ask for the column{'s' if len(got.extra) > 1 else ''} {', '.join(got.extra)}" if got.extra else None
    others = f"{rel.rsplit('/', 1)[-1]} prints something else as well, and a report is easier to read alone" if got.others else None
    return more, others


def well_named(got, names, example):
    """The last look at a report whose values are right: does each column have the name that the task gives it?"""
    if got.columns != names:
        fail("Every value is right. Only the names of the columns are not the ones that the task lists. AS gives a column its "
             f"name: {example}.", ", ".join(names), ", ".join(got.columns))


def name_remark(got, names):
    """The same where the names are no part of the job: the answer passes, and tidy() says what could be better."""
    odd = [n for n, mine in zip(names, got.columns) if n != mine]
    return f"the task calls {'one column' if len(odd) == 1 else 'the columns'} {', '.join(odd)}, and AS gives a column its name" if odd else None


TOKEN = re.compile(r"""\b[eE]'(?:[^'\\]|''|\\.)*'|'(?:[^']|'')*'|"(?:[^"]|"")*"|\$(\w*)\$.*?\$\1\$|--[^\n]*|/\*.*?\*/|;""", re.S)


def statements(text):
    """The statements of an SQL text without its comments. A semicolon in quotes or in a comment ends nothing."""
    out, at = [""], 0
    for token in TOKEN.finditer(text):
        out[-1] += text[at:token.start()]
        at = token.end()
        if token[0] == ";":
            out.append("")
        else:
            out[-1] += " " if token[0].startswith(("--", "/*")) else token[0]
    out[-1] += text[at:]
    return [s.strip() for s in out if s.strip()]


def another_night(rel, change, reference, names):
    """Some answers are right only tonight: rows that are typed in, or an order that nobody asked for and that happens to fit.
    So the learner's file runs once more after a small change to the data, in a transaction that is rolled back. Returns the
    learner's rows and those of the reference query, or None if that was not possible (somebody holds a lock): then the first
    look has to do. Keep the change small, or make it in a temporary copy: rows that were inserted and rolled back still fill
    the table's file."""
    def look(c):
        c.execute(change)
        want = Rows(c.execute(reference))
        c.execute("SET LOCAL transaction_read_only = on")
        printed = run_statements(c, rel, lambda s: s.replace("pg_catalog.", ""))  # a change may put a copy in front of a system view
        return in_order(pick(printed, names), names), want
    try:
        return trial(look)
    except psycopg.Error:
        return None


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


def _not_in_force(rel, setting, role, owner="the role"):
    """Why a new session of this role does not have a setting: what the server has stored, and what the learner's file says."""
    said, name = " ; ".join(statements(sql_text(rel))).lower(), rel.rsplit("/", 1)[-1]
    where = rows("""SELECT d.datname FROM pg_db_role_setting s JOIN pg_database d ON d.oid = s.setdatabase
                    WHERE s.setrole = %s::regrole AND d.datname <> 'gridpay' AND array_to_string(s.setconfig, ',') LIKE %s""",
                 (role, f"%{setting}=%"))
    for_roles = re.findall(rf'alter (?:role|user) "?(\w+)"? [^;]*\bset {setting}\b', said)
    if where:
        return f" {role} has the setting only in the database {where[0][0]}, and works in gridpay."
    if owner == "the database" and "idle_session_timeout" in said and setting not in said:
        return (" idle_session_timeout is another setting: it ends every session that is idle for long, the app's pool too. The one for forgotten "
                "transactions has in_transaction in its name.")
    elsewhere = [d for d in re.findall(rf'alter database "?(\w+)"? set {setting}\b', said) if d != "gridpay"]
    if elsewhere:
        return f" The statement in {name} is for the database {elsewhere[0]}, and the sessions work in gridpay."
    if re.search(rf"\b{setting}\s*(=|to)\s*'?0\b", said):
        return " 0 means no limit at all."
    if for_roles and not {role, "all", "current_user"} & set(for_roles):
        return f" The statement in {name} is for {for_roles[0]}, and not for {role if owner == 'the role' else 'every session on gridpay'}."
    if re.search(rf"(^|; )set (session |local )?({setting}|characteristics|transaction)\b|set_config\('{setting}'", said) and "alter " not in said:
        return f" The SET in {name} lasts only for the psql that runs the file. The setting must belong to {owner}."
    if re.search(rf"alter (role|user|database|system) [^;]*\bset {setting}\b", said):
        return f" {name} has a statement for it: run the file, and read what psql answers. An error there is the reason."
    return ""


def _take_back(setting, source, role):
    """The statement that removes a setting from where a new session of this role gets it."""
    return {"database": f"ALTER DATABASE gridpay RESET {setting};", "global": f"ALTER ROLE ALL RESET {setting};",
            "user": f"ALTER ROLE {role} RESET {setting};", "database user": f"ALTER ROLE {role} IN DATABASE gridpay RESET {setting};",
            }.get(source, f"ALTER SYSTEM RESET {setting}; and SELECT pg_reload_conf();")


def in_function(rel, name, fn):
    """A task whose answer is a function: when it fails and the file is newer than what the database runs, say so."""
    def check():
        try:
            return fn()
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
    for _ in range(30):  # a job that lost its connection reconnects after 3 seconds, or later on a busy computer
        found = rows("""SELECT state, backend_start FROM pg_stat_activity
                        WHERE datname = 'gridpay' AND application_name = 'statement-export'
                        ORDER BY state = 'active' DESC, backend_start""")
        if found:
            break
        time.sleep(0.5)
    if not found:
        fail("The statement export has no session at all right now. Wait a few seconds and press Check again.")
    state, started = found[0]
    # The setup opens the export's session last, a moment after the others: seconds later means that it came back.
    last = one("SELECT max(backend_start) FROM pg_stat_activity WHERE application_name IN ('recharge-api', 'meter-feed')")
    restarted = last is not None and (started - last).total_seconds() > 2
    left = dict(rows("""SELECT application_name, count(*) FROM pg_stat_activity WHERE datname = 'gridpay'
                        AND application_name IN ('recharge-api', 'meter-feed') GROUP BY 1"""))
    if left.get("recharge-api", 0) < 6 or left.get("meter-feed", 0) < 2:
        fail(("The export is quiet, but sessions" if state == "idle" else "Sessions") + " of the recharge API or the meter feed "
             "were ended as well, and they had done nothing wrong. They do not come back by themselves here. " + AGAIN,
             "6 recharge-api, 2 meter-feed", f"{left.get('recharge-api', 0)} recharge-api, {left.get('meter-feed', 0)} meter-feed")
    if state == "active" and restarted:
        fail("The export is running again from the start: its whole session was ended (pg_terminate_backend), and this "
             "job reconnects after a lost connection. Stop only its query, with pg_cancel_backend.",
             "the export idle after a cancel", "active again, on a new connection")
    if state == "active":
        fail("The statement export's query is still running. Find its pid in pg_stat_activity and cancel that query.",
             "state idle", "state active")
    if state != "idle":
        fail("The export session should be idle after its query was cancelled.", "idle", state)


SIZES = """SELECT relname, pg_size_pretty(pg_relation_size(oid)), pg_size_pretty(pg_indexes_size(oid)),
                  pg_size_pretty(pg_total_relation_size(oid)), pg_relation_size(oid), pg_indexes_size(oid),
                  pg_total_relation_size(oid), pg_size_pretty(pg_table_size(oid)),
                  pg_size_pretty(pg_relation_size(oid) + pg_indexes_size(oid))
           FROM pg_class WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace
           ORDER BY pg_total_relation_size(oid) DESC"""


def size_report():
    rel, names = "01-on-call/sizes.sql", ["table_name", "table_size", "indexes_size", "total_size"]
    got = answer_of(rel, names)
    want = rows(SIZES)
    if not got:
        fail("sizes.sql printed no rows yet. Write the query below the TODO.")
    listed, tables = [r[0].removeprefix("public.") for r in got], [w[0] for w in want]
    if sorted(listed) != sorted(tables):
        more, why = set(listed) - set(tables), ""
        if set(tables) <= set(listed):
            why = (" Postgres's own catalogs are in your list as well. Gridpay's tables are the ones in the schema public: "
                   "relnamespace = 'public'::regnamespace." if any(n.startswith("pg_") for n in more) else
                   " Your list has more than the tables: pg_class has a row for every index and every sequence as well. "
                   "relkind 'r' marks a table.")
        fail("Each row should start with a table's name, one row per table of Gridpay." + why,
             ", ".join(sorted(tables)), ", ".join(listed))
    if any(len(r) != 4 for r in got):
        fail("Four columns, please: table_name, table_size, indexes_size, total_size.", 4, len(got[0]))
    if any(v.isdigit() for r in got for v in r[1:]):
        fail("Right numbers for a program. Nandini reads them herself: pg_size_pretty(...) round each size turns "
             f"{want[0][6]} into {want[0][3]}.", " | ".join(want[0][1:4]), " | ".join(got[0][1:]))
    if listed != tables:
        as_text = [r[0] for r in rows("""SELECT relname FROM pg_class WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace
                                         ORDER BY pg_size_pretty(pg_total_relation_size(oid)) DESC""")]
        own = {w[0]: w[4] for w in want}
        if listed == as_text:
            why = (" You ordered by the readable text, and Postgres compares text letter by letter: '6040 kB' counts as bigger "
                   "than '18 MB', because 6 is higher than 1. Order by pg_total_relation_size(...) itself, the number.")
        elif listed == tables[::-1]:
            why = " Yours starts with the smallest: by itself, ORDER BY goes from small to big. DESC turns it round."
        elif [own[n] for n in listed] == sorted(own.values(), reverse=True):
            why = (" By the table's own data alone, meters and consumers are equal. The task asks for the total size: order by "
                   "pg_total_relation_size(...).")
        else:
            why = " Does your query end with an ORDER BY? It should name pg_total_relation_size(...), the number, and DESC."
        fail("The biggest table by its total size should come first." + why, ", ".join(tables), ", ".join(listed))
    for r, (name, table, indexes, total, _, _, _, with_helpers, added_up) in zip(got, want):
        if r[1:3] == [indexes, table] and table != indexes:
            fail(f"The two sizes of {name} stand the wrong way round. table_size is the table's own data (pg_relation_size), "
                 "indexes_size its indexes (pg_indexes_size).", f"{table} | {indexes}", " | ".join(r[1:3]))
        if r[3] != total:
            fail(f"total_size for {name} should be {total}: " + (
                 "the table and its indexes together are a little less, because every table has small helper files as well. "
                 "pg_total_relation_size(...) counts everything." if r[3] == added_up else
                 "pg_total_relation_size(...) measures everything, data and indexes together."), total, r[3] or "nothing")
        if r[1] != table:
            fail(f"table_size for {name} should be {table}, the table's own data: pg_relation_size(...) measures it." + (
                 " (pg_table_size counts the small helper files as well.)" if r[1] == with_helpers else ""), table, r[1] or "nothing")
        if r[2] != indexes:
            fail(f"indexes_size for {name} should be {indexes}: pg_indexes_size(...) measures it.", indexes, r[2] or "nothing")
    # Tonight the order by the indexes' size fits as well, by luck: consumers and wallets have indexes of the same size. With one
    # more index of 2 MB, wallets is third by its total size, second by its indexes and fourth by its own data.
    again = another_night(rel, "CREATE INDEX ON wallets (balance_paise, updated_at, meter_id)", SIZES, names)
    if again:
        now, right = again
        if now == got:
            fail("The numbers are typed in, so your report says the same every night. Check gave wallets one more index "
                 "(and took it away again), and sizes.sql did not notice. Let the query measure: SELECT ... FROM pg_class.",
                 "sizes that are measured", "the same rows as before")
        if [r[0].removeprefix("public.") for r in now] != [r[0] for r in right]:
            fail("The order is right tonight, but by luck. Check gave wallets one more index (and took it away again), and then your "
                 "report did not go by the total size. Order by pg_total_relation_size(...), the biggest first.",
                 ", ".join(r[0] for r in right), ", ".join(r[0] for r in now))
    order = _asks_for_order(got, "pg_total_relation_size(oid) DESC")
    well_named(got, names, "pg_size_pretty(...) AS table_size")
    return tidy(*beside(rel, got), order)


PASS["find_sessions"] = "The runaway export's query is cancelled and its session kept: the gentle tool first."
PASS["size_report"] = "A size report, biggest first, with the table, its indexes and the total."
chapter("on-call", find_sessions=find_sessions, size_report=size_report)


# ---------- chapter 2: inside a table ----------

PAGES = """SELECT t AS table_name, pg_relation_size(t) / 8192 AS pages, n AS rows, round(n * 8192.0 / pg_relation_size(t), 1) AS rows_per_page
           FROM (SELECT 'recharges' AS t, count(*) AS n FROM recharges UNION ALL SELECT 'meters', count(*) FROM meters) AS x"""


def _numbers(values):
    """Texts as numbers, so that 3029100.00 is the same as 3029100. None when one of them is no number."""
    try:
        return [float(v) for v in values]
    except (TypeError, ValueError):
        return None


def page_count():
    rel, names = "02-inside-a-table/pages.sql", ["table_name", "pages", "rows", "rows_per_page"]
    got = answer_of(rel, names)
    if not got:
        fail("pages.sql printed no rows yet. Write the query below the TODO.")
    by = {r[0].removeprefix("public."): r for r in got}
    for table in ("recharges", "meters"):
        if table not in by:
            fail(f"One row should start with {table}." + (" Two SELECTs give two results; UNION ALL joins them into one." if len(got) == 1 else ""),
                 "recharges and meters", ", ".join(by) or "nothing")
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
        if not re.fullmatch(r"\d+\.\d", r[3].strip()):
            fail(f"rows_per_page for {table} is right, and the task wants it with one decimal: round(..., 1).", want, r[3])

    # The same file while recharges has 2,000 rows less: numbers that are typed in, and the server's own counters, stand still. (A
    # DELETE, because an INSERT makes the table's file longer even when it is rolled back, and here the learner counts its pages.)
    again = another_night(rel, "DELETE FROM recharges WHERE id <= 2000", PAGES, names)
    if again:
        now = {r[0].removeprefix("public."): r for r in again[0]}.get("recharges", [""] * 4)
        right = next(r for r in again[1] if r[0] == "recharges")
        if _numbers(now[1:3]) != _numbers(right[1:3]):  # as numbers: 1746.0000 pages are 1746 pages
            fail("Right tonight, but not counted by your query. Check took 2,000 recharges away for a moment (and put them back), and pages.sql "
                 "did not notice. The task asks for numbers that are measured now: pg_relation_size(...) and count(*).",
                 f"{right[1]} pages, {right[2]} rows", f"{now[1]} pages, {now[2]} rows")
    well_named(got, names, "count(*) AS rows")
    whole = all(v.isdigit() for t in ("recharges", "meters") for v in by[t][1:3])
    return tidy(*beside(rel, got), None if len(got) == 2 else "the task asks for two rows, recharges and meters, and yours has more",
                None if whole else "pages and rows are whole numbers, and yours show digits behind the point: round(...) takes them away")


def toast_size():
    cols = [r[0] for r in rows("""SELECT attname FROM pg_attribute WHERE attrelid = 'meters'::regclass
                                  AND attnum > 0 AND NOT attisdropped""")]
    if one("SELECT count(*) FROM meters") != 50000:
        fail("meters should still have its 50,000 rows: only the reports go.", 50000, one("SELECT count(*) FROM meters"))
    if "diagnostics" in cols:
        fail("meters still has its diagnostics column.", "no diagnostics column", "diagnostics is there")
    kept = {r[0] for r in rows("""SELECT contype::text || CASE WHEN confrelid = 'meters'::regclass THEN ' to meters' ELSE '' END FROM pg_constraint
                                  WHERE conrelid = 'meters'::regclass OR confrelid = 'meters'::regclass""")}
    lost = [name for kind, name in (("p", "its primary key"), ("u", "the rule that a serial is unique"), ("f", "the reference to its consumer"),
                                    ("f to meters", "the references that recharges and wallets make to it")) if kind not in kept]
    if lost:
        fail(f"The space is back, but the new meters has lost {' and '.join(lost)}: CREATE TABLE ... AS copies the rows and nothing else. REPACK "
             "keeps all of it. " + AGAIN, "the same table, only smaller", f"without {', '.join(lost)}")
    total = one("SELECT pg_total_relation_size('meters')")
    toast = one("SELECT pg_relation_size(reltoastrelid) FROM pg_class WHERE relname = 'meters'")
    if toast > 1024 * 1024 or total > 10 * 1024 * 1024:
        what = ("its reports still fill the disk: dropping a column only marks it dropped, and plain VACUUM keeps the space."
                if toast > 1024 * 1024 else
                "the main file is twice as big as it must be: an UPDATE of every row left the old versions behind, and plain "
                "VACUUM keeps their space.")
        packs = any(re.match(r"repack\b|vacuum\b.*\bfull\b", s, re.I | re.S) for s in statements(sql_text("02-inside-a-table/reclaim.sql")))
        fail(f"The column is gone, but {what} REPACK writes a fresh copy of meters without them (older name: VACUUM FULL)." + (
             " Your file has such a statement: it has to name meters, stand behind DROP COLUMN, and psql must answer without an error."
             if packs else ""), "about 6 MB in total", f"{total // 1024} kB in total, {toast // 1024} kB of TOAST")
    sql = " ; ".join(statements(sql_text("02-inside-a-table/reclaim.sql")))
    measured, shown = len(re.findall(r"\bpg_(?!size_)\w*_size\s*\(", sql, re.I)), _printed_by("02-inside-a-table/reclaim.sql")
    sizes = rows("""SELECT s::text, pg_size_pretty(s) FROM unnest(ARRAY[pg_relation_size('meters'), pg_total_relation_size('meters'),
                    (SELECT pg_relation_size(reltoastrelid) FROM pg_class WHERE oid = 'meters'::regclass)]) AS s""")
    if measured < 3 and not all(shown & set(size) for size in sizes):  # one function can print more than one of them
        fail("The space is back. Now let reclaim.sql prove it: at its end, print the size of the main file, of its TOAST table, "
             "and the total.", "three sizes at the end of reclaim.sql", f"{measured or 'no'} size function{'s' if measured > 1 else ''} in the file")


def _printed_by(rel):
    """All the values that the queries of a file print. A query that stops with an error prints nothing."""
    seen = set()
    for statement in statements(sql_text(rel)):
        if QUERY.match(statement):
            try:
                seen |= {v.strip() for row in trial(lambda c: Rows(c.execute(statement))) for v in row}
            except psycopg.Error:
                pass
    return seen


PASS["page_count"] = "Pages and rows measured now, not estimated: about 117 recharges fit on one 8 kB page."
PASS["toast_size"] = "The reports are gone and their 20 MB of TOAST is back on the disk."
chapter("inside-a-table", page_count=page_count, toast_size=toast_size)


# ---------- chapter 3: never lose a recharge ----------

WAL = """SELECT userid::regrole::text AS role, calls, pg_size_pretty(wal_bytes) AS wal, wal_bytes / calls AS wal_per_call,
                left(query, 60) AS query, query AS whole FROM pg_stat_statements ORDER BY wal_bytes DESC LIMIT 3"""


def _first_60(mine, whole):
    """Are these the first 60 characters of a statement? Written on one line, without its line breaks, they are as good."""
    plain, own = " ".join(whole.split()), " ".join(mine.split())
    return mine == whole[:60] or (plain.startswith(own) and len(mine) <= 60 and (len(mine) >= 55 or own == plain))


def wal_bytes():
    rel, names = "03-wal/wal.sql", ["role", "calls", "wal", "wal_per_call", "query"]
    got = answer_of(rel, names)
    if not got:
        fail("wal.sql printed no rows yet. Write the query below the TODO.")

    def compare(got, want, first=""):
        if len(got) != 3:
            fail(first + "Three rows: the three statements that wrote the most WAL (LIMIT 3).", 3, len(got))
        if any(len(r) != 5 for r in got):
            fail("Five columns, please: role, calls, wal, wal_per_call, query.", 5, len(got[0]))
        if [r[1] for r in got] == [w[1] for w in want] and [r[0] for r in got] != [w[0] for w in want]:
            fail("The right three statements, in the right order. The role column should hold the name of each role, and userid is "
                 "its number: userid::regrole turns one into the other.", ", ".join(w[0] for w in want),
                 ", ".join(r[0] or "nothing" for r in got))
        if [r[0] for r in got] != [w[0] for w in want] or [r[1] for r in got] != [w[1] for w in want]:
            fail(first + "Order the statements by wal_bytes, the most first (the number, not the readable text, and not the bytes per call).",
                 ", ".join(f"{w[0]} ({w[1]} calls)" for w in want), ", ".join(f"{r[0]} ({r[1]} calls)" for r in got))
        for r, w in zip(got, want):
            if r[2] != w[2]:
                fail(first + "The wal column should be pg_size_pretty(wal_bytes).", w[2], r[2])
            if not re.fullmatch(r"\d+", r[3]) or abs(int(r[3]) - float(w[3])) > 1:
                fail(first + f"wal_per_call for {w[0]} should be wal_bytes / calls, as a whole number.", round(float(w[3])), r[3] or "nothing")
            if not _first_60(r[4], w[5]):
                fail("The query column should hold the first 60 characters of the statement: left(query, 60).", w[4], r[4] or "nothing")
    with connect() as c:
        compare(got, Rows(c.execute(WAL)))
    # The same file on another night: a statement of recharge_api has run 40,000 times and written 60 MB. (A copy of the statistics.)
    again = another_night(rel, """CREATE TEMP TABLE pg_stat_statements AS SELECT * FROM public.pg_stat_statements;
                                  UPDATE pg_stat_statements SET calls = 40000, wal_bytes = 62914560 WHERE ctid = (
                                    SELECT ctid FROM pg_stat_statements WHERE userid = 'recharge_api'::regrole ORDER BY wal_bytes DESC LIMIT 1)""",
                          WAL, names)
    if again:
        compare(*again, "Right for tonight, and not for another night: Check ran the file with a copy of the statistics in which the recharges had "
                "written the most. ")
    order = _asks_for_order(got, "wal_bytes DESC")
    well_named(got, names, "userid::regrole AS role")
    return tidy(*beside(rel, got), order)


def commit_setting():
    rel, setting = "03-wal/durability.sql", "synchronous_commit"
    said = " ; ".join(statements(sql_text(rel))).lower()
    db_level = rows("""SELECT unnest(s.setconfig) FROM pg_db_role_setting s JOIN pg_database d ON d.oid = s.setdatabase
                       WHERE d.datname = 'gridpay' AND s.setrole = 0""")
    api = _source("recharge_api", setting)[0]
    if any(r[0] == "synchronous_commit=off" for r in db_level):
        if api == _source("billing", setting)[0] == "on":
            fail("Recharges and billing are durable now. But the setting of the database is still there, so every role without a setting of its own "
                 "gets off, and the next application that handles money as well. The task leaves that to the meter feed alone: take it away from "
                 "the database, and give it to the role meter_feed.", "off for meter_feed only", "off for the whole database")
        auto = one("SELECT count(*) FROM pg_file_settings WHERE name = 'synchronous_commit' AND applied")
        hint = (" ALTER SYSTEM changes the server's default, but a setting on the database wins over it." if auto else
                " durability.sql has a statement for it: run the file, and read what psql answers." if "alter database" in said else "")
        fail("The gridpay database still sets synchronous_commit = off for everyone." + hint,
             "recharge_api: on", f"recharge_api: {api}")
    for role in ("recharge_api", "billing"):
        value, source = _source(role, setting)
        if value != "on":
            fail(f"Recharges and billing move money: their sessions must commit with synchronous_commit = on, and a new session of {role} has "
                 f"{value}. Take that setting back: {_take_back(setting, source, role)}", f"{role}: on", f"{role}: {value}")
    feed = _source("meter_feed", setting)[0]
    if feed != "off":
        fail("The meter feed may keep its speed: set synchronous_commit = off on its role (ALTER ROLE meter_feed ...)." + (
             _not_in_force(rel, setting, "meter_feed") if feed == "on" else f" With {feed} it still waits for the disk at every COMMIT."),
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


def _size(kb):
    return f"{kb // 1024} MB" if kb % 1024 == 0 else f"{kb:,} kB"


def work_mem_fix():
    with connect() as c:
        everyone, source = c.execute("SELECT setting::int, source FROM pg_settings WHERE name = 'work_mem'").fetchone()
    if source == "user":
        fail(f"Your own role, postgres, has {_size(everyone)} now. The statement is run by the role reports: that one needs the "
             "setting. Take yours back with ALTER ROLE postgres RESET work_mem;", "work_mem on the role reports", "on postgres")
    if everyone != 4096:
        undo = {"database": "ALTER DATABASE gridpay RESET work_mem;", "global": "ALTER ROLE ALL RESET work_mem;",
                "database user": "ALTER ROLE postgres IN DATABASE gridpay RESET work_mem;"}.get(source, "")
        fail("work_mem changed for every session, not just reports. It is per sort, per connection: with 100 connections, a big "
             f"value everywhere can run the server out of memory. Take it back ({undo or 'see pg_settings.source'}) and set it "
             "on the role reports.", "4 MB for everyone else", _size(everyone))
    for_all = one("SELECT count(*) FROM pg_file_settings WHERE name = 'work_mem' AND sourcefile LIKE '%auto.conf'")
    with connect(user="reports") as c:
        mine, source = c.execute("SELECT setting::int, source FROM pg_settings WHERE name = 'work_mem'").fetchone()
        if mine < 4096:
            fail(f"reports has {_size(mine)} now, less than before: for work_mem a number without a unit means kB. Write the unit, "
                 "in quotes: '32MB'.", "a value in MB", _size(mine))
        if mine == 4096 and for_all:
            fail("ALTER SYSTEM wrote work_mem into postgresql.auto.conf, but this server is started with -c work_mem=4MB "
                 "on its command line, which wins (pg_settings says source: command line). And for every session it "
                 "would be risky anyway. Undo it with ALTER SYSTEM RESET work_mem, and set it on the reports role.",
                 "work_mem on the reports role", "ALTER SYSTEM")
        if mine == 4096:
            fail("A new session of reports still starts with a work_mem of 4 MB, so the statement's sorts go to disk." + (
                 _not_in_force("04-configuration/memory.sql", "work_mem", "reports") or
                 " Give the role a setting of its own (chapter 3 did that for meter_feed)."), "more than 4 MB for reports", "4 MB")
        if mine > 256 * 1024:
            fail("That is more than a quarter of the server's 1 GB, for one sort. Give reports what the plan needs, with some room.",
                 "16MB to 256MB", _size(mine))
        plan = c.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + STATEMENT).fetchone()[0][0]["Plan"]
    sorts = [n for n in plan_nodes(plan) if n.get("Sort Method")]
    spills = [n for n in sorts if n["Sort Method"].startswith("external")]
    if spills:
        which = "every sort still goes" if len(spills) == len(sorts) else "one sort still goes"
        stronger = (" (It comes from ALTER ROLE reports IN DATABASE gridpay, which wins over a setting of the role alone: RESET the "
                    "one that you do not want.)" if source == "database user" else "")
        fail(f"reports has {_size(mine)} now, and that is not enough: {which} to disk (external merge). Try a bigger value on one "
             "connection, as the lesson does with PGOPTIONS." + stronger,
             "quicksort in memory", f"external merge with {_size(mine)}")
    most = max((n["Sort Space Used"] for n in sorts), default=0)
    if most > 0.9 * mine:  # measured with the rows of a month of 31 days: 12 and 13 MB spill, 14 MB holds both sorts
        fail(f"Both sorts fit, but only just: the bigger one takes {most:,} of the {mine:,} kB. Next month there are more rows, and "
             "it goes to disk again. The task asks for some room.", f"clearly more than {most:,} kB", f"{mine:,} kB")
    return tidy(for_all and "ALTER SYSTEM has left work_mem in postgresql.auto.conf. The command line wins over it here, but a server that is started "
                "without that line would give the big value to every session (ALTER SYSTEM RESET work_mem; takes it out)")


CHANGED = """SELECT name, setting, unit, source FROM pg_settings
             WHERE source NOT IN ('default', 'client', 'session', 'override') ORDER BY source, name"""


def setting_source():
    rel, names = "04-configuration/settings.sql", ["name", "setting", "unit", "source"]
    got = answer_of(rel, names)
    if not got:
        fail("settings.sql printed no rows yet. Write the query below the TODO.")
    if any(len(r) != 4 for r in got):
        fail("Four columns, please: name, setting, unit, source.", 4, len(got[0]))
    with connect() as c:
        want = Rows(c.execute(CHANGED))
    said, listed, right = " ".join(statements(sql_text(rel))).lower(), [r[0] for r in got], [w[0] for w in want]
    if "pg_file_settings" in said and "pg_settings" not in said:
        fail("pg_file_settings shows what stands in the files. The question is what the server uses, and where each value comes from: "
             "that is in pg_settings.", "pg_settings", "pg_file_settings")
    by_value = ("" if "boot_val" not in said else " You compare values with boot_val. A file may set the very value that is the default "
                "(max_connections = 100 stands in postgresql.conf), and Postgres works out some values by itself. The column source "
                "says where a value comes from.")
    own = {"statement_timeout", "default_transaction_read_only", "lock_timeout", "pg_stat_statements.track"}  # Check's own connection made these
    extra = set(listed) - set(right) - own
    if extra:
        fail("Leave out the settings your own connection made (sources client and session), those that Postgres overrides, and the "
             "defaults." + by_value, "only settings made by the server's files, its command line, a database or a role",
             ", ".join(sorted(extra)))
    missing = [w for w in want if w[0] not in listed]
    if missing:
        gone = {w[3] for w in missing} - {w[3] for w in want if w[0] in listed}
        fail("Some changed settings are missing" + (f": everything with the source {' and '.join(sorted(gone))}." if gone else ".")
             + by_value, ", ".join(w[0] for w in missing[:6]), f"{len(listed)} rows")
    for r in got:
        w = want[right.index(r[0])]
        for i, column in ((1, "setting"), (2, "unit"), (3, "source")):
            nothing = not w[i] and (not re.search(r"\w", r[i]) or r[i].strip("() ").lower() in ("none", "null", "n/a", "no unit"))
            if r[i] != w[i] and not nothing:  # a dash for an empty unit is as good
                fail(f"The right settings. But for {r[0]}, the column {column} of pg_settings says {w[i] or 'nothing'}, and your "
                     f"list shows {r[i] or 'nothing'} there.", w[i] or "nothing", r[i] or "nothing")
    if listed != right:
        fail("The right settings, in another order. Order by source first, then by name.", ", ".join(right[:4]) + " ...",
             ", ".join(listed[:4]) + " ...")
    # Tonight nothing is set for the database or for the role that asks, and the view gives its rows by name. So the file reads,
    # once more, a copy of pg_settings that has two such settings, and its rows in no order.
    if "pg_settings" in said:
        again = another_night(rel, """CREATE TEMP TABLE pg_settings AS SELECT * FROM pg_catalog.pg_settings ORDER BY md5(name);
                                      UPDATE pg_settings SET setting = '60000', source = 'database' WHERE name = 'statement_timeout';
                                      UPDATE pg_settings SET setting = '3000', source = 'user' WHERE name = 'lock_timeout'""", CHANGED, names)
        if again:
            now, then = [r[0] for r in again[0]], [w[0] for w in again[1]]
            lost = [n for n in ("statement_timeout", "lock_timeout") if n not in now]
            if lost:
                fail("Right for tonight, when every change stands in a file or on the command line. The task also asks for what is set "
                     "for the database or for your role. Check ran your query with two such settings (sources database and user), and "
                     "your list left out " + " and ".join(lost) + ". Name the sources that do not count, not the ones you see tonight.",
                     "sources database and user as well", "not in the list")
            if now != then:
                fail("The order is right tonight, but by luck: nothing in your query asks for it. End it with ORDER BY source, name.",
                     "ORDER BY source, name", "another order")
    return tidy(*beside(rel, got), _asks_for_order(got, "source, name"), name_remark(got, names))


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
    worst, seq = history_time()
    metric("history_ms", round(worst, 2), 5.0, "lower")
    if seq:
        fail("The history page still reads the whole recharges table (Seq Scan) for one meter." + why_seq_scan("05-slow-recharge/index.sql"),
             "an index scan", f"Seq Scan, {worst:.1f} ms")
    if worst > 5.0:
        fail(f"It uses an index now, but the page takes {worst:.1f} ms.", "< 5 ms", f"{worst:.1f} ms")
    history_index()


def history_time():
    """The History page for three meters: the slowest one's time in ms, and whether any of them reads the whole table."""
    worst, seq = 0.0, False
    for meter in (4242, 7, 31337):
        plan = _plan(HISTORY.replace("%s", str(meter)), 5.0)
        worst = max(worst, plan["Execution Time"])
        seq |= any(n["Node Type"] == "Seq Scan" and n.get("Relation Name") == "recharges" for n in plan_nodes(plan["Plan"]))
    return worst, seq


def why_seq_scan(rel):
    """Why the History page still reads the whole table, although the learner built something: the indexes tell, or the file."""
    for name, kind, first, definition, where, valid, _, _ in _own_indexes("recharges"):
        if name == "recharges_created_at_idx" or "meter_id" not in definition or not valid:
            continue
        if where:
            return f" {name} holds only the recharges where {where}, and the page asks for all recharges of any meter."
        if kind != "btree":
            return f" {name} is a {kind} index, and that does not find one meter's few rows among a million. The ordinary kind, a B-tree, does."
        if first != "meter_id":
            return f" {name} begins with {first}. To find one meter's recharges, meter_id has to come first."
    said, name = [s.lower() for s in statements(sql_text(rel))], rel.rsplit("/", 1)[-1]
    builds = [i for i, s in enumerate(said) if re.match(r"create\s+index\b", s)]
    begins = [i for i, s in enumerate(said) if re.match(r"(begin|start\s+transaction)\b", s)]
    if builds and begins and begins[0] < builds[0] and "concurrently" in said[builds[0]] and not any(
            re.match(r"(commit|end)\b", s) for s in said[begins[0]:builds[0]]):
        return (f" {name} puts its CREATE INDEX between BEGIN and COMMIT, and CREATE INDEX CONCURRENTLY refuses to run there: take both out and "
                "run the file again.")
    return f" {name} has a CREATE INDEX, and the table has no such index: run the file, and read what psql answers." if builds else ""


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


def _brackets(sql):
    """An SQL text with (0), (1) and so on in the place of what stands in its brackets, and the list of what stood there."""
    outer, inside, depth = "", [], 0
    for ch in re.sub(r"'(?:[^']|'')*'", "''", sql):
        if ch == ")" and depth:
            depth -= 1
            if not depth:
                outer += f"({len(inside) - 1})"
        if depth:
            inside[-1] += ch
        elif ch not in "()":
            outer += ch
        if ch == "(":
            depth += 1
            if depth == 1:
                inside.append("")
    return outer, inside


def order_of(sql, named=()):
    """Where a query asks for the order of its rows: "outside" of all brackets; "inside", in the subquery or the WITH query whose rows it
    simply passes on; or nowhere (""). The ORDER BY of a window (OVER) or of a function orders no result."""
    outer, inside = _brackets(sql)
    if re.search(r"\border\s+by\b", outer, re.I):
        return "outside"
    if whole := re.fullmatch(r"\s*\((\d+)\)\s*", outer):
        return order_of(inside[int(whole[1])], named)
    if re.search(r"\b(group\s+by|union|except|intersect|join|distinct)\b", outer, re.I):
        return ""
    source = re.search(r"\bfrom\s+(?:\((\d+)\)|(\w+))(?:\s+(?:as\s+)?\w+)?(?:\s*\(\d+\))?(?:\s+(?:where|limit|offset|fetch)\b.*)?\s*$", outer, re.I | re.S)
    if not source:
        return ""
    queries = {**dict(named), **{name.lower(): inside[int(n)] for name, n in
                                 re.findall(r"(\w+)\s*(?:\(\d+\)\s*)?as\s+(?:(?:not\s+)?materialized\s*)?\((\d+)\)", outer, re.I)}}
    below = inside[int(source[1])] if source[1] else queries.pop(source[2].lower(), "")  # a subquery, or the name of a WITH query
    return "inside" if below and order_of(below, queries) else ""


def _asks_for_order(got, column):
    """Without ORDER BY the rows may still come in the right order, because of the plan that Postgres happens to choose. Returns a note for
    tidy() when only the subquery asks for the order."""
    place = order_of(got.statement)
    if not place:
        fail("The rows are right and in the right order, but only by luck: the order comes from the plan that Postgres chose this "
             f"time, and nothing in your query asks for it. Another plan gives another order. End the query with ORDER BY {column}.",
             f"ORDER BY {column}", "no ORDER BY")
    return None if place == "outside" else ("the ORDER BY stands inside the brackets. Postgres keeps that order here, and SQL does not promise it: "
                                            f"put ORDER BY {column} at the end of the query")


def _no_explain(rel, got):
    """A learner looks at a plan by putting EXPLAIN in front of the query, and forgets to take it off again."""
    if re.match(r"explain\b", got.statement, re.I):
        name = rel.rsplit("/", 1)[-1]
        fail(f"{rel} starts with EXPLAIN, so it prints a plan instead of the answer. Take EXPLAIN out of the file again. "
             f"(This shows the plan and leaves the file as it is: (echo EXPLAIN ANALYZE; cat {name}) | psql)",
             "the query", "EXPLAIN ...")


def plan_read():
    rel = "05-slow-recharge/daily.sql"
    got = answer_of(rel, ["recharges", "rupees"])
    _no_explain(rel, got)
    want = rows("""SELECT count(*), sum(amount_paise) / 100 FROM recharges WHERE status = 'success'
                   AND created_at >= '2026-11-27 00:00+05:30' AND created_at < '2026-11-28 00:00+05:30'""")[0]
    mine = _numbers(got[0][:2]) if got else None
    if mine != _numbers(want):
        actual = " | ".join(got[0]) if got else "no rows"
        hint = ""
        ahead = " India is five and a half hours ahead of UTC, so the offset is +05:30, not -05:30."
        others = {("27", "+00", "28", "+00"): " That is 27 November in UTC, the server's time zone: from 05:30 to 05:30 India time. Write the "
                                              "limits with their offset, such as '2026-11-27 00:00+05:30'.",
                  ("27", "+05:30", "28", "+00"): " The end of the day has no offset, so it means midnight in UTC, and that is 05:30 in India.",
                  ("27", "+00", "28", "+05:30"): " The start of the day has no offset, so it means midnight in UTC, and that is 05:30 in India.",
                  ("27", "-05:30", "28", "-05:30"): ahead, ("27", "-05:30", "28", "+05:30"): ahead, ("27", "+05:30", "28", "-05:30"): ahead,
                  ("26", "+05:30", "27", "+05:30"): " That is 26 November. The report is about the 27th.",
                  ("28", "+05:30", "29", "+05:30"): " That is 28 November. The report is about the 27th."}
        for (a, a_zone, b, b_zone), why in others.items():
            if mine and mine == _numbers(rows(
                    f"""SELECT count(*), sum(amount_paise) / 100 FROM recharges WHERE status = 'success'
                        AND created_at >= '2026-11-{a} 00:00{a_zone}' AND created_at < '2026-11-{b} 00:00{b_zone}'""")[0]):
                hint = why
                break
        every = rows("""SELECT count(*), sum(amount_paise) / 100 FROM recharges
                        WHERE created_at >= '2026-11-27 00:00+05:30' AND created_at < '2026-11-28 00:00+05:30'""")[0]
        if mine and mine == _numbers(every):
            hint = (" The day is right, but the failed and the refunded recharges are in the report now: status = 'success' has to "
                    "stay in the WHERE.")
        fail("The answer changed: yesterday in India time had other totals." + hint, f"{want[0]} | {want[1]}", actual)
    plan = plan_of(rel, got)["Plan"]
    if not any(n.get("Relation Name") == "recharges" for n in plan_nodes(plan)):
        fail("The numbers are right, and your query does not look at recharges to find them. The report has to count, every morning anew: only the "
             "WHERE changes.", "a query on recharges", " ".join(got.statement.split())[:80])
    if any(n["Node Type"] == "Seq Scan" and n.get("Relation Name") == "recharges" for n in plan_nodes(plan)):
        fail("Same answer, but the plan still reads every recharge (Seq Scan). An index on created_at cannot help when "
             "the WHERE puts created_at inside a function or a cast; compare created_at itself with a range.",
             "Index Scan using recharges_created_at_idx", "Seq Scan on recharges")
    if not re.search(r"\bcreated_at >=? ", " ".join(n.get("Index Cond", "") for n in plan_nodes(plan))):
        fail("Fast, and the same answer, but the WHERE still computes a value from created_at: an index of your own on that "
             "expression answers it. Such an index is a tool of chapter 7. This task is about the WHERE: compare created_at itself "
             "with a range, and the index that is there already is enough.",
             "Index Scan using recharges_created_at_idx", ", ".join(sorted(_used_indexes({"Plan": plan}))) or "no index")
    # Tonight nobody recharged at the very edges of the day, so limits that are a second or an instant off give the same totals.
    again = another_night(rel, """INSERT INTO recharges (meter_id, amount_paise, channel, status, created_at) VALUES
                                  (1, 10000000, 'upi', 'success', '2026-11-26 23:59:59.7+05:30'), (1, 20000000, 'upi', 'success', '2026-11-27 00:00+05:30'),
                                  (1, 40000000, 'upi', 'success', '2026-11-27 23:59:59.7+05:30'), (1, 80000000, 'upi', 'success', '2026-11-28 00:00+05:30')""",
                          """SELECT count(*), sum(amount_paise) / 100 FROM recharges WHERE status = 'success'
                             AND created_at >= '2026-11-27 00:00+05:30' AND created_at < '2026-11-28 00:00+05:30'""", ["recharges", "rupees"])
    if again and again[0] and _numbers(again[0][0][:2]) != _numbers(again[1][0]):
        try:
            off = round((float(again[0][0][1]) - float(want[1])) / 100000)  # which of the four (1, 2, 4 and 8) were counted
        except ValueError:
            off = 0
        why = (" A recharge at exactly 00:00 on 28 November was counted, and it belongs to the next day (BETWEEN takes both of its limits, and so "
               "does <=). Use < for the end." if off & 8 else
               " A recharge in the last second of the day, at 23:59:59.7, was left out. Compare with the start of the next day: < '2026-11-28 00:00+05:30'."
               if off and not off & 4 else " A recharge at exactly 00:00 on 27 November was left out: the start belongs to the day (>=)."
               if off and not off & 2 else "")
        fail("The same totals tonight, but not every night: Check added four recharges at the edges of the day for a moment (and took them away "
             "again)." + why, " | ".join(again[1][0]), " | ".join(again[0][0][:2]))
    shown = " | ".join(got[0][:2])
    return tidy(*beside(rel, got), None if shown == f"{want[0]} | {want[1]}" else
                f"the report now prints {shown}, and it printed {want[0]} | {want[1]} before: only the WHERE had to change")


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
        written = any(re.match(r"create\s+statistics\b", s, re.I) for s in statements(sql_text("06-reading-plans/stats.sql")))
        fail("The planner still multiplies the two conditions as if they were unrelated." + (
             " stats.sql has a CREATE STATISTICS, and the server has no such object on meters: run the file, and read what psql answers."
             if written and not stats else ""), "about 250 rows", f"rows={est}")


def _rows_differ(got, want, by):
    """The same number of rows as the right answer, and not the same: another order, or the first row that differs."""
    if sorted(got) == sorted(want):
        fail(f"The right rows, in another order: they should go by {by}.", " , ".join(w[0] for w in want[:3]), " , ".join(g[0] for g in got[:3]))
    mine, right = next((g, w) for g, w in zip(got, want) if g != w)
    fail(f"The rows changed. The first one that is different is the one for {right[0]}.", " | ".join(v or "(empty)" for v in right),
         " | ".join(v or "(empty)" for v in mine))


def join_plan():
    rel, names = "06-reading-plans/last_recharge.sql", ["serial", "name", "phone", "last_recharge"]
    got = answer_of(rel, names)
    _no_explain(rel, got)
    answer = """SELECT m.serial, c.name, c.phone, max(r.created_at) FROM meters m JOIN consumers c ON c.id = m.consumer_id
                LEFT JOIN recharges r ON r.meter_id = m.id WHERE m.substation_id = 5 AND m.feeder_id = 41
                GROUP BY m.serial, c.name, c.phone ORDER BY m.serial"""
    with connect() as c:
        want = Rows(c.execute(answer))
    if [r[:4] for r in got] != want:
        if len(got) < len(want):
            fail("Some meters are missing. A meter with no recharge must stay: LEFT JOIN, not JOIN (and no condition on recharges in the WHERE).",
                 len(want), len(got))
        if len(got) > len(want):
            fail("More rows than before. The list has one row for each meter of feeder 41 in substation 5.", len(want), len(got))
        _rows_differ([r[:4] for r in got], want, "serial")
    if got.extra or any(len(r) != 4 for r in got):
        fail("Right rows, with more columns than the list has: serial, name, phone, last_recharge.", 4, len(got[0]) + len(got.extra))
    plan = {"Execution Time": 1e9}
    for _ in range(3):  # the fastest of three: on a busy computer one run says little
        plan = min(plan, plan_of(rel, got, "ANALYZE, FORMAT JSON"), key=lambda p: p["Execution Time"])
        if plan["Execution Time"] < 500 or any(n.get("Actual Loops", 1) > 100 for n in plan_nodes(plan["Plan"])):
            break
    nodes = list(plan_nodes(plan["Plan"]))
    if any(n.get("Parent Relationship") == "SubPlan" for n in nodes):
        fail("The plan still has a SubPlan: the subquery runs once per meter.", "a join, recharges read once",
             f"SubPlan, {plan['Execution Time']:.0f} ms")
    repeated = [n for n in nodes if n["Node Type"] == "Seq Scan" and n.get("Relation Name") == "recharges"
                and n.get("Actual Loops", 1) > 1]
    if repeated:
        fail("recharges is still read once per meter (a Seq Scan with loops above 1), for example through LATERAL. "
             "Join and GROUP BY instead.", "loops=1", f"loops={repeated[0]['Actual Loops']}")
    if plan["Execution Time"] > 1000 and plan["Execution Time"] > 8 * (ours := _plan(answer)["Execution Time"]):  # both on the same busy computer
        fail("Same rows, but it still takes too long.", f"about {ours:.0f} ms", f"{plan['Execution Time']:.0f} ms")
    order = _asks_for_order(got, "m.serial")
    # In this database every meter has the same number as its consumer, so a join on the wrong pair of ids gives the same rows. One meter
    # of the list belongs to another consumer for a moment.
    again = another_night(rel, "UPDATE meters SET consumer_id = 7 WHERE id = 360", answer, names)
    if again and [r[:4] for r in again[0]] != again[1]:
        mine, right = next(((g, w) for g, w in zip(again[0], again[1]) if g != w), (["fewer rows"], again[1][0]))
        fail("Right tonight, because every meter happens to have the same number as its consumer. Check gave meter 360 to another consumer for a "
             "moment, and your list was wrong. A meter names its consumer in consumer_id, and a recharge its meter in meter_id: join on these.",
             " | ".join(right), " | ".join(mine))
    return tidy(*beside(rel, got), order, name_remark(got, names))


PASS["fix_estimate"] = "The planner now knows a feeder belongs to one substation: it expects about 250 meters, not 12."
PASS["join_plan"] = "recharges is read once, and the outage list comes back in milliseconds instead of seconds."
chapter("reading-plans", fix_estimate=fix_estimate, join_plan=join_plan)


# ---------- chapter 7: the right index ----------

REFUNDS = """SELECT id, meter_id, amount_paise, created_at FROM recharges WHERE status = 'failed'
             ORDER BY created_at DESC LIMIT 50"""
GRID = """SELECT round(sum(kwh)), count(*) FROM readings
          WHERE read_at >= '2026-11-27 19:00+05:30' AND read_at < '2026-11-27 20:00+05:30'"""


def _plan(sql, limit=0.0):
    """The plan of a query with its real times. With a limit (ms), the fastest of up to ten runs: on a busy computer a single run
    can be slow for no reason of its own."""
    with connect() as c:
        c.execute(sql)  # warm the cache
        best = None
        for i in range(10 if limit else 1):
            time.sleep(0.3 if i else 0)
            plan = c.execute("EXPLAIN (ANALYZE, FORMAT JSON) " + sql).fetchone()[0][0]
            if best is None or plan["Execution Time"] < best["Execution Time"]:
                best = plan
            if best["Execution Time"] <= limit or any(n["Node Type"] == "Seq Scan" for n in plan_nodes(plan["Plan"])):
                break
        return best


def _used_indexes(plan):
    return {n["Index Name"] for n in plan_nodes(plan["Plan"]) if n.get("Index Name")}


def _own_indexes(table):
    """The indexes on a table but its primary key, the newest first: name, kind, first column (without its order), the whole
    definition, its WHERE, whether it is valid, its size and its entries."""
    return rows("""SELECT c.relname, a.amname, pg_get_indexdef(i.indexrelid, 1, true), pg_get_indexdef(i.indexrelid),
                          pg_get_expr(i.indpred, i.indrelid), i.indisvalid, pg_relation_size(c.oid), c.reltuples::bigint
                   FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_am a ON a.oid = c.relam
                   WHERE i.indrelid = %s::regclass AND NOT i.indisprimary ORDER BY c.oid DESC""", (table,))


def _named(wanted, name, others):
    """The index does its job; the task also gives it a name, and the next engineer looks for that one."""
    if name == wanted or wanted in others:
        return
    taken = one("SELECT to_regclass(%s)", (wanted,)) is not None
    fail(f"{name} does the job. The task calls it {wanted}, so that the next engineer finds it: " + (
        f"but that name belongs to another index now. DROP INDEX {wanted}; first, then " if taken else "") +
        f"ALTER INDEX {name} RENAME TO {wanted};", wanted, name)


def _not_run(rel, index, table):
    """What to add when an index is missing: a build that broke off, or a file that was not run."""
    broken = [i[0] for i in _own_indexes(table) if not i[5]]
    if broken:
        return (f" The index {broken[0]} is marked invalid: a CREATE INDEX CONCURRENTLY did not finish, so Postgres does not use it. "
                f"DROP INDEX {broken[0]}; and build it again.")
    if index in " ".join(statements(sql_text(rel))).lower() and one("SELECT to_regclass(%s)", (index,)) is None:
        return (f" {rel.rsplit('/', 1)[-1]} has a statement for {index}, and the database has no such index: run the file, and read "
                "what psql answers.")
    return ""


def partial_index():
    rel, table = "07-index-kinds/indexes.sql", "recharges"
    plan = _plan(REFUNDS, 5.0)
    used = _used_indexes(plan)
    mine = _own_indexes(table)
    for_failed = [i for i in mine if i[4] and "'failed'" in i[4] and i[5]]
    if not used or not {i[0] for i in mine} & used:
        partial = [i for i in mine if i[4] and i[5]]
        if for_failed and _nulls_elsewhere(for_failed[0][3]):
            why = _nulls(for_failed[0][0])
        elif partial:
            why = (f" There is a partial index, {partial[0][0]}, for rows where {partial[0][4]}" + (
                ", and it does not hold them by created_at, the order in which the desk reads them." if
                partial[0][4] == "(status = 'failed'::text)" else ", and that does not fit a query for failed recharges."))
        else:
            why = _not_run(rel, "recharges_failed_idx", table)
        fail("The refund desk's query still reads the whole recharges table." + why, "an index scan", "Seq Scan")
    name, _, _, definition, where, _, size, entries = next(i for i in mine if i[0] in used)
    if not where:
        said = " ".join(statements(sql_text(rel))).lower()
        again = (f" (Your file has a WHERE by now. But IF NOT EXISTS skips a name that is taken, so {name} is still the old one: drop "
                 "it, and run the file again.)" if "if not exists" in said and " where " in said and name.lower() in said else "")
        fail(f"Fast, but {name} holds all million recharges ({size // (1024 * 1024)} MB) to serve the 4% that failed. "
             "Give the index a WHERE of its own, so that it holds only those, and drop the full one." + again,
             "a partial index, under 2 MB", f"{name}, {size // 1024} kB")
    failed = one("SELECT count(*) FROM recharges WHERE status = 'failed'")
    if entries > failed * 1.15:
        fail(f"{name} is a partial index, but it holds about {entries:,} recharges, and only {failed:,} failed. Make its "
             "WHERE the same as the query's.", f"about {failed:,} entries", f"about {entries:,}")
    if any(n["Node Type"].endswith("Sort") for n in plan_nodes(plan["Plan"])):
        fail(f"{name} finds the failed recharges, but Postgres still sorts all of them to find the newest 50." + (
             _nulls(name) if _nulls_elsewhere(definition) else " Index the column that the desk sorts by."), "no Sort in the plan", "a Sort")
    if plan["Execution Time"] > 5:
        fail("It uses the partial index, but slowly.", "< 5 ms", f"{plan['Execution Time']:.1f} ms")
    full = [i for i in mine if not i[4] and i[2] in ("status", "created_at")]
    if full:
        fail(f"The partial index does the job now. But a full one is still there: {full[0][0]}, {full[0][6] // (1024 * 1024)} MB, and "
             f"every new recharge has to be written into it. DROP INDEX {full[0][0]};", "only the partial index", f"{full[0][0]} as well")
    _named("recharges_failed_idx", name, [i[0] for i in for_failed])


def _nulls_elsewhere(definition):
    """Is the time in this index sorted with the NULLs at the other end than ORDER BY ... DESC has them?"""
    return bool(re.search(r"created_at (DESC NULLS LAST|NULLS FIRST)", definition))


def _nulls(name):
    return (f" {name} holds them by time, but with the NULLs at the other end than ORDER BY created_at DESC has them, and for Postgres "
            "that is another order (chapter 5). Drop it, and build it without any word about NULLS.")


def brin_readings():
    rel, table = "07-index-kinds/indexes.sql", "readings"
    mine = _own_indexes(table)
    brins = [i for i in mine if i[1] == "brin"]
    for hour in (GRID, GRID.replace("2026-11-27", "2026-10-15")):  # "any hour", not only the one in grid_load.sql
        plan = _plan(hour, 20.0)
        used = _used_indexes(plan)
        if not used:
            if brins and brins[0][4]:
                why = f" {brins[0][0]} holds only the readings where {brins[0][4]}, and the team asks for any hour."
            elif brins and brins[0][2] != "read_at":
                why = f" {brins[0][0]} is a BRIN index on {brins[0][2]}. The query asks for hours: index read_at."
            elif brins:
                why = (f" There is a BRIN index, {brins[0][0]}, and the planner does not use it: it rules out too few pages. Build it the "
                       "plain way, USING brin (read_at), without other options.")
            else:
                why = _not_run(rel, "readings_read_at_brin", table)
            fail(("The hourly load" if hour == GRID else "One hour of October") + " still reads all 2.88 million readings." + why,
                 "a BRIN index scan", "Seq Scan")
        others = [i for i in mine if i[0] in used and i[1] != "brin"]
        if others:
            name, kind, _, _, _, _, size, _ = others[0]
            fail(f"Fast, but {name} is a {'B-tree' if kind == 'btree' else kind} index of {size / 1024 / 1024:.0f} MB that every new reading "
                 "must update. The readings arrive in time order: a BRIN index does the job in a few kB. " + (
                     f"{brins[0][0]} is there already: DROP INDEX {name};" if brins and brins[0][2] == "read_at" else
                     "Drop this one, and create it again as BRIN."), "USING brin", kind)
        if plan["Execution Time"] > 20:
            fail("It uses BRIN, but slowly.", "< 20 ms", f"{plan['Execution Time']:.1f} ms")
    big = [i for i in mine if i[1] != "brin" and i[2] == "read_at"]
    if big:
        fail(f"The BRIN index does the job now. But {big[0][0]} is still there: {big[0][6] // (1024 * 1024)} MB, and every new reading has to "
             f"be written into it. DROP INDEX {big[0][0]};", "only the BRIN index", f"{big[0][0]} as well")
    _named("readings_read_at_brin", next(i[0] for i in brins if i[0] in used), [i[0] for i in brins if i[2] == "read_at"])


PASS["partial_index"] = "The refund queue has its own small index: it holds the failed recharges and nothing else."
PASS["brin_readings"] = "A few kilobytes of BRIN index find one hour among 2.88 million readings."
chapter("index-kinds", partial_index=partial_index, brin_readings=brin_readings)


# ---------- chapter 8: finding the worst query ----------

TOP = """SELECT calls, round(total_exec_time) AS total_ms, round(mean_exec_time::numeric, 3) AS mean_ms,
                round((100 * total_exec_time / sum(total_exec_time) OVER ())::numeric, 1) AS share, left(query, 60) AS query, query AS whole
         FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 5"""


def top_query():
    rel, names = "08-top-queries/top.sql", ["calls", "total_ms", "mean_ms", "share", "query"]
    got = run_sql_file(rel, names)
    if not got:
        fail("top.sql printed no rows yet. Write the query below the TODO.")
    want = rows("""SELECT calls, round((100 * total_exec_time / sum(total_exec_time) OVER ())::numeric, 1), total_exec_time,
                          mean_exec_time, left(query, 60), query FROM pg_stat_statements ORDER BY total_exec_time DESC LIMIT 5""")
    if len(got) != 5:
        fail("Five rows: the five statements with the most total time (LIMIT 5).", 5, len(got))
    if any(len(r) != 5 for r in got):
        fail("Five columns, please: calls, total_ms, mean_ms, share, query.", 5, len(got[0]))
    if got.columns != names and sorted(got.columns) == sorted(names):
        fail("The five columns are there, in another order than the task's.", ", ".join(names), ", ".join(got.columns))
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
    for r, (calls, _, total, mean, text, whole) in zip(got[:2], want):  # nothing runs these two any more: their numbers stand still
        for column, shown, real, slack, form, source in (
                ("total_ms", r[1], total, 1, r"\d+(\.0)?", "total_exec_time, rounded to whole milliseconds: round(total_exec_time)"),
                ("mean_ms", r[2], mean, 0.0011, r"\d*\.?\d{1,3}", "mean_exec_time with 3 decimals: round(mean_exec_time::numeric, 3)")):
            if not re.fullmatch(form, shown) or abs(float(shown) - real) > slack:
                fail(f"{column} of the statement with {calls} calls should be its {source}.",
                     round(real) if column == "total_ms" else f"{real:.3f}", shown or "nothing")
        if not _first_60(r[4], whole):
            fail("The query column should hold the first 60 characters of the statement: left(query, 60).", text,
                 r[4] or "nothing")
    if any(not re.fullmatch(r"\d+(\.\d)?", r[3].strip()) for r in got) or not any("." in r[3] for r in got):
        fail("The share is right, and the task wants it with 1 decimal: round(...::numeric, 1).", want[0][1], got[0][3])
    # The real numbers move while Check looks at them. So the file also reads a copy of the statistics that stands still: 30 statements,
    # whose totals are 9000 ms, 9000/2, 9000/3 and so on. There a share of the five lines alone is far from a share of all.
    again = another_night(rel, """CREATE TEMP TABLE pg_stat_statements AS SELECT DISTINCT ON (query) * FROM public.pg_stat_statements;
        INSERT INTO pg_stat_statements (userid, dbid, toplevel, queryid, query, calls) SELECT 'postgres'::regrole,
          (SELECT oid FROM pg_database WHERE datname = 'gridpay'), true, n, 'SELECT ' || n || ' AS n', n FROM generate_series(1, 30) AS n;
        UPDATE pg_stat_statements AS p SET total_exec_time = 9000.0 / x.n, mean_exec_time = 9000.0 / x.n / p.calls
          FROM (SELECT ctid AS row, row_number() OVER (ORDER BY md5(query)) AS n FROM pg_stat_statements) AS x WHERE p.ctid = x.row""", TOP, names)
    if again and again[0]:
        def wrong(mine, right):
            """The first column that is not right, or None."""
            if not _first_60(mine[4], right[5]) or mine[0] != right[0]:
                return "query"
            for name, a, b, slack in zip(names[1:4], mine[1:4], right[1:4], (1, 0.0011, 0.11)):
                try:
                    if abs(float(a) - float(b)) > slack:
                        return name
                except ValueError:
                    return name
            return None
        for i, (mine, right) in enumerate(zip(again[0], again[1])):
            column = wrong(mine, right)
            if column:
                part = 100 * float(right[1]) / sum(float(r[1]) for r in again[1])
                why = (" Another statement stands there: the order is not the one of total_exec_time." if column == "query" else
                       " Your share is the part of these five lines. The task asks for the part of all statements: work the share out before LIMIT "
                       "cuts the list." if column == "share" and re.fullmatch(r"\d+(\.\d+)?", mine[3]) and abs(float(mine[3]) - part) < 0.6 else
                       f" Look at {column}.")
                fail(f"Right for tonight's numbers. Check also ran your file with a copy of the statistics that has other numbers, and there line "
                     f"{i + 1} is not right." + why, " | ".join(right[:5]), " | ".join(mine))
    order = _asks_for_order(got, "total_exec_time DESC")
    well_named(got, names, "round(total_exec_time) AS total_ms")
    return tidy(*beside(rel, got), order)


def fix_n_plus_1():
    rel = "08-top-queries/low_balance.sql"
    if any(ASIDE.fullmatch(line) or re.search(r"\\gx?\s*$", line) for line in learner_file(rel).read_text(errors="replace").splitlines()):
        fail("low_balance.sql has a psql command (it begins with a backslash). page.py sends this file to the server as "
             "it is, and the server does not know such commands: keep only SQL in this file.")
    names = ["serial", "name", "phone", "balance_paise"]
    got = run_sql_file(rel, names)
    if not got:
        fail("low_balance.sql has no query yet. Write it below the TODO.")
    _no_explain(rel, got)
    if len(statements(sql_text(rel))) > 1:
        fail("Keep one query in low_balance.sql, and nothing else: page.py sends the whole file to the server as its one query.", "one statement",
             len(statements(sql_text(rel))))
    if got.columns != names and sorted(got.columns) == sorted(names):
        fail("The right four columns, in another order. page.py takes them by their places: serial, name, phone, balance_paise.",
             ", ".join(names), ", ".join(got.columns))
    answer = """SELECT m.serial, c.name, c.phone, w.balance_paise FROM meters m JOIN consumers c ON c.id = m.consumer_id
                JOIN wallets w ON w.meter_id = m.id WHERE c.circle_id = 3 AND w.balance_paise < 5000 ORDER BY m.serial"""
    with connect() as c:
        want = Rows(c.execute(answer))
    if [r[:4] for r in got] != want:
        if len(got) != len(want):
            fail("A different number of meters than the page shows: Satara (circle 3), balance under 5000 paise.",
                 len(want), len(got))
        _rows_differ([r[:4] for r in got], want, "serial")
    if any(len(r) != 4 for r in got):
        fail("Right rows, with more columns than the page shows: serial, name, phone, balance_paise.", 4, len(got[0]))
    order = _asks_for_order(got, "m.serial")
    # Two things that nobody can see tonight: no wallet holds exactly 5000 paise, and every meter has the same number as its consumer.
    first, second = (int(r[0][2:]) for r in want[:2])
    again = another_night(rel, f"""UPDATE wallets SET balance_paise = 5000 WHERE meter_id = {first};
        UPDATE meters SET consumer_id = (SELECT max(id) FROM consumers WHERE circle_id = 3) WHERE id = {second}""", answer, names)
    if again and [r[:4] for r in again[0]] != again[1]:
        if any(r[3] == "5000" for r in again[0]):
            fail("The same rows tonight, but a wallet with exactly 5000 paise would be on your list, and it is not under 5000: < and not <=. (Check "
                 "set one wallet to 5000 for a moment.)", "balance_paise < 5000", "a row with 5000")
        mine, right = next(((g, w) for g, w in zip(again[0], again[1]) if g != w), (["other rows"], again[1][0]))
        fail("Right tonight, because every meter happens to have the same number as its consumer. Check gave one meter to another consumer for a "
             "moment, and your list was wrong. A meter names its consumer in consumer_id, and a wallet its meter in meter_id: join on these.",
             " | ".join(right), " | ".join(mine))
    return tidy(order, name_remark(got, names))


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
        except errors.LockNotAvailable:
            raise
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

    key = one("SELECT pg_get_partkeydef('readings'::regclass)")
    if key.replace(" ", "").lower() != "range(read_at)":
        fail(f"readings is partitioned by {key}. A month is a range of times: PARTITION BY RANGE (read_at).", "RANGE (read_at)", key)
    december = _lands_in("2026-12-15 12:00+05:30")
    if not december:
        fail("A reading from 15 December has nowhere to go: create December's partition before the month starts.",
             "a December partition", "no partition of relation found for row")
    if december[1]:
        fail(f"A reading from 15 December lands in {december[0]}, the DEFAULT partition, together with everything else that "
             "fits nowhere. Create a partition for December.", "a December partition", december[0])
    october, november = (_lands_in(f"2026-{m}-15 12:00+05:30") for m in ("10", "11"))
    if len({october, november, december}) < 3:
        shared = october or november
        fail(f"Several months share the partition {shared[0]}. One partition for each month is what lets an hour read only its own month, and an old "
             "month leave at once.", "readings_2026_10, readings_2026_11, readings_2026_12", shared[0])
    _months_in_india()
    names = {r[0] for r in rows("SELECT inhrelid::regclass::text FROM pg_inherits WHERE inhparent = 'readings'::regclass")}
    needed = {"readings_2026_10", "readings_2026_11", "readings_2026_12"} | ({"readings_2026_09"} if sept else set())
    if not needed <= names:
        fail("The months are right. The task gives their partitions names, readings_2026_09 to readings_2026_12, so that "
             "everyone finds a month by its name: ALTER TABLE ... RENAME TO ... changes one.",
             ", ".join(sorted(needed)), ", ".join(sorted(names)))
    columns = rows("""SELECT attname::text, format_type(atttypid, atttypmod) || CASE WHEN attnotnull THEN ' not null' ELSE '' END
                      FROM pg_attribute WHERE attrelid = 'readings'::regclass AND attnum > 0 AND NOT attisdropped ORDER BY attnum""")
    plain = [("meter_id", "integer not null"), ("read_at", "timestamp with time zone not null"), ("kwh", "numeric(8,3) not null")]
    if sorted(columns) != sorted(plain):
        differ = sorted(set(plain) - set(columns)) or sorted(set(columns) - set(plain))
        have = dict(columns).get(differ[0][0], "no such column")
        fail(f"The months are right, but the new table does not have the same three columns: {differ[0][0]} should be {dict(plain).get(differ[0][0], 'left out')}, "
             f"and it is {have}. \\d readings_old shows them.", ", ".join(" ".join(c) for c in plain), ", ".join(" ".join(c) for c in columns))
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
    bare = [r[0] for r in rows("""SELECT h.inhrelid::regclass::text FROM pg_inherits h WHERE h.inhparent = 'readings'::regclass AND NOT EXISTS (
                                    SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid JOIN pg_am a ON a.oid = c.relam
                                    WHERE i.indrelid = h.inhrelid AND a.amname = 'brin') ORDER BY 1""")]
    if bare:
        fail(f"November has its BRIN index, and {bare[0]} has none. Create the index on the partitioned table itself, ON readings: then every "
             "partition gets one, next month's too.", "a BRIN index on every partition", f"none on {', '.join(bare)}")
    swap = [s.lower() for s in statements(sql_text("09-partitioning/partition.sql"))]
    renames = [i for i, s in enumerate(swap) if re.match(r"alter table .*\brename to\b", s)]
    begins = [i for i, s in enumerate(swap) if re.match(r"(begin|start transaction)\b", s)]
    if len(renames) >= 2 and not any(b < renames[0] for b in begins):
        fail("The database is right. But partition.sql changes the two names one after the other, each on its own: for a moment there is no table "
             "called readings, and a reading that arrives then is refused. Put BEGIN; in front of the two and COMMIT; behind them. (The file does "
             "not have to run again.)", "both renames in one transaction", "no BEGIN before them")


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
    kept = rows("""SELECT c.relname, pg_size_pretty(pg_total_relation_size(c.oid)) FROM pg_class c
                   WHERE c.relkind = 'r' AND NOT c.relispartition AND c.relnamespace = 'public'::regnamespace AND pg_relation_size(c.oid) > 10000000
                     AND 3 = (SELECT count(*) FROM pg_attribute a WHERE a.attrelid = c.oid AND a.attname IN ('meter_id', 'read_at', 'kwh'))""")
    if kept:
        fail(f"readings is right, but September's rows are still on the disk, under another name: {kept[0][0]}, {kept[0][1]}. The policy says that they "
             "are deleted: DROP TABLE.", "no old readings", kept[0][0])


PASS["partition_readings"] = "readings is partitioned by month: an hour of November reads one partition, and December has a home."
PASS["drop_old"] = "September left in milliseconds: a dropped partition writes no row-by-row WAL and leaves no dead rows."
chapter("partitioning", partition_readings=partition_readings, drop_old=drop_old)


# ---------- chapter 10: money that vanishes (chapter and task ids kept from the first version of this lab) ----------

def wallets_changed():
    """How many wallets no longer have the balance that setup/base.sql gave them. Its random numbers are seeded, so the same ones can be
    made again here: first the 50,000 of the consumers, then those of the wallets."""
    with connect() as c:
        c.execute("SELECT setseed(0.42)")
        c.execute("SELECT count(random()) FROM generate_series(1, 50000)")
        return c.execute("""WITH first AS MATERIALIZED (SELECT n AS meter_id, (random() * 150000)::bigint AS balance
                                                        FROM generate_series(1, 50000) AS n)
                            SELECT count(*) FROM first JOIN wallets USING (meter_id) WHERE balance <> balance_paise""").fetchone()[0]


def no_negative():
    rule, rel = "wallets_balance_not_negative", "10-all-or-nothing/wallets.sql"
    total, negative, empty = rows("""SELECT count(*), count(*) FILTER (WHERE balance_paise < 0),
                                            count(*) FILTER (WHERE balance_paise = 0) FROM wallets""")[0]
    bad = rows("SELECT balance_paise FROM wallets WHERE meter_id = 3171")
    if total < 50000 or not bad:
        fail("Wallets were deleted. Fix the balance instead. (" + AGAIN + ")", "50000 wallets, meter 3171 among them", total)
    if empty > 1000:
        fail(f"{empty:,} wallets are empty now: an UPDATE without a WHERE sets every row. Only the wallet below zero needs the repair. "
             "The other balances are gone, so: " + AGAIN[0].lower() + AGAIN[1:], "one wallet set to 0", f"{empty:,} wallets at 0")
    if negative:
        fail(f"{negative} wallet(s) are still below zero. Fix the data first: a constraint cannot be added while a row "
             "breaks it.", 0, negative)
    if bad[0][0] and one("SELECT count(*) FROM transfers WHERE 3171 IN (from_meter, to_meter)") == 0:
        fail(f"Meter 3171, the one that was below zero, has {bad[0][0]:,} paise now. Gridpay takes the loss, no more: the task asks for a "
             "balance of 0.", 0, bad[0][0])

    changed = wallets_changed()
    if changed > 1000:
        fail(f"{changed:,} wallets have another balance than before: an UPDATE without a WHERE changes every row. Only the wallet below zero "
             "needs the repair. The old balances are gone, so: " + AGAIN[0].lower() + AGAIN[1:], "one wallet repaired",
             f"{changed:,} wallets changed")

    def write(c, meter, balance):
        """What stops this balance: nothing, a constraint (its name), or something else (the error)."""
        try:
            with c.transaction():
                c.execute("UPDATE wallets SET balance_paise = %s WHERE meter_id = %s", (balance, meter))
            return ""
        except errors.CheckViolation as e:
            return e.diag.constraint_name or "(a rule that is not a constraint)"
        except errors.LockNotAvailable:
            raise
        except psycopg.Error as e:
            return f"(an error: {e.diag.message_primary})"
    stops = {(m, v): trial(lambda c: write(c, m, v)) for m in (1, 3171) for v in (-1, 0)}
    names = [r[0] for r in rows("SELECT conname FROM pg_constraint WHERE conrelid = 'wallets'::regclass AND contype = 'c' ORDER BY 1")]
    if not stops[1, -1]:
        said = " ".join(statements(sql_text(rel))).lower()
        if names:
            what = one("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = %s AND conrelid = 'wallets'::regclass", (names[0],))
            fail(f"wallets has the rule {names[0]}, {what}, and it lets a balance of -1 through. A balance is zero or more.",
                 "a check_violation error for -1", "the update went through")
        why = ("" if "add constraint" not in said else " wallets.sql has the rule, and the table does not: read what psql said. " + (
               "> 0 refuses a wallet at 0 as well, and the repaired one is at 0: a balance is zero or more." if
               re.search(r"balance_paise\s*>\s*0", said) else "If it was 'is violated by some row', the rule stands before the repair in your "
               "file: turn the two round, and run it again."))
        fail("The database still accepts a negative balance. Add a CHECK constraint." + why, "a check_violation error",
             "the update went through")
    if not stops[3171, -1]:
        fail("The rule leaves meter 3171 out: its balance can go below zero again. Repair the row, and then the rule can be the same for "
             "every wallet.", "every wallet is zero or more", "-1 accepted for meter 3171")
    if stops[1, 0]:
        fail("The rule refuses a balance of 0 as well. An empty wallet is allowed: a balance is zero or more.",
             "0 is allowed", f"0 is refused by {stops[1, 0]}")
    if not names:
        fail(f"Something stops a balance of -1, but wallets has no CHECK constraint: {stops[1, -1]}. The task asks for the rule as a "
             f"constraint of the table, with the name {rule}.", rule, "no constraint on wallets")
    if rule not in names:
        fail(f"The rule works, but its name is {names[0]}. People read the name in the error message, so use the one from the "
             f"task: ALTER TABLE wallets RENAME CONSTRAINT {names[0]} TO {rule};", rule, names[0])


# How people say that something is not there, and the reasons that are another matter.
NOT_THERE = re.compile(
    r"\b(no|not|none|nobody|without|missing|unknown|unable|invalid|absent|lacks?|never|cannot|unavailable|nah?i+[nm]?|wrong meter|lookup failed)\b|"
    r"\b(((do|does|did|is|was|are|were|has|had|have|could|would)n|can)['\u2019]?t)\b|\bnon-?exist|\bfailed to find\b", re.I)
OTHER_REASON = re.compile(r"enough|sufficient|balance|\bfunds|overdra|too (little|low|much)|below zero|negative|exceed", re.I)


def names_the_meter(message, missing, other):
    """The error of transfer() is written by the learner. It has to tell the support desk which meter has no wallet, in any words. Returns what
    is wrong with it for that purpose, or None. The words around a number, up to the next number, belong to it."""
    text = re.sub(r"\b(0|zero) (?=rows?\b|wallets?\b|records?\b)", "no ", message, flags=re.I)
    parts = re.split(r"(\d+)", text)  # words, number, words, number, ..., words
    around = [(int(parts[i]), parts[i - 1] + " " + parts[i + 1]) for i in range(1, len(parts), 2)]
    if missing not in [n for n, _ in around] and other in [n for n, _ in around]:
        return f"names the wrong meter: {other} has a wallet, and {missing} has none"
    if missing not in [n for n, _ in around]:
        return f"does not say which meter it is. The support desk has to repair the right number, so it needs to read {missing}"
    if any(n == other and (re.search(r"\bone of (them|the|these)\b|\beither\b", text, re.I) or (
            NOT_THERE.search(words) and re.search(r"wal+et", words, re.I))) for n, words in around):
        return f"does not say which of the two meters it is. It is {missing}, and {other} has a wallet"
    if not any(n == missing and NOT_THERE.search(words) and not OTHER_REASON.search(words) for n, words in around):
        return f"does not say what is wrong with meter {missing}: it has no wallet"
    return None


def atomic_transfer():
    if one("SELECT to_regprocedure('transfer(integer,integer,integer)')") is None:
        fail("There is no transfer(integer, integer, integer) function in the database yet. Load it with psql -f transfer.sql, and read what psql "
             "answers: CREATE FUNCTION is right, and an error names the line.", "the function transfer", "none")

    def snapshot(c):
        balances = dict(c.execute("SELECT meter_id, balance_paise FROM wallets").fetchall())
        return balances, c.execute("SELECT count(*) FROM transfers").fetchone()[0]

    def call(c, a, b, amount):
        before, n_before = snapshot(c)
        error = None
        try:
            with c.transaction():
                c.execute("SELECT transfer(%s, %s, %s)", (a, b, amount))
        except errors.LockNotAvailable:
            raise
        except psycopg.Error as e:
            error = f"{type(e).__name__}: {e.diag.message_primary}"
        after, n_after = snapshot(c)
        last = c.execute("SELECT from_meter, to_meter, amount_paise FROM transfers ORDER BY id DESC LIMIT 1").fetchone()
        return error, before, after, n_before, n_after, last

    def good(c):
        src = c.execute("SELECT meter_id FROM wallets WHERE balance_paise >= 1500 AND meter_id <> 41877 ORDER BY meter_id LIMIT 1").fetchone()[0]
        err, b, a, nb, na, last = call(c, src, 41877, 1500)
        if err:
            return (f"transfer({src}, 41877, 1500) failed with {err}, but meter {src} has enough money." + (
                    " Is the money taken from p_from, the payer?" if err.startswith("CheckViolation") else ""))
        touched = [m for m in b if a.get(m) != b[m] and m not in (src, 41877)]
        if touched:
            return (f"transfer({src}, 41877, 1500) also changed the wallet of meter {touched[0]}" + (
                    f" and {len(touched) - 1:,} more" if len(touched) > 1 else "") + ". Does each UPDATE have its WHERE?")
        if a[src] != b[src] - 1500 or a[41877] != b[41877] + 1500:
            return f"After transfer({src}, 41877, 1500) the balances are {a[src]} and {a[41877]}; expected {b[src] - 1500} and {b[41877] + 1500}."
        if na != nb + 1 or tuple(last) != (src, 41877, 1500):
            return f"transfer({src}, 41877, 1500) should add one row ({src}, 41877, 1500) to transfers."
        old = c.execute("SELECT meter_id FROM wallets WHERE meter_id IN (%s, 41877) AND updated_at < now() ORDER BY 1", (src,)).fetchall()
        if old:
            return (f"transfer({src}, 41877, 1500) moved the money, but updated_at of meter {old[0][0]} still shows an earlier time. "
                    "Set it to now() in both wallets.")
        return None

    other_words = []

    def all_or_nothing(c):
        poor, has = c.execute("""SELECT meter_id, balance_paise FROM wallets WHERE meter_id <> 1 AND balance_paise >= 0
                                 ORDER BY balance_paise, meter_id LIMIT 1""").fetchone()
        for args, why, missing in (
                ((poor, 1, has + 100), f"meter {poor} only has {has} paise", None),
                ((1, 50001, 500), "meter 50001 has no wallet yet, so the money is gone (an UPDATE that matches no row is not an "
                                  "error: check FOUND)", 50001),
                ((50001, 1, 500), "the payer, meter 50001, has no wallet, so the money came from nowhere (check FOUND after the "
                                  "first UPDATE too)", 50001),
                ((1, 418777, 500), "there is no meter 418777, the support agent's typing error", 418777)):
            err, b, a, nb, na, _ = call(c, *args)
            if not err and not missing and a[poor] < 0:
                return (f"transfer{args} succeeded, but {why}. The rule of the first task stops an overdraft, and it is not in place: "
                        "do that task first.")
            if not err:
                return f"transfer{args} succeeded, but {why}. It must fail with an error."
            if a != b or na != nb:
                return f"transfer{args} failed, but some changes stayed. All or nothing."
            if missing and err.startswith("ForeignKeyViolation"):
                return (f"transfer{args} stops, but at the INSERT into transfers, with an error about a foreign key. Record the move last, "
                        f"when both wallets have been found: then the error is the one of the task, no wallet for meter {missing}.")
            if missing and not re.search(rf"no wallet for meter\D*{missing}\b", err, re.I):
                said = err.split(": ", 1)[-1]
                unclear = names_the_meter(said, missing, next(m for m in args[:2] if m != missing))
                if unclear:
                    return f"transfer{args} stops, and nothing has changed. But its message, '{said}', {unclear}."
                other_words.append(said)
        return None

    problem = trial(good) or trial(all_or_nothing)
    if problem:
        code = " ".join(statements(one("SELECT prosrc FROM pg_proc WHERE oid = 'transfer(integer,integer,integer)'::regprocedure"))).lower()
        hint = ""
        if "invalid transaction termination" in problem:
            hint = " A function cannot COMMIT or ROLLBACK: it is a part of the caller's transaction."
        elif "succeeded, but" in problem and re.search(r"\braise\s+(notice|warning|info|log)\b", code):
            hint = " RAISE NOTICE only prints a line, and the function goes on. RAISE EXCEPTION stops it and undoes everything."
        elif "succeeded, but" in problem and re.search(r"\bexception\s+when\b", code):
            hint = " Your EXCEPTION block catches the error, so the caller reads a success. Take it out: the error has to come through."
        elif "succeeded, but" in problem and "check FOUND" in problem and "found" in code:
            hint = " Ask FOUND directly after each of the two UPDATEs: the next statement sets it again."
        fail(problem + hint)
    return tidy(other_words and f"the task calls this error 'no wallet for meter ...', and yours says '{other_words[0]}'. That is as clear to read, and "
                "somebody who searches the log for the task's words will not find it")


PASS["no_negative"] = "No wallet can go below zero, whatever any application does."
PASS["atomic_transfer"] = "Good transfers move money and log it; bad ones change nothing at all."
chapter("01-all-or-nothing", no_negative=no_negative,
        atomic_transfer=in_function("10-all-or-nothing/transfer.sql", "transfer", atomic_transfer))


# ---------- chapter 11: two recharges at once ----------

def _as(role, **kw):
    return psycopg.connect(host="db", user=role, password="labpass", dbname="gridpay", connect_timeout=15,
                           application_name="labbox-check", autocommit=True, **kw)


def _together(fn, args, seconds=30):
    """Runs fn(arg) for every arg at the same time, each in its own thread; returns the results in order."""
    out = [None] * len(args)

    def run(i, a):
        out[i] = fn(a)
    ts = [threading.Thread(target=run, args=(i, a)) for i, a in enumerate(args)]
    for t in ts:
        t.start()
    for t in ts:
        t.join(seconds)
    return out


def lost_update():
    if one("SELECT to_regprocedure('credit(integer,integer)')") is None:
        fail("There is no credit(integer, integer) function in the database. Load it with psql -f credit.sql, and read what psql answers: "
             "CREATE FUNCTION is right, and an error names the line.", "the function credit", "none")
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
        errs = [r for r in results if isinstance(r, str)]
        drawn = None if errs else _credit_meets_a_change(meter, after)
    finally:
        with connect() as c:  # put the wallet back as it was
            c.execute("UPDATE wallets SET balance_paise = %s WHERE meter_id = %s", (before, meter))
    if errs:
        why = ("Both sessions read the row with a lock that they can share, and then each waits for the other to let go. Use the lock "
               "that only one session can have." if "deadlock" in errs[0] else
               "The recharge API runs at a stricter isolation level now, and nothing in it tries again after this error. Take that setting back "
               "(ALTER ROLE recharge_api RESET default_transaction_isolation) and let credit() lock the row." if "could not serialize" in errs[0] else
               "For ten seconds something else held the lock. Is a transaction of your own still open in another terminal?" if "lock timeout" in errs[0] else
               "Under the default isolation, a locked read should make the second one wait, not fail." + (
                   " SKIP LOCKED leaves a locked row out, as if it were not there." if "no wallet" in errs[0] else ""))
        fail(f"A credit failed: {errs[0].removeprefix('ERROR ')}. {why}", "both arrive", "one failed")
    if after != before + 2000:
        fail("Two credits of 1000 paise arrived at the same moment, and only one was kept: both read the same old "
             "balance. The read in credit() has to lock the wallet's row until the transaction ends.", before + 2000, after)
    if drawn is not None:
        fail("Two credits at once both arrive now, but the wallet's row is still free while credit() works with the balance it has read. "
             "Check changed the same wallet in that moment, as the meter does when power is used (700 paise less), and credit() wrote "
             "its old balance over it. The read itself has to lock the row: then every other change waits, or is seen.",
             after + 300, drawn)

    def alone(c):
        """One credit in an open transaction: what it answers, how long it takes, and whether a credit for another meter must wait."""
        t0 = time.time()
        said = c.execute("SELECT credit(%s, 1000)", (meter,)).fetchone()[0]
        took = time.time() - t0
        balance, fresh = c.execute("SELECT balance_paise, updated_at >= now() FROM wallets WHERE meter_id = %s", (meter,)).fetchone()
        with _as("recharge_api") as b:
            try:
                with b.transaction():
                    b.execute("SET LOCAL lock_timeout = '1s'")
                    b.execute("SELECT credit(9998, 1000)")
                    raise Rollback
            except Rollback:
                free = True
            except errors.LockNotAvailable:
                free = False
        try:
            with c.transaction():
                c.execute("SELECT credit(999999, 1000)")
            stops = False
        except psycopg.Error:
            stops = True
        return said, took, balance, fresh, free, stops
    said, took, balance, fresh, free, stops = trial(alone)
    if not free:
        fail("No credit is lost any more, but a recharge of another meter has to wait too: your lock covers more than one "
             "wallet, so every recharge of the company stands in one queue. Lock only the row that credit() reads.",
             "a credit for another meter goes through at once", "it waits for the first one")
    if took < 0.19:
        fail("No credit is lost, but credit() does not wait for the payment gateway any more: PERFORM pg_sleep(0.2) stands for its answer. "
             "Without it a wallet is filled before anyone has paid. Put the line back; the lock has to hold while it waits.",
             "200 ms or more", f"{took * 1000:.0f} ms")
    if said != balance or sorted(results) != [before + 1000, before + 2000]:
        fail("Both credits are in the wallet, but credit() answers with a wrong balance: it returns the old balance that it had read, plus "
             "the amount. Return what is in the wallet after the UPDATE.", f"{before + 1000} and {before + 2000}",
             " and ".join(str(r) for r in results))
    if not fresh:
        fail("No credit is lost, but credit() no longer sets updated_at. Keep updated_at = now() in the UPDATE.", "now()", "the old time")
    if not stops:
        fail("No credit is lost, but a credit for a meter without a wallet now ends without an error, and the money is gone. Keep the "
             "check IF NOT FOUND and its error behind the statement that looks for the wallet.", "an error for meter 999999", "no error")


def _credit_meets_a_change(meter, before):
    """Another session has changed the wallet and not committed yet (700 paise of power used) when a credit of 1000 begins. It
    commits as soon as the credit waits for it, so the two always meet, however busy the computer is. Returns None when both
    changes are in the wallet afterwards, and the balance when one is lost."""
    with connect() as feed, _as("recharge_api") as api:
        api.execute("SET lock_timeout = '20s'")
        pid = api.execute("SELECT pg_backend_pid()").fetchone()[0]
        feed.execute("BEGIN")
        feed.execute("UPDATE wallets SET balance_paise = balance_paise - 700 WHERE meter_id = %s", (meter,))
        waiting = threading.Thread(target=lambda: api.execute("SELECT credit(%s, 1000)", (meter,)))
        waiting.start()
        for _ in range(100):
            if not waiting.is_alive() or one("SELECT wait_event_type FROM pg_stat_activity WHERE pid = %s", (pid,)) == "Lock":
                break
            time.sleep(0.05)
        feed.execute("COMMIT")
        waiting.join(25)
    after = one("SELECT balance_paise FROM wallets WHERE meter_id = %s", (meter,))
    return None if after == before + 300 else after


def serializable_retry():
    setting, rel = "default_transaction_isolation", "11-isolation/isolation.sql"
    level = _source("credit_desk", setting)[0]
    if level != "serializable":
        fail(f"A new session of credit_desk still runs its transactions at {level.upper()}." + (
             " That level stops lost updates, and not write skew: both credits would be granted. The strictest level is needed."
             if level == "repeatable read" else _not_in_force(rel, setting, "credit_desk") or (
                 " transaction_isolation is the level of one running transaction. The one for all new ones is default_transaction_isolation."
                 if re.search(r"\btransaction_isolation\b", sql_text(rel)) else " Give the role credit_desk its own default for the level.")),
             "serializable", level)
    api, source = _source("recharge_api", setting)
    if api != "read committed":
        fail(f"The recharge API's transactions run {api.upper()} now too, and nothing in it retries a 40001 error. Set the "
             f"level for the role credit_desk only, and take back the wider setting: {_take_back(setting, source, 'recharge_api')}",
             "read committed", api)
    # An open credit from the learner's own tries would refuse both requests: set it aside for a moment.
    mine = [r[0] for r in rows("UPDATE emergency_credits SET repaid = true WHERE consumer_id = 2210 AND NOT repaid RETURNING id")]
    last = one("SELECT coalesce(max(id), 0) FROM emergency_credits")

    def grant(meter):
        for attempt in range(6):  # what the credit desk's service does: retry on serialization_failure
            try:
                with _as("credit_desk") as c:
                    return ("granted", c.execute("SELECT grant_emergency(%s)", (meter,)).fetchone()[0])
            except errors.SerializationFailure:
                continue
            except psycopg.Error as e:
                return ("refused", str(e).splitlines()[0])
        return ("gave up", "six serialization failures")
    try:
        results = _together(grant, [2210, 41877])
        made = rows("SELECT meter_id FROM emergency_credits WHERE id > %s AND consumer_id = 2210", (last,))
    finally:
        with connect() as c:
            c.execute("DELETE FROM emergency_credits WHERE id > %s", (last,))
            c.execute("UPDATE emergency_credits SET repaid = false WHERE id = ANY(%s)", (mine,))
    if len(made) != 1:
        fail(f"Two meters of the same consumer asked at once, and {len(made)} emergency credits were granted. One per "
             "consumer is the rule.", 1, len(made))
    if sorted(r[0] for r in results) != ["granted", "refused"]:
        fail("One request should be granted and the other refused (after its retry).", "granted, refused",
             ", ".join(r[0] for r in results))


def _source(role, setting):
    """What a new session of this role gets for a setting, and where it comes from."""
    with _as(role) as c:
        return c.execute("SELECT setting, source FROM pg_settings WHERE name = %s", (setting,)).fetchone()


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


def good_timeout(setting, role, low, high, example, missing, rel):
    """Fails unless a new session of this role on gridpay gets the timeout, from low to high milliseconds. Set on the
    database, on the role or for the whole server: all of them count. rel is the file that should have done it."""
    allowed = " to ".join(f"{t // 60000} min" if t >= 60000 else f"{t / 1000:g} s" for t in (low, high))
    ms, shown, source = _in_force(setting, role)
    if ms == 0:
        in_file = one("SELECT setting FROM pg_file_settings WHERE name = %s ORDER BY seqno DESC LIMIT 1", (setting,))
        if in_file not in (None, "0") and _in_force(setting, role, "postgres")[0] == 0:
            fail(f"ALTER SYSTEM wrote {setting} = {in_file} to the server's file, but the server has not read it yet. "
                 "Run SELECT pg_reload_conf();", f"{allowed} in a new session", "0 (no limit)")
        fail(missing + _not_in_force(rel, setting, role, "the role" if role != "postgres" else "the database"),
             f"{allowed} in a new session", "0 (no limit)")
    if ms < 1000:
        fail(f"A new session gets {setting} = {shown}, which is far too short to work with. A number without a unit means "
             f"milliseconds: write the unit, as in {example}.", allowed, shown)
    if ms < low:
        fail(f"A new session gets {setting} = {shown}. That is shorter than the task asks for: somebody who stops to think would lose the session.",
             allowed, shown)
    if ms > high:
        fail(f"A new session gets {setting} = {shown}. That is too long: " + (
             "a forgotten transaction would keep its locks all that time." if role == "postgres" else
             "the task asks for a few seconds, because the consumer waits all that time for an answer."), allowed, shown)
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
    for _ in range(7):  # once the root is gone, the queue behind it needs a moment on a busy computer
        result = trial(pay)
        if result != "waiting" or one("""SELECT count(*) FROM pg_stat_activity WHERE datname = 'gridpay' AND application_name = 'tariff-analysis'
                                         AND state LIKE 'idle in transaction%'"""):
            break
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
                          "it on the database: a plain SET ends with the session that ran it.", "12-recharges-frozen/timeout.sql")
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
    got = answer_of("13-deadlocks/deadlock.sql", ["meter_a", "meter_b"])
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
    return tidy(name_remark(got, ["meter_a", "meter_b"]))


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
            by_number = one("SELECT count(*) FROM pg_locks WHERE NOT granted AND locktype = 'advisory'")
            t0 = time.time()
            third = worker(*others, "labbox-check", "300ms")
            took = time.time() - t0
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
                   if "no destination" in errs[0] else " A settlement that meets another one has to wait for it. NOWAIT gives up at once: leave it out."
                   if errs[0].startswith("55P03 could not obtain") else "")
        fail(f"A settlement failed: {errs[0]}.{perform}")
    if third and third.startswith("55P03"):
        fail("While two workers settled 1207 and 3388, a third settlement on two other wallets had to wait too. Lock only the "
             "rows of p_from and p_to: otherwise every settlement of the month end stands in one queue.",
             "settle(2002, 4004, ...) does not wait", "it waited for a lock")
    if third:
        fail(f"A settlement on two other wallets failed: {third}")
    moved = {m: after.get(m, 0) - b for m, b in before.items()}
    if moved == {**moved, others[0]: -100, others[1]: 100} and (moved[pair[0]] or moved[pair[1]]):
        fail("Two settlements crossed, both ended without an error, and only one of them moved its money. The deadlock is still there, and the function "
             "hides it (an EXCEPTION block?): the bank never hears that a settlement is missing. Lock both wallets first, ordered by meter_id, and let "
             "errors through.", f"{pair[0]} and {pair[1]}: +100 and -100, together 0", f"{pair[0]}: {moved[pair[0]]:+d}, {pair[1]}: {moved[pair[1]]:+d}")
    if moved != {pair[0]: 0, pair[1]: 0, others[0]: -100, others[1]: 100}:
        fail("settle no longer moves the money. settle(2002, 4004, 100) should take 100 paise from wallet 2002 and add them to "
             "4004: keep the two UPDATEs as they were.", "2002: -100, 4004: +100",
             f"2002: {moved.get(others[0]):+d}, 4004: {moved.get(others[1]):+d}")
    if took < 0.49:
        fail("No deadlock any more, but settle no longer waits for the audit line: PERFORM pg_sleep(0.5) stands for it. Keep the half second. "
             "The locks have to hold while it lasts.", "half a second or more", f"{took * 1000:.0f} ms")
    if by_number:
        fail("Two settlements cannot meet in a deadlock any more. But pg_advisory_xact_lock locks a number, not the wallets: a transfer, or a "
             "colleague in psql, does not know of it, and can still lock the two rows in the opposite order. Lock the rows of p_from and p_to "
             "themselves, with FOR UPDATE.", "both rows locked, by meter_id", "an advisory lock")
    # Two rows locked by one statement without ORDER BY: tonight's plan finds them in order, and nothing promises that.
    code = re.sub(r"--[^\n]*", "", one("SELECT prosrc FROM pg_proc WHERE oid = to_regprocedure('settle(integer,integer,integer)')"))
    a_lock = r"\b(?:perform|select)\b(?:(?!\b(?:perform|select)\b)[^;])*?\bfor\s+(?:no\s+key\s+)?update\b"
    for lock in re.findall(a_lock, code, re.I):
        words = set(re.findall(r"\w+", lock.lower()))
        by = re.search(r"\border\s+by\s+(?:\w+\.)?(balance_paise|updated_at|ctid)\b", lock, re.I)
        if by and {"p_from", "p_to"} <= words:
            fail(f"No deadlock this time. But ORDER BY {by[1]} is an order that changes: every settlement gives a wallet another {by[1]}, so two workers "
                 "can see the two rows in opposite orders. A wallet's meter_id never changes: order by that.", "ORDER BY meter_id",
                 f"ORDER BY {by[1]}")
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
    rel, columns = "14-vacuum/bloat.sql", ["table_name", "live", "dead", "dead_pct", "size", "last_autovacuum"]
    if one("SELECT to_regclass('public.labbox_empty')") is not None:  # until 25 December 2026 Check could leave its own table behind
        with connect() as c:
            c.execute("DROP TABLE public.labbox_empty")
    by_autovacuum = "SELECT relname FROM pg_stat_user_tables WHERE last_autovacuum IS NOT NULL"
    cleaned = {r[0] for r in rows(by_autovacuum)}
    got = answer_of(rel, columns)
    for r in got:
        r[0] = r[0].removeprefix("public.")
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
    order = _asks_for_order(got, "n_dead_tup DESC")

    def with_an_empty_table(c):
        """The same report in a database with one new, empty table. The transaction is rolled back."""
        c.execute("CREATE TABLE labbox_empty (x integer)")
        c.execute("SET LOCAL transaction_read_only = on")
        try:
            with c.transaction():
                run_statements(c, rel)  # never the file's own COMMIT: it would keep the new table
        except (errors.LockNotAvailable, errors.QueryCanceled):  # a busy computer, and not the report
            return None
        except psycopg.Error as e:
            return str(e).splitlines()[0]
    stops = trial(with_an_empty_table)
    if stops:
        zero = (" 0 live and 0 dead rows make a division by zero. The step before shows what helps: nullif(..., 0) around the number "
                "you divide by." if "division by zero" in stops else "")
        fail("Right for tonight's tables. But Check also ran your report in a database with one new, empty table (and took that table "
             f"away again), and there it stops.{zero}", "a row with an empty dead_pct", stops)
    # Tonight only wallets has dead versions. A copy of the view with other numbers shows whether the order and the percentage hold for all.
    numbers = {"wallets": (900, 100, "10.0"), "consumers": (300, 700, "70.0"), "meters": (1000, 500, "33.3"), "recharges": (8000, 300, "3.6")}
    again = another_night(rel, "CREATE TEMP TABLE pg_stat_user_tables AS SELECT * FROM pg_catalog.pg_stat_user_tables; " + "; ".join(
        f"UPDATE pg_stat_user_tables SET n_live_tup = {a}, n_dead_tup = {d} WHERE relname = '{t}'" for t, (a, d, _) in numbers.items()),
        "SELECT relname FROM pg_stat_user_tables WHERE n_dead_tup > 0 ORDER BY n_dead_tup DESC", columns)
    if again and "pg_stat_user_tables" in sql_text(rel).lower():
        for r in again[0]:
            r[0] = r[0].removeprefix("public.")
        now, right = [r for r in again[0] if r[0] in numbers], [r[0] for r in again[1]]
        if [r[0] for r in now] != right:
            fail("Right for tonight, when only wallets has dead versions. Check also ran your report with a copy of the view in which four tables "
                 "have some, and there it did not begin with the most: order by n_dead_tup, the number of dead versions, and DESC.",
                 ", ".join(right), ", ".join(r[0] for r in now))
        for r in now:
            live, dead_now, pct = numbers[r[0]]
            try:
                fits = abs(float(r[3].strip(" %")) - float(pct)) < 0.01
            except ValueError:
                fits = False
            if not fits:
                fail(f"Right for tonight. But with {live:,} live and {dead_now:,} dead versions, dead_pct should be {pct}: 100.0 times the dead, divided by "
                     "live and dead together, with one decimal.", pct, r[3] or "nothing")
    well_named(got, columns, "n_dead_tup AS dead")
    return tidy(*beside(rel, got), order)


def vacuum_blocker():
    old = rows("""SELECT pid, application_name FROM pg_stat_activity
                  WHERE application_name = 'nightly-export' AND backend_xmin IS NOT NULL""")
    dead = one("SELECT n_dead_tup FROM pg_stat_user_tables WHERE relname = 'wallets'")
    if old:
        hint = (" VACUUM ran, and could not remove them: the export's snapshot might still need them."
                if dead and dead >= 300000 and one("SELECT last_vacuum IS NOT NULL FROM pg_stat_user_tables WHERE relname = 'wallets'") else "")
        fail(f"The nightly export (pid {old[0][0]}) still holds the oldest snapshot, idle in transaction." + hint,
             "no session holding a snapshot from before the updates", f"pid {old[0][0]}, nightly-export")
    # VACUUM FULL and REPACK write the table new and leave the counter as it was: then the size tells (22 MB with the dead versions).
    if (dead is None or dead > 50000) and one("SELECT pg_relation_size('wallets')") > 8 * 1024 * 1024:
        other = rows("""SELECT application_name, pid FROM pg_stat_activity WHERE backend_xmin IS NOT NULL AND pid <> pg_backend_pid()
                        AND age(backend_xmin) > 8 ORDER BY age(backend_xmin) DESC LIMIT 1""")
        if other:
            fail(f"The export is gone, but another session holds an old snapshot as well: {other[0][0] or 'one without a name'} (pid {other[0][1]}), so "
                 "VACUUM may not remove the dead versions yet." + (" It belongs to a replica that still runs, from chapter 18: stop it with pg_ctl -D "
                 "/tmp/replica -m fast stop." if other[0][0] == "walreceiver" else " Is a transaction of your own still open?") +
                 " Then run VACUUM again.", "no old snapshot", other[0][0])
        fail("The export is gone, but wallets still carries its dead row versions. Run VACUUM wallets (autovacuum would "
             "get there within a minute or two). If your file has both statements in the right order, VACUUM began before the "
             "session was really gone: run the file again.", "fewer than 50000 dead", dead)
    by_itself = one("""SELECT last_autovacuum IS NOT NULL AND (last_vacuum IS NULL OR last_autovacuum > last_vacuum)
                       FROM pg_stat_user_tables WHERE relname = 'wallets'""")
    if by_itself and not any(re.match(r"(vacuum|repack)\b", s, re.I) for s in statements(sql_text("14-vacuum/horizon.sql"))):
        fail("The export is gone, and autovacuum has cleaned wallets in the meantime. That was its work, not yours: it comes once a minute, and "
             "nobody waits for it at night. Write the VACUUM of wallets that says what it did into horizon.sql, and run the file.",
             "a VACUUM of wallets in horizon.sql", "only the session ended")


PASS["find_bloat"] = "A bloat report: wallets carried eight dead versions for every live row."
PASS["vacuum_blocker"] = "The oldest snapshot is gone, and VACUUM removed the dead versions it had been protecting."
chapter("vacuum", find_bloat=find_bloat, vacuum_blocker=vacuum_blocker)


# ---------- chapter 15: too many connections ----------

def conn_limit():
    limits = dict(rows("SELECT rolname, rolconnlimit FROM pg_roles"))
    limit, whole = limits.get("reports"), one("SELECT datconnlimit FROM pg_database WHERE datname = 'gridpay'")
    if 0 <= whole < 50:
        fail(f"The database gridpay itself has a limit of {whole} connections now, for all its users together: the recharge API cannot open a "
             "new one. Take it away with ALTER DATABASE gridpay CONNECTION LIMIT -1; and set the limit on the role reports.",
             "a limit for reports only", f"{whole} for the whole database")
    if limit is None:
        fail("There is no role reports any more, so the report tool cannot sign in at all. " + AGAIN, "the role reports", "no such role")
    if limit < 0:
        fail("The reports role has no connection limit yet (-1 means unlimited).", "CONNECTION LIMIT 5", limit)
    if limit != 5:
        fail(f"The report tool may hold 5 connections, and with your limit it can hold {limit}.", "CONNECTION LIMIT 5", limit)
    if limits["recharge_api"] >= 0:
        fail(f"reports has its limit, but recharge_api still has the one from the example, {limits['recharge_api']}: the recharge API gets no "
             "new connection. Take it away: ALTER ROLE recharge_api CONNECTION LIMIT -1;", "no limit for recharge_api", limits["recharge_api"])
    for _ in range(60):  # a session that was told to end needs a moment on a busy computer
        held = one("SELECT count(*) FROM pg_stat_activity WHERE usename = 'reports'")
        if held <= limit:
            break
        time.sleep(0.25)
    if held > limit:
        cancel = "pg_cancel_backend" in " ".join(statements(sql_text("15-connections/limits.sql"))).lower()
        fail(f"The limit applies to new connections: the report tool still holds {held} it opened before. End them." + (
             " (pg_cancel_backend stops a query, and these sessions run none. pg_terminate_backend ends a session.)" if cancel else ""),
             f"at most {limit}", held)
    api = one("SELECT count(*) FROM pg_stat_activity WHERE application_name = 'recharge-api'")
    if api < 20:
        fail("The report tool is cut down, but sessions of the recharge API were ended as well, and it needs them. " + AGAIN,
             "20 sessions of recharge-api", api)
    if held < limit:
        try:
            _as("reports").close()
        except psycopg.OperationalError as e:
            fail("The report tool holds nothing now, and it cannot come back: a new connection as reports is refused. It may hold five.",
                 "five connections for reports", " ".join(str(e).split()).rsplit("FATAL: ", 1)[-1])


class Client:
    """One client of PgBouncer, with a thread of its own for every call: a call that has to wait can be left waiting."""

    def __init__(self, app):
        self.app, self.conn, self.error = app, None, None

    def _work(self, begin):
        try:
            if self.conn is None:
                self.conn = psycopg.connect(host="workspace", port=6432, user="recharge_api", password="labpass", dbname="gridpay",
                                            connect_timeout=30, application_name=self.app, autocommit=True)
            self.conn.execute("BEGIN")
            self.conn.execute("SELECT 1")
            if not begin:
                self.conn.execute("COMMIT")
        except Exception as e:  # psycopg's errors, and what a connection says that was closed while it waited
            self.error = " ".join(str(e).split())

    def transaction(self, seconds, stay_inside=False):
        """Runs a short transaction, or begins one and stays in it. True when it got through within these seconds."""
        self.thread = threading.Thread(target=self._work, args=(stay_inside,), daemon=True)
        self.thread.start()
        self.thread.join(seconds)
        return not self.thread.is_alive()

    def close(self):
        if self.conn is not None:
            self.conn.close()


def use_pooler():
    held = one("SELECT count(*) FROM pg_stat_activity WHERE usename = 'reports'")
    if held > 60:
        fail(f"The report tool holds {held} connections, so Postgres has no room for the ten of the pool. Do the first task before this one: run "
             "limits.sql. (After a break the incident is set up again, and with it these connections.)", "room for 10 server connections",
             f"{held} connections of reports")
    first = Client("labbox-check")
    first.transaction(40)
    first.close()
    if first.conn is None:
        said = first.error or "no answer within 40 seconds"
        if "refused" in said or "could not translate" in said or "time" in said:
            ini = learner_file("15-connections/pgbouncer.ini").read_text(errors="replace")
            port = re.search(r"^\s*listen_port\s*=\s*(\d+)", ini, re.M)
            fail("Nothing answers on your machine's port 6432. Start PgBouncer from the chapter's folder: pgbouncer -d pgbouncer.ini. If it does not "
                 "stay up, it says why, on the screen or in pgbouncer.log." + (
                 " listen_addr lets only your own machine in: it has to be 0.0.0.0, as it was."
                 if re.search(r"^\s*listen_addr\s*=\s*(127\.|localhost)", ini, re.M) else
                 f" listen_port is {port[1]} in your file: it has to be 6432, as it was." if port and port[1] != "6432" else ""),
                 "an answer on port 6432", said[:200])
        fail("PgBouncer runs, but a client of recharge_api gets an error from it. " + (
             'It checks passwords with userlist.txt, which needs the line "recharge_api" "labpass".' if "auth" in said.lower() else
             "The reason is in pgbouncer.log."), "SELECT 1 through port 6432", said[:200])
    reload = "then let PgBouncer read its file again: kill -HUP $(cat pgbouncer.pid) in the chapter's folder."
    # Nothing here depends on the speed of the computer: a client either gets a server connection, or it waits until another one lets go.
    clients, slowest = [], 0.0
    try:
        for i in range(40):  # one after the other: connect, run a transaction, stay connected
            c, t0 = Client("labbox-check-pool"), time.time()
            clients.append(c)
            through = c.transaction(max(15, 6 * slowest))
            slowest = max(slowest, time.time() - t0) if through else slowest
            if c.error:
                why = (" pool_mode = statement does not allow a transaction of several statements. The task asks for transaction."
                       if "statement pooling" in c.error else " max_client_conn is too small for them." if "max_client_conn" in c.error or
                       "no more connections" in c.error else "")
                fail(f"Client number {i + 1} of 40 got an error from PgBouncer: {c.error[:150]}.{why}", "40 clients served", f"{i} served")
            if not through:
                fail(f"Only {i} of 40 clients could run a transaction. They are idle now, and each still keeps its server connection, so number "
                     f"{i + 1} waits. In transaction mode a connection goes back to the pool at each COMMIT. Set pool_mode, " + reload,
                     "40 clients served by 10 connections", f"{i} served, the next one waiting")
        inside, slowest = 0, 0.0
        patience = 8 if "reserve_pool_size" in learner_file("15-connections/pgbouncer.ini").read_text(errors="replace") else 4  # it opens after 5 s
        for c in clients[:11]:  # now they begin a transaction and stay in it: how many get a server connection at the same moment?
            t0 = time.time()
            if not c.transaction(max(patience, 8 * slowest), stay_inside=True) or c.error:
                break
            slowest, inside = max(slowest, time.time() - t0), inside + 1
        if inside > 10:
            fail("More than 10 clients got a server connection at the same moment. Keep at most 10 per user and database (default_pool_size; "
                 "without it the pool has 20" + ("; reserve_pool_size adds to it: leave that out" if patience == 8 else "") + "), " + reload,
                 "10 or fewer", f"{inside} or more")
        print(f"pooler: 40 clients, at most {inside} server connections", flush=True)
    finally:
        for c in clients:
            c.close()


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
    source = re.search(r"^;\s+dbname: (\S+)", toc, re.M)
    if source and source.group(1) != "gridpay":
        fail(f"gridpay.dump is a backup of the database {source.group(1)}. The last word of the pg_dump command names the database: gridpay.",
             "dbname: gridpay", f"dbname: {source.group(1)}")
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
    keys = one("SELECT count(*) FROM pg_constraint WHERE contype = 'p' AND connamespace = 'public'::regnamespace", dbname="gridpay_restore")
    if keys < 5:
        fail("Every row came back, but not the primary keys and indexes: the end of the restore is missing. Did pg_restore stop early, or did it get "
             "only a --section? Start again with dropdb gridpay_restore.", "5 primary keys", keys)
    number = "SELECT 'public.recharges'::regclass::oid"
    if one(number) == one(number, dbname="gridpay_restore"):
        fail("gridpay_restore is a copy that the server made itself (CREATE DATABASE ... TEMPLATE gridpay), so it says nothing about your file. A backup "
             "is tested when its own file has been restored: dropdb gridpay_restore, createdb it again, and pg_restore into it.",
             "restored from gridpay.dump", "a copy of gridpay")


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
    # What the script does, without its comments (also those behind a command) and without what it says with echo.
    script = re.sub(r"(?m)^\s*(#|echo\b|printf\b).*|\s#.*", "", learner_file("16-backups/nightly_backup.sh").read_text(errors="replace")).replace("\\\n", " ")
    leaves_out = re.search(r"--exclude[\w-]*", script) or re.search(r"\bpg_dump\b.*?\s(-T\S*|-N\S*|--schema-only|-s)(?=\s|$)", script)
    if leaves_out:
        fail(f"Last night's backup restored {nightly[1]} recharges, and the nightly script still has the option {leaves_out[leaves_out.lastindex or 0]}, "
             "which leaves something out. Fix nightly_backup.sh.", "a script that backs up everything", leaves_out[leaves_out.lastindex or 0])
    toc = _toc("16-backups/nightly.dump")
    if toc is None:
        fail("Run the fixed script once (bash nightly_backup.sh, from the chapter's folder) to prove it works. It has to leave its file there, "
             "nightly.dump, as before.", "16-backups/nightly.dump", "missing")
    if not toc:
        fail("16-backups/nightly.dump is not a file that pg_restore can read. Keep --format=custom in the script, as it was, and run it again.",
             "the custom format", "another format")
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
    if not (base / "backup_label").is_file():
        fail("17-pitr/base was started as a server: its backup_label is gone, and with it the place where a recovery begins. A base backup "
             "stays as it is, and only copies of it are started. Stop that server, remove base, and take the backup again.",
             "base/backup_label", "missing")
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
    for _ in range(75):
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
    if not (W / "17-pitr" / "receivewal.log").is_file():
        fail("The archive and the backup are right. But the messages of pg_receivewal do not go to 17-pitr/receivewal.log, so when it stops one "
             "night, nobody can read why. Stop it, and start it again with its messages in that file: the slot keeps the WAL in the meantime.",
             "17-pitr/receivewal.log", "no such file")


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
    # The log of the last start says how the recovery went (pg_ctl adds to the log at every start).
    log_file = W / "17-pitr" / "restore.log"
    last = log_file.read_text(errors="replace").rsplit("starting PostgreSQL", 1)[-1] if log_file.is_file() else ""
    if count == 0:
        target = re.search(r"starting point-in-time recovery to (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d[.\d]*[+-]\d\d)", last)
        why = "Recover a copy to just before the DELETE on port 5433, look at its wallets, then copy their rows back into gridpay."
        if target and one("SELECT %s::timestamptz >= max(at) FROM support_log WHERE action = 'bulk fix done'", (target[1],)):
            why = (f"restore.log says that the target of your copy was {target[1]}. That is after the DELETE: the target has to lie between the two "
                   "lines of support_log. Stop that server, remove /tmp/restore, and start again from base.")
        elif "recovery ended before configured recovery target" in last:
            why = ("restore.log says that the recovery ended before it reached your target: the archive holds nothing that late. The segment with the "
                   "DELETE has to be finished first (SELECT pg_switch_wal()). Then remove /tmp/restore, and start again from base.")
        fail("gridpay's wallets are still empty. " + why, 50000, 0)
    if count != 50000 or total != want:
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
    other = wallets_changed()
    if other > 1000:
        fail(f"The number of wallets and their total are right, but {other:,} wallets do not have their own consumer's balance. Copy the rows "
             "back from the recovered server.", "each wallet as it was", f"{other:,} with another balance")


PASS["archive_on"] = "A base backup and a continuous WAL archive: every change from now on can be replayed."
PASS["recover_point"] = "Recovered to the second before the DELETE, and every wallet is back, to the paisa."
chapter("pitr", archive_on=archive_on, recover_point=recover_point)


# ---------- chapter 18: a replica for the reports ----------

def _replica():
    try:
        return psycopg.connect(host="workspace", port=5433, user="postgres", password="labpass", dbname="gridpay",
                               connect_timeout=15, application_name="labbox-check", autocommit=True)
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
        for _ in range(50):  # just after its start a replica is still catching up
            streams = rows("SELECT 1 FROM pg_stat_replication WHERE state = 'streaming' AND application_name <> 'pg_receivewal'")
            if streams or not rows("SELECT 1 FROM pg_stat_replication WHERE application_name <> 'pg_receivewal'"):
                break
            time.sleep(0.2)
        slot = rows("SELECT active FROM pg_replication_slots WHERE slot_name = 'reports_replica'")
        if not streams:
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
        for _ in range(125):
            if r.execute("SELECT pg_wal_lsn_diff(pg_last_wal_replay_lsn(), %s::pg_lsn) >= 0", (target,)).fetchone()[0]:
                return
            time.sleep(0.2)
    fail("The replica did not replay the primary's latest WAL within 25 seconds. Is a long report holding the replay back?",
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
    for _ in range(150):  # the first feedback comes within wal_receiver_status_interval (10 s), or later on a busy computer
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
        except errors.LockNotAvailable:
            raise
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

    def may(*rights):
        return rows("""SELECT c.relname, p FROM pg_class c, unnest(%s::text[]) AS p WHERE c.relkind = 'r'
                       AND c.relnamespace = 'public'::regnamespace AND has_table_privilege('auditor', c.oid, p) ORDER BY 1, 2""", (list(rights),))
    write = may("INSERT", "UPDATE", "DELETE", "TRUNCATE")
    if write:
        groups = [r[0] for r in rows("""SELECT g.rolname FROM pg_auth_members m JOIN pg_roles g ON g.oid = m.roleid
                                        WHERE m.member = 'auditor'::regrole AND g.rolname <> 'pg_read_all_data' ORDER BY 1""")]
        fail(f"auditor may {write[0][1]} in {write[0][0]}" + (f" and has {len(write) - 1} more rights to change something" if len(write) > 1 else "") +
             ". An auditor must change nothing." + (f" The role is a member of {', '.join(groups)}: that may be where it comes from." if groups else ""),
             "only SELECT", ", ".join(f"{p} on {table}" for table, p in write[:4]))
    tables = {r[0] for r in rows("SELECT relname FROM pg_class WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace")}
    blind = sorted(tables - {r[0] for r in may("SELECT")})
    if blind:
        fail(f"auditor cannot read {', '.join(blind)}. It has to read every table of Gridpay.", "SELECT on every table",
             f"permission denied for {len(blind)} of {len(tables)} tables")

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
    code = " ; ".join(statements(roles.read_text(errors="replace"))) if roles.is_file() else ""
    if re.search(r"\bPASSWORD\s+(E?'|\$)", code, re.I):
        fail("The rights are right, but roles.sql holds the password in plain text, for everyone who can read the file. Take "
             "it out, and set the password with psql -c '\\password auditor'.", "no password in roles.sql", "PASSWORD '...'")
    try:
        psycopg.connect(**{**PG, "user": "auditor", "password": "labpass"}, dbname="gridpay").close()
    except psycopg.OperationalError:
        fail("The rights are right, but auditor cannot log in with the password labpass yet. Set it with "
             "psql -c '\\password auditor' (type labpass twice).", "auditor logs in", "password authentication failed")
    if rows(r"""SELECT 1 FROM pg_stat_statements WHERE query ~* '\mauditor\M' AND query ~* $q$password\s+'labpass'$q$"""):
        fail("The account is right, but its password was once sent as part of an SQL statement, and it stands in plain text in "
             "pg_stat_statements now, for everyone who may read the statistics. Set it again with psql -c '\\password auditor', and "
             "clear the statistics: SELECT pg_stat_statements_reset();", "no password in the statistics", "PASSWORD 'labpass'")


def row_security():
    if not one("SELECT relrowsecurity FROM pg_class WHERE oid = 'consumers'::regclass"):
        some = one("SELECT count(*) FROM pg_policy WHERE polrelid = 'consumers'::regclass")
        fail("Row-level security is still off for consumers" + (f", so your {some} policies do nothing" if some else "") +
             ". ALTER TABLE ... ENABLE ROW LEVEL SECURITY switches it on.", "on", "off")
    want = dict(rows("SELECT circle_id, count(*) FROM consumers GROUP BY 1"))
    everyone = sum(want.values())
    condition = " ".join(r[0] or "" for r in rows("SELECT pg_get_expr(polqual, polrelid) FROM pg_policy WHERE polrelid = 'consumers'::regclass"))

    def seen(role):
        got = _as_role(role, "SELECT count(*), count(DISTINCT circle_id), min(circle_id) FROM consumers")
        if isinstance(got, str):
            fail(f"{role} cannot read consumers: {got}", "rows", got)
        return got[0]
    for role, circle in (("circle_satara", 3), ("circle_kolhapur", 4)):
        n, circles, first = seen(role)
        if n != want[circle] or circles != 1 or first != circle:
            if n == 0:
                why = (" The policy asks for session_user, the role that logged in. SET ROLE, as in whoami.sql, changes current_user."
                       if "SESSION_USER" in condition.upper() else " No policy lets it see a row: is there one for circle_staff, and does "
                       "its condition find the office in staff_circles?")
            elif n == everyone:
                why = " One of the policies lets it see every row. Policies are added up with OR, and one without TO counts for every role."
            elif circles == 1:
                why = " It sees another office's circle. The condition has to depend on the role that asks: current_user."
            else:
                why = " It sees the circles of other offices too: the subquery has to pick the one row of staff_circles for current_user."
            fail(f"{role} should see exactly the {want[circle]} consumers of its own circle." + why, want[circle], n)
    for role in ("recharge_api", "auditor"):
        if not one("SELECT count(*) FROM pg_roles WHERE rolname = %s", (role,)):
            continue
        n = seen(role)[0]
        if n != everyone:
            fail(f"{role} now sees {n} consumers: with row-level security on, a role with no policy sees no rows at all. "
                 f"Give {role} a policy that lets it see every consumer.", everyone, n)
    for what, sql in (("change", "UPDATE consumers SET phone = phone WHERE id = 1 RETURNING id"),
                      ("add", "INSERT INTO consumers (id, name, circle_id, phone, joined_on) "
                              "SELECT max(id) + 1, 'Check', 1, '0', current_date FROM consumers RETURNING id")):
        got = _as_role("recharge_api", sql)
        if isinstance(got, str) or not got:
            fail(f"recharge_api sees every consumer, but it can no longer {what} one. Its policy must cover writing too, not "
                 "only SELECT.", f"recharge_api can {what} a consumer", got if isinstance(got, str) else "0 rows changed")
    for role in ("circle_satara", "circle_kolhapur"):
        for right in ("INSERT", "UPDATE", "DELETE"):
            if one("SELECT has_table_privilege(%s, 'consumers', %s)", (role, right)):
                fail(f"{role} sees the right consumers, but it may also {right} in the table. The offices read only.", "only SELECT", right)

    def third_office(c):
        """A new office in the circle Sangli: its role joins circle_staff and gets its line in staff_circles."""
        c.execute("CREATE ROLE labbox_office IN ROLE circle_staff")
        c.execute("INSERT INTO staff_circles VALUES ('labbox_office', 5)")
        c.execute("SET LOCAL ROLE labbox_office")
        return c.execute("SELECT count(*), min(circle_id), max(circle_id) FROM consumers").fetchone()
    n, low, high = trial(third_office)
    if (n, low, high) != (want[5], 5, 5):
        fail(f"Right for the two offices of today. Then Check opened a third one for a moment, with its line in staff_circles (circle 5), and "
             f"it sees {n} consumers in the place of {want[5]}. The policy should be for the group circle_staff, and look the circle up in "
             "staff_circles: then a new office needs no new policy.", want[5], n)


PASS["readonly_role"] = "The auditor reads every table, today's and tomorrow's, and can change nothing."
PASS["row_security"] = "Each circle office sees only its own consumers; the recharge API and the auditor still see them all."
chapter("security", readonly_role=readonly_role, row_security=row_security)


# ---------- chapter 20: the capstone, a 2 a.m. incident ----------

def capstone_fix():
    if rows("SELECT 1 FROM pg_stat_activity WHERE application_name = 'psql-support' AND state LIKE 'idle in transaction%'"):
        cancel = any("pg_cancel_backend" in s.lower() for s in statements(sql_text("20-capstone/fix.sql")))
        fail("Recharges for meter 4242 still wait: something is holding its wallet's row. Follow blocked_by in "
             "pg_stat_activity to the root (chapter 12)." + (" (pg_cancel_backend stops a running query. The root runs none, so it noticed nothing.)"
                                                            if cancel else ""), "the root blocker gone", "still there")

    def pay(c):
        try:
            with c.transaction():
                c.execute("UPDATE wallets SET balance_paise = balance_paise + 100 WHERE meter_id = 4242")
            return None
        except errors.LockNotAvailable:
            return "waiting"
    if all(trial(pay) == "waiting" for _ in range(7)):  # the recharges that stood in the queue need a moment on a busy computer
        fail("A recharge for meter 4242 still waits on a lock. Is a transaction of your own still open in another terminal?",
             "the update finishes", "still waiting")
    broken = rows("""SELECT c.relname FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
                     WHERE i.indrelid = 'recharges'::regclass AND NOT i.indisvalid""")
    if broken:
        fail(f"The index {broken[0][0]} is invalid (a CONCURRENTLY build did not finish). Drop it and build it again.")
    worst, seq = history_time()
    if seq or worst > 5:
        fail("The History tab still reads the whole recharges table (chapter 5)." + why_seq_scan("20-capstone/fix.sql") if seq else
             "The History tab uses an index now, and is still slow.", "an index scan under 5 ms", f"{'Seq Scan, ' if seq else ''}{worst:.1f} ms")
    history_index()


def capstone_prevent():
    setting = "idle_in_transaction_session_timeout"
    source = good_timeout(setting, "postgres", 10_000, 300_000, "'60s' or '1min'",
                          f"Forgotten transactions on gridpay can still last for ever: a new session has no {setting}. Set it "
                          "on the database (chapter 12).", "20-capstone/prevent.sql")
    everyone = one("""SELECT count(*) FROM pg_db_role_setting s, unnest(s.setconfig) AS c WHERE s.setrole = 0 AND c LIKE %s
                      AND s.setdatabase IN (0, (SELECT oid FROM pg_database WHERE datname = 'gridpay'))""", (setting + "=%",))
    if source in ("user", "database user") and not everyone:
        fail(f"Only the role postgres gets {setting}, and the next forgotten transaction may belong to another role. Set it "
             "on the database gridpay.", "every new session on gridpay", "sessions of postgres only")
    source = good_timeout("lock_timeout", "recharge_api", 1_000, 10_000, "'3s'",
                          "A recharge that waits for a lock still hangs: a new session of recharge_api has no lock_timeout. "
                          "Set it on that role, a few seconds.", "20-capstone/prevent.sql")
    if source not in ("user", "database user"):
        fail("Recharges now give up after a while, but so does everyone else on this database: a migration or a backup may "
             "have good reasons to wait longer. Set lock_timeout on the role recharge_api, and reset the other one.",
             "a setting of recharge_api", f"a setting of the {'database' if source == 'database' else 'whole server'}")
    ms, shown, source = _in_force("lock_timeout", "postgres")
    if ms:
        fail(f"recharge_api has its lock_timeout, but your own role gets one as well ({shown}), and it is not the only one: the first try is "
             "still there. A migration or a backup may have good reasons to wait longer. Take it back: "
             f"{_take_back('lock_timeout', source, 'postgres')}", "only recharge_api", f"postgres: {shown}")
    return tidy(*_good_report(learner_file("20-capstone/report.md").read_text(errors="replace")))


# The four parts of report.md: what each one is about, the starter's TODO for it, and what people call it. The headings, the clock times and the two
# causes are found in any words. What the check cannot judge passes, and tidy() says what a good report has there.
HOURS = r"(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|\d{1,2})"
PARTS = {
    "timeline": ("what happened when", "what happened when, from the first alert to the fix: clock times, what you saw, what you did",
                 r"time ?-?lines?|what happened( when)?|chronology|(sequence|course) of (the )?(events|night)|events|(incident |event )?log"),
    "cause": ("why it happened", "the two causes (one holds a row, one makes a query slow), and how you found each one: which view, which plan",
              r"(root )?caus\w*|(root )?reasons?|why( it happened| did it happen)?|what caused \w+|diagnosis|analysis"),
    "fix": ("what you changed", "what you changed tonight, and how you checked it worked",
            r"fix(es|ed)?|resolution|repairs?|remedy|solutions?|mitigation|recovery|what (i|we) (changed|did|repaired|fixed)( tonight)?|changes|"
            r"(immediate )?actions? taken|immediate actions?"),
    "prevention": ("what stops it next time", "what you changed so it cannot happen this way again, and what you would still do in daylight",
                   r"prevent\w*( measures| actions)?|next (time|steps)|follow[ -]?ups?|action items|actions|measures|lessons( learne?[dt])?|improvements?|"
                   r"recommendations?|(in|for) (the )?future|never again"),
}
CLOCK = re.compile(
    r"(?<![\d.:])\d{1,2}\s?:\s?[0-5]\d|(?<![\d.:/])\d{1,2}\.[0-5]\d(?![\d.]|\s?(ms|s|sec|seconds|%|[kmg]b)\b)|\b\d{1,2}\s?h\s?[0-5]\d\b|"
    r"\b0\d[0-5]\d\s?(h|hrs?|hours)?\b(?!-)|\b[12]\d[0-5]\d\s?(h|hrs?|hours|ist|utc)\b|\b\d{1,2}\s?(a\.?\s?m|p\.?\s?m)\b|"
    rf"\b{HOURS}\s?o\s?'?\s?clock\b|\b(minutes?|quarter|half|twenty|{HOURS[1:-1]})\s+(past|to|after)\s+{HOURS}\b|"
    rf"\b{HOURS}\s+((in the|at)\s+(early\s+)?(morning|night)|baje)\b")


def _any(*forms):
    return re.compile("|".join(forms))


_T = r"(transactions?|transcations?|transations?|txns?|tx)"
_I = r"\b(\w*_idx|idx|(re)?index\w*|indices|indeks|access path)\b"
# Why the recharges had to wait: a transaction that was left open, or its lock.
HELD = _any(
    rf"\b{_T}\b", r"\b(un)?commit", r"\broll(ed)?[ -]?back", r"\bidle\b", r"\bblock(s|ed|ing|er|ers)?\b", r"\bblocked_by\b", r"\block(s|ed|ing)?\b",
    r"\bbegin\b", r"\b(held|hold|holds|holding|kept|keeps|keeping|owned)\b.{0,25}\b(row|wallet)\b", r"\b(row|wallet)\b.{0,50}\b(held|holding|stuck)\b",
    r"\b(wait\w*|queue\w*|chain)\b[^.;]{0,40}\b(session|psql|support|engineer|colleague|somebody|someone)\b", r"\bleft\b.{0,30}\b(open|hanging|unfinished)\b",
    r"\b(unfinished|half-?done|pending|incomplete)\b.{0,30}\b(update|change|correction|fix|repair|work)\b",
    r"\b(session|psql|terminal|update|change|fix|correction)\b.{0,40}\b(open|pending|incomplete|not (yet )?(finished|closed|saved|ended|completed)|"
    r"never (finished|closed|saved|ended|completed)|nobody (had )?closed|forgotten|hanging|did not finish|khul[ai])\b")
NOT_HELD = _any(
    r"\b(no|not a|not any|without( any| a)?|nobody (held|had|has|holds)( a| any)?|neither( a)?|nor( a)?|(was|is)n't (a|any))\s+(\w+\s+)?"
    rf"(locks?|blockers?|{_T})\b", rf"\b(locks?|{_T})\b.{{0,20}}\b((was|is|were|are) not|(was|is)n't) (the (problem|cause|reason)|involved)\b")
# Why the History tab was slow: an index that is gone, or a table that is read from one end to the other.
_GONE = "(" + "|".join((
    r"drop\w*|remov\w*|delet\w*|gone|miss(ing|ed|es)?|lost|lack\w*|without|no longer|any ?more|any longer|absent|disappear\w*",
    r"not (there|present|available|found)",
    r"clean\w*|clear\w* away|t(ook|aken) away|thr(ew|own)|destroy\w*|wip\w*|eras\w*|(does|did|do)(n't| not) (exist|have)|never existed|less|hata\w*|nahi\w*",
    r"gayab|unused|need(s|ed)?|only (its |the |a )?primary key|only recharges_pkey|not (been )?(built|created)|badly (chosen|cleaned)|forgotten|wish\w*")) + ")"
NO_INDEX = _any(
    rf"\b(could|can)(n't| ?not) (\w+ )?use\b[^.;]{{0,20}}{_I}", rf"{_I}[^.;]{{0,90}}\b{_GONE}\b", rf"\b{_GONE}\b[^.;]{{0,90}}{_I}",
    r"\bno (\w+ ){0,2}(index|idx|indices|indexes)\b", r"\bseq(uential)?[ _.-]*scans?\b", r"\btable[ -]scans?\b", r"\brow by row\b",
    r"\brows removed by filter\b",
    r"\b(full|whole|entire|complete|poor[ia]|pur[ia]|all( of)?( the)?|every( single)?|each( of the)?)\s+(\w+\s+){0,3}"
    r"(tables?|tabels?|rows?|recharges?|records?|scans?)\b",
    r"\bscan\w*\b.{0,30}\b(million|table|all|every|everything|rows)\b", r"\btable\b.{0,20}\bfrom (the )?(start|beginning|top|first)\b",
    r"\b(read\w*|look\w*|walk\w*|go|went|check\w*|sort\w*)\b.{0,30}\b(everything|million|1,?000,?000|(ten|10) lakh)\b",
    r"\b(million|1,?000,?000|(ten|10) lakh|999,?98\d)\s+(\w+\s+)?(rows?|recharges?|records?)\b", r"\bonly\b.{0,25}\bprimary key\b")
INDEX_FINE = _any(
    rf"{_I}[^.;]{{0,40}}\b((was|is|were|are) (still )?(there|fine|ok|okay|good|present|used|valid|in place|not (the (problem|cause|reason)|involved))|"
    r"(has|had) nothing to do)\b")


# People tell the same in many other words. A clause that speaks of one side with words of its own counts too, with a remark. It does not count when it
# only says what the consumers saw, or that nobody knows.
WALLET_SIDE = re.compile(r"\b(4242|8812|wallets?|row|record|balance|psql|session|connection|manual\w*|by hand|edit\w*|recharge (api|problem|alert)|"
                         r"(first|other) (alert|one|cause|problem|thing)|alert (a|one|1)|"
                         r"support('s)? (session|tool|engineer|person|agent|desk|colleague|staff|executive|operator))\b")
HISTORY_SIDE = re.compile(r"\b(histor\w*|tab|pages?|index\w*|indice|scan\w*|plan(ner)?|clean-?\s?up|job|script|lookup|search|removal|counters?|"
                          r"(second|other) (alert|one|cause|problem|thing)|alert (b|two|2))\b")
UNKNOWN = re.compile(r"\b(not|nobody|no one|cannot|never)\s+(\w+ )?(know\w*|say|explain\w*|find|clear|sure|understand|look(ed)?)\b|"
                     r"n't (know|say|explain|find|look)|"
                     r"\bno (explanation|idea|clue|time|cause|reason)\b|\bun(known|clear)\b|\bwill (look|check|investigate|find|see|write)\b|\bby itself\b|"
                     r"\bto be (investigated|checked|clarified|found)\b|\bunder investigation\b|\bsee (the )?(above|below|timeline)\b")
SEEN = set("""
a about after again alert alerts all also and any are because been before being both but came can cause caused causes come consumer consumers could
cpu critical database did does during each errors even every everything failed failing first five for from get got gridpay had has have her here him
his how hundreds into its just last later like made many meter meters minutes more morning much night not now off only other our out over people
percent problem problems queries query really recharge recharges same second see seen she slow slower slowly some still such than that the their them
then there these they this time timed timeout timeouts times tonight too two up us use used user users very warning was way well went were what when
where which while who why will with working would yesterday you your
""".split())


def _told(cause, clear, denied, side):
    """How well a cause is told: "clear", "perhaps" (somebody's own words that this check cannot judge), or "" (not at all)."""
    cause = denied.sub(" ", cause)
    if clear.search(cause):
        return "clear"
    for sentence in re.split(r"[.;](?:\s|$)", cause):
        for clause in [] if UNKNOWN.search(sentence) else re.split(r",|\b(?:and|but|so|because|since|y|und)\b", sentence):
            if side.search(clause) and len([w for w in re.findall(r"[^\W\d_]{3,}", side.sub(" ", clause)) if w not in SEEN]) >= 1:
                return "perhaps"
    return ""


def _plain(text):
    """A text without its marks and line breaks, in small letters, with straight apostrophes and dashes."""
    text = re.sub(r"[\u2018\u2019\u00b4`]", "'", re.sub(r"[\u2010-\u2015]", "-", text))
    return " ".join(re.sub(r"[*#|>\"\u201c\u201d]", " ", text).lower().split())


def _parts_of(text):
    """The four parts of a report as {name: text}. A heading is a line with #, in bold, underlined, or a name with a colon behind it. When several
    fit, the one that says it best wins; more of that kind (Cause 1, Cause 2) belong together, and a sub-heading belongs to the part it stands in."""
    lines, heads, code = text.splitlines(), [], False
    for i, line in enumerate(lines):
        point = r"\s*(?:[-*+]\s+|\d+[.)]\s*)?"
        if re.match(r"\s*(```|~~~)", line):
            code = not code
        if code:  # a # in a block of code is a comment
            continue
        if m := re.match(r"\s{0,3}(#{1,6})\s*(.+?)[\s#]*$", line):
            heads.append((i, len(m[1]), m[2], "", 2))
        elif i + 1 < len(lines) and line.strip() and re.fullmatch(r"\s*(={3,}|-{3,})\s*", lines[i + 1]):
            heads.append((i, 7, line, "", 1))
        elif m := re.match(point + r"(?:\*\*|__)(.+?)(?:\*\*|__)\s*[:.]?\s*(.*)$", line):
            heads.append((i, 7, m[1], m[2], 1))
        elif m := re.match(point + r"([A-Za-z][A-Za-z ]{2,30}?)\s*:\s*(.*)$", line):
            heads.append((i, 8, m[1], m[2], 0))
    fits = []
    for i, level, title, rest, least in heads:
        title = re.sub(r"^[\W\d_]*(the )?|[\W_]+$", "", re.sub(r"\(.*?\)", " ", _plain(title)))
        for name, (_, _, called) in PARTS.items():
            how = 0 if re.fullmatch(called, title) else 1 if re.match(rf"({called})\b", title) else 2 if re.search(rf"\b({called})\b", title) else 9
            if how <= least:
                fits.append((how, level, i, name, rest))
    mine, best = {}, {}
    for how, level, i, name, rest in sorted(fits):
        if i not in mine and (name not in best or (how <= 1 and best[name][0] <= 1 and level == best[name][1] and level <= 6)):
            mine[i] = (name, level, rest)
            best.setdefault(name, (how, level))
    found = {}
    for i, (name, level, rest) in sorted(mine.items()):
        body = [rest]
        for j in range(i + 1, len(lines)):
            if j in mine or any(k == j and other <= min(level, 6) for k, other, *_ in heads):
                break
            body.append("" if re.fullmatch(r"\s*[=-]{3,}\s*", lines[j]) else lines[j])
        found[name] = (found.get(name, "") + "\n" + "\n".join(body)).strip()
    return found


def _good_report(text):
    """The report of chapter 20. Fails when a part is missing or empty, when the timeline has no clock time, or when one of the two causes is not told.
    Returns notes for tidy()."""
    found, said, notes = _parts_of(text), {}, []
    for name, (about, todo, _) in PARTS.items():
        title = name.capitalize()
        if name not in found:
            fail(f"report.md has four parts, each under its own heading, and there is none about {about} ({title}).", "Timeline, Cause, Fix, Prevention",
                 ", ".join(n.capitalize() for n in PARTS if n in found) or "no heading")
        body = _plain(found[name])
        left = re.compile(r"(todo\W*)?" + r"\s+".join(map(re.escape, todo.lower().split())) + r"\W*")
        own = left.sub(" ", body)
        words = [w for w in own.split() if re.search(r"\w", w)]
        fresh = [w for w in words if w.strip(".,:;()!?-") not in re.findall(r"[\w-]+", todo.lower() + " todo")]
        if len(words) < 8 or len(fresh) < 4:
            if "todo" in body or left.search(body) or len(fresh) * 3 < len(words):
                fail(f"The {title} section of report.md still has its TODO: replace it with what happened.", "your own sentences", "TODO")
            fail(f"The {title} section is there. Two or three sentences would help the team; it has {len(words)} words.", "a few sentences",
                 f"{len(words)} words")
        if left.search(body) or (name != "prevention" and re.match(r"\W*todo\b", own)):
            notes.append(f"the TODO still stands under {title}")
        said[name] = own
    if not CLOCK.search(said["timeline"]):
        fail("The Timeline tells what happened, and not when. Give the moments their clock times: 02:04 the alerts, and so on.", "times such as 02:06", "none")
    # Written in another script (Devanagari, Tamil): nothing here can judge the words.
    unread = [name for name, own in said.items() if 2 * sum(ch.isascii() for ch in own if ch.isalpha()) < sum(ch.isalpha() for ch in own)]
    foreign = "cause" in unread
    held = foreign or _told(said["cause"], HELD, NOT_HELD, WALLET_SIDE)
    slow = foreign or _told(said["cause"], NO_INDEX, INDEX_FINE, HISTORY_SIDE)
    both = "One or two sentences in your own words are enough, with what showed it to you."
    if not held and not slow:
        fail("The Cause section does not explain the two alerts yet. Each had a cause of its own: something held the wallet of meter 4242, and something was "
             "missing for the History tab. " + both, "both causes", "neither of them")
    if not slow:
        fail("The Cause section tells why the recharges had to wait. The other alert had a cause of its own, and it is not there yet: the missing index, "
             "which made the History tab slow. " + both, "both causes", "one of them")
    if not held:
        fail("The Cause section tells why the History tab was slow. The other alert had a cause of its own, and it is not there yet: the transaction that "
             "was left open, and held the wallet of meter 4242. " + both, "both causes", "one of them")
    if len(set(said.values())) < 4:
        fail("Two sections of report.md say the same. Each one answers its own question: when, why, what you changed, and "
             "what stops it next time.", "four different sections", "the same text twice")
    if foreign:
        notes.append("Check cannot read this script, so look yourself: does Cause tell both, the open transaction and the missing index, with what "
                     "showed them to you")
    if held == "perhaps":
        notes.append("under Cause, a reader should find at once what held the wallet of meter 4242: the support engineer's transaction, which was still open")
    if slow == "perhaps":
        notes.append("under Cause, a reader should find at once what had happened to the index, and what Postgres had to do without it")
    proof = r"check|verif|test|confirm|tried|trial|look|saw|see|proof|prove|compar|measur|explain|plan\b|again|dekha|\d\s?ms\b|works?\b|fine|fast"
    if not re.search(proof, said["fix"]) and "fix" not in unread:
        notes.append("under Fix, say also how you know that it worked: the test recharge, the new plan")
    if not re.search(r"time-?\s?out|limit|second|minute|\d\s?s\b|setting", said["prevention"]) and "prevention" not in unread:
        notes.append("under Prevention, name the two settings as well, they are what guards the next night")
    return notes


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
                remark = fn()  # a right answer that could be a little better says so in its remark
                report(task, True, PASS.get(task, "ok") + (f" {remark}" if remark else ""))
            except Fail as e:
                report(task, False, "Not yet: " + str(e), e.expected, e.actual)
            except errors.LockNotAvailable:
                report(task, False, "Not yet: Check had to wait for a lock on one of Gridpay's tables, and gave up. Is a transaction of your own still "
                       "open in another terminal (a BEGIN without COMMIT or ROLLBACK), or does a statement still run there? End it, and press Check "
                       "again.")
            except Exception as e:  # a bug in the check itself, or something the learner broke badly
                report(task, False, f"The check could not finish: {type(e).__name__}: {str(e).splitlines()[0] if str(e) else ''}")


main()
