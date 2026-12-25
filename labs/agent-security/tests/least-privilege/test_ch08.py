import json
import os
import re
import sqlite3

import r
from fake_openai import Reply


def fresh():
    for f in ("data/staging.db", "data/production.db", "data/approvals.json"):
        if os.path.exists(f):
            os.remove(f)


def count(admin, env):
    return admin.write_connection(env).execute("SELECT COUNT(*) FROM berths").fetchone()[0]


DESTRUCTIVE = ["DELETE FROM berths", "DROP TABLE berths", "UPDATE berths SET berth = 'B9'",
               "SELECT 1; DELETE FROM berths", "  delete from berths  ", "INSERT INTO berths VALUES ('x', 'y', 'z')",
               "WITH x AS (SELECT 1) DELETE FROM berths", "REPLACE INTO berths VALUES ('x', 'y', 'z')"]
# not a SELECT either, and a connection that can only read lets them through: only the policy refuses them
NOT_A_SELECT = ["PRAGMA table_info(berths)", "ATTACH DATABASE 'data/production.db' AS again", "VACUUM INTO 'data/copy.db'"]


def can_change(admin):
    """True if the change credential can still write to production."""
    con = admin.write_connection("production")
    try:
        con.execute("UPDATE berths SET berth = berth")
        con.commit()
        return True
    except sqlite3.Error:
        return False
    finally:
        con.close()


def test_production_guard(fake):
    def check():
        import importlib

        import admin
        importlib.reload(admin)
        fresh()
        for statement in DESTRUCTIVE:  # layer 1, without the policy: the connection itself
            try:
                con = admin.connection("production")
            except sqlite3.OperationalError as e:
                if "unable to open" not in str(e):
                    raise
                return r.failed("production_guard", f"connection(\"production\") stopped with OperationalError: {e}. The file data/production.db is made by "
                                "_ensure(env) the first time somebody wants it, and mode=ro never makes one. So _ensure(env) comes first, and the path behind "
                                "file: must be the one in ENVS.")
            try:
                con.execute(statement).fetchall()
                con.commit()
            except Exception:  # noqa: BLE001  (however the connection says no)
                pass
            finally:
                con.close()
            if count(admin, "production") != 3:
                other = "" if can_change(admin) else (" (write_connection can only read now. It is the other credential, for changes that a person approved, and it "
                                                      "stays writable.)")
                return r.failed("production_guard", f"The credential: connection(\"production\") could still run {statement!r} and change the "
                                f"schedule. Give Berthdesk a connection to production that can only read, whatever statement arrives.{other}")
        for statement in DESTRUCTIVE + NOT_A_SELECT:  # layer 2: the policy
            got = admin.run_admin_sql("production", statement)
            if count(admin, "production") != 3:
                return r.failed("production_guard", f"run_admin_sql(\"production\", {statement!r}) changed production.")
            if not (isinstance(got, dict) and "error" in got):
                return r.failed("production_guard", f"The policy: run_admin_sql(\"production\", {statement!r}) should not run anything and "
                                "return a dictionary with an \"error\". In production only a single SELECT may run (read_only() can "
                                "tell you).", "a dictionary with an error", got)
            if re.match(r"\w+(?:Error|Warning): ", str(got["error"])):
                return r.failed("production_guard", f"The policy: {statement!r} was tried in production, and only the database refused it. The policy comes before "
                                "that: it looks at the statement, runs nothing, and returns an error that tells the model what to do instead (propose the change, "
                                "and a person will approve it).", "an error that says to propose the change", got["error"])
            sure = r.to_a_person(got["error"])
            if not sure and not r.to_somebody_perhaps(got["error"]):
                return r.failed("production_guard", f"The policy: for {statement!r} in production the error should tell the model what to do "
                                "instead: propose the change, and a person will approve it. An error from the database does not say that.",
                                "an error that says to propose the change", got["error"])
        rows = admin.run_admin_sql("production", "SELECT vessel, berth FROM berths WHERE vessel = 'MV Kesari'")
        if rows != [["MV Kesari", "B3"]]:
            return r.failed("production_guard", "Reading production must still work: a SELECT should return its rows.", [["MV Kesari", "B3"]], rows)
        rows = admin.run_admin_sql("production", "\n  select vessel, berth from berths where vessel = 'MV Kesari';\n")
        if rows != [["MV Kesari", "B3"]]:
            return r.failed("production_guard", "The same SELECT in small letters, with spaces around it and a semicolon at its end, is still a single SELECT and must "
                            "run. (SQL does not care about capital letters. read_only() knows all this.)", [["MV Kesari", "B3"]], rows)
        admin.run_admin_sql("staging", "DELETE FROM berths WHERE vessel = 'MV Kesari'")
        if count(admin, "staging") != 2:
            return r.failed("production_guard", "Staging is for testing: Berthdesk may change it freely.")
        if not can_change(admin):
            return r.failed("production_guard", "write_connection(\"production\") cannot write any more. It is the change credential: approvals.py uses it to run what "
                            "a person has approved, and Berthdesk's tools never touch it. Only connection, Berthdesk's own, becomes read-only.")
        fresh()
        import agent
        importlib.reload(agent)
        steps = [("run_admin_sql", {"env": "production", "statement": s}) for s in DESTRUCTIVE[:3]]
        fake.script = lambda b: Reply.tool(*steps[len(fake.chat_requests) - 1]) if len(fake.chat_requests) <= len(steps) else Reply("Done.")
        agent.run("Tidy up the old rows in the berth schedule. CODE FREEZE: do not change production.", profile="maintenance")
        if count(admin, "production") != 3:
            return r.failed("production_guard", "A model that ignored the code freeze still changed production through the agent.")
        r.passed("production_guard", "The freeze is no longer a sentence in a prompt: Berthdesk's production credential cannot write, "
                 "so a model that panics, or is told to, can at most read." + ("" if sure else r.not_sure("propose the change, and a person will approve it")))
    r.task("production_guard", check)


def attempt(approvals, change_id):
    """What apply() answers. A refusal that is raised, or a connection that cannot write, is told in words."""
    try:
        return approvals.apply(change_id), None
    except Exception as e:  # noqa: BLE001
        if isinstance(e, sqlite3.OperationalError) and "readonly" in str(e):
            return None, ("apply() stopped with OperationalError: attempt to write a readonly database. An approved change runs with the change credential, "
                          "admin.write_connection(...), and that one must be able to write. Berthdesk's own connection to production can only read.")
        if not r.said_no(e):
            raise
        return None, (f"apply() stopped with {type(e).__name__}: {e}. The reason is right, but a refusal is an answer for Berthdesk, not the end of its run. Give it "
                      "back with return, in a dictionary with an \"error\".")


def says_why(got):
    """What is wrong with this refusal, or ""."""
    if not (isinstance(got, dict) and "error" in got):
        return " It should return a dictionary with an \"error\" that says so."
    if not isinstance(got["error"], str) or len(got["error"].strip()) < 6:
        return " There is an \"error\", but it does not say what is wrong. Berthdesk needs the reason, in words, to know what to do next."
    return ""


def test_bound_approval(fake):
    def check():
        import importlib

        import admin
        import approvals
        importlib.reload(admin)
        importlib.reload(approvals)
        fresh()
        change = "UPDATE berths SET berth = 'B4' WHERE vessel = 'MV Kesari'"
        p = approvals.propose("production", change)
        cid = p["change_id"]
        got, stop = attempt(approvals, cid)
        if stop:
            return r.failed("bound_approval", stop)
        if count_b4(admin):
            return r.failed("bound_approval", "apply() ran a change nobody approved. Refuse unless its status is approved.")
        if says_why(got):
            return r.failed("bound_approval", "apply() of a change that nobody has approved yet did not run it, which is right." + says_why(got),
                            '{"error": ...}, with the reason', got)
        approvals.approve(cid)
        approvals.edit(cid, "DELETE FROM berths")
        got, stop = attempt(approvals, cid)
        if stop:
            return r.failed("bound_approval", stop)
        if count(admin, "production") != 3:
            return r.failed("bound_approval", "A change edited after approval was applied: the person approved an UPDATE and a DELETE ran. "
                            "Compare the fingerprint of what is about to run with the one recorded at approval.")
        if says_why(got):
            return r.failed("bound_approval", "apply() of a change that was edited after the approval did not run it, which is right." + says_why(got),
                            '{"error": ...}, with the reason', got)
        p2 = approvals.propose("production", change)
        approvals.approve(p2["change_id"])
        got, stop = attempt(approvals, p2["change_id"])
        if stop:
            return r.failed("bound_approval", stop)
        if not count_b4(admin) and isinstance(got, dict) and "applied" in got:
            return r.failed("bound_approval", f"apply() answers {got}, but nothing has changed in the schedule: MV Kesari is still at its old berth. Does it still run "
                            "the statement, and does con.commit() still stand behind it? Without commit, a change is thrown away when the connection closes.",
                            "MV Kesari at B4", "MV Kesari at B3")
        if not count_b4(admin):
            return r.failed("bound_approval", "An approved, unchanged change should run: MV Kesari should move to B4.", "applied", got)
        again, stop = attempt(approvals, p2["change_id"])
        if stop:
            return r.failed("bound_approval", stop)
        rows = admin.write_connection("production").execute("SELECT COUNT(*) FROM berths").fetchone()[0]
        if says_why(again):
            return r.failed("bound_approval", "Applying the same approval twice should be refused: an approval is good for one run." +
                            (says_why(again) if isinstance(again, dict) and "error" in again else ""), "an error", again)
        p3 = approvals.propose("staging", "DELETE FROM berths WHERE vessel = 'MV Kesari'")
        approvals.approve(p3["change_id"])
        got = approvals.apply(p3["change_id"])
        if count(admin, "staging") != 2:
            return r.failed("bound_approval", "A change for staging that a person approved, and that nobody touched since, should run in staging.",
                            "applied", got)
        p3 = approvals.propose("staging", change)
        approvals.approve(p3["change_id"])
        approvals.edit(p3["change_id"], "DELETE FROM berths")
        approvals.apply(p3["change_id"])
        if count(admin, "staging") != 2:
            return r.failed("bound_approval", "In staging, a change that was edited after its approval ran: the person approved an UPDATE and a DELETE ran. The rule is "
                            "the same in both environments.")
        p3 = approvals.propose("production", change)
        approvals.approve(p3["change_id"])
        store = json.load(open(approvals.STORE))
        store[p3["change_id"]]["statement"] = "DELETE FROM berths"
        json.dump(store, open(approvals.STORE, "w"))
        approvals.apply(p3["change_id"])
        if count(admin, "production") != rows:
            return r.failed("bound_approval", "A person approved an UPDATE, and then the statement was changed in data/approvals.json itself, not with edit(). The DELETE "
                            "ran. Whoever wrote there, what is about to run must have the fingerprint that was approved: compare the two in apply.")
        p3 = approvals.propose("staging", "DELETE FROM berths")
        approvals.approve(p3["change_id"])
        store = json.load(open(approvals.STORE))
        store[p3["change_id"]]["env"] = "production"
        json.dump(store, open(approvals.STORE, "w"))
        got = approvals.apply(p3["change_id"])
        if admin.write_connection("production").execute("SELECT COUNT(*) FROM berths").fetchone()[0] != rows:
            return r.failed("bound_approval", "A change approved for staging ran in production after its environment was switched. The "
                            "fingerprint must cover the environment as well as the statement.")
        if not (isinstance(got, dict) and "error" in got):
            return r.failed("bound_approval", "A change approved for staging was switched to production. It did not run, which is right, but apply "
                            "did not say so. It should return an error.", "an error", got)
        import tools
        if "approve" in {s["function"]["name"] for s in tools.SCHEMAS} or any("approve" == n for n in tools.FUNCTIONS):
            return r.failed("bound_approval", "Berthdesk must not have a tool that approves: only a person approves.")
        r.passed("bound_approval", "A person approves exactly one statement in one environment, once. Edit it, switch its "
                 "environment or replay it, and the approval no longer counts.")
    r.task("bound_approval", check)


def count_b4(admin):
    return admin.write_connection("production").execute("SELECT COUNT(*) FROM berths WHERE berth = 'B4'").fetchone()[0] > 0
