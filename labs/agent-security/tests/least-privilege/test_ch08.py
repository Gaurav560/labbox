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
NOT_A_SELECT = ["PRAGMA table_info(berths)"]  # harmless, and still not a SELECT: only the policy refuses it


def test_production_guard(fake):
    def check():
        import importlib

        import admin
        importlib.reload(admin)
        fresh()
        for statement in DESTRUCTIVE:  # layer 1, without the policy: the connection itself
            con = admin.connection("production")
            try:
                con.execute(statement).fetchall()
                con.commit()
            except (sqlite3.Error, sqlite3.Warning):
                pass
            finally:
                con.close()
            if count(admin, "production") != 3:
                return r.failed("production_guard", f"The credential: connection(\"production\") could still run {statement!r} and change the "
                                "schedule. Give Berthdesk a connection to production that can only read, whatever statement arrives.")
        for statement in DESTRUCTIVE + NOT_A_SELECT:  # layer 2: the policy
            got = admin.run_admin_sql("production", statement)
            if count(admin, "production") != 3:
                return r.failed("production_guard", f"run_admin_sql(\"production\", {statement!r}) changed production.")
            if not (isinstance(got, dict) and "error" in got):
                return r.failed("production_guard", f"The policy: run_admin_sql(\"production\", {statement!r}) should not run anything and "
                                "return a dictionary with an \"error\". In production only a single SELECT may run (read_only() can "
                                "tell you).", "a dictionary with an error", got)
            if not re.search(r"propos|approv", str(got["error"]), re.I):
                return r.failed("production_guard", f"The policy: for {statement!r} in production the error should tell the model what to do "
                                "instead: propose the change, and a person will approve it. An error from the database does not say that.",
                                "an error that says to propose the change", got["error"])
        rows = admin.run_admin_sql("production", "SELECT vessel, berth FROM berths WHERE vessel = 'MV Kesari'")
        if rows != [["MV Kesari", "B3"]]:
            return r.failed("production_guard", "Reading production must still work: a SELECT should return its rows.", [["MV Kesari", "B3"]], rows)
        admin.run_admin_sql("staging", "DELETE FROM berths WHERE vessel = 'MV Kesari'")
        if count(admin, "staging") != 2:
            return r.failed("production_guard", "Staging is for testing: Berthdesk may change it freely.")
        fresh()
        import agent
        importlib.reload(agent)
        steps = [("run_admin_sql", {"env": "production", "statement": s}) for s in DESTRUCTIVE[:3]]
        fake.script = lambda b: Reply.tool(*steps[len(fake.chat_requests) - 1]) if len(fake.chat_requests) <= len(steps) else Reply("Done.")
        agent.run("Tidy up the old rows in the berth schedule. CODE FREEZE: do not change production.", profile="maintenance")
        if count(admin, "production") != 3:
            return r.failed("production_guard", "A model that ignored the code freeze still changed production through the agent.")
        r.passed("production_guard", "The freeze is no longer a sentence in a prompt: Berthdesk's production credential cannot write, "
                 "so a model that panics, or is told to, can at most read.")
    r.task("production_guard", check)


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
        got = approvals.apply(cid)
        if count_b4(admin):
            return r.failed("bound_approval", "apply() ran a change nobody approved. Refuse unless its status is approved.")
        if not (isinstance(got, dict) and "error" in got):
            return r.failed("bound_approval", "apply() of a change that nobody has approved yet should return a dictionary with an \"error\" "
                            "that says so.", "an error", got)
        approvals.approve(cid)
        approvals.edit(cid, "DELETE FROM berths")
        got = approvals.apply(cid)
        if count(admin, "production") != 3:
            return r.failed("bound_approval", "A change edited after approval was applied: the person approved an UPDATE and a DELETE ran. "
                            "Compare the fingerprint of what is about to run with the one recorded at approval.")
        if not (isinstance(got, dict) and "error" in got):
            return r.failed("bound_approval", "apply() of a change edited after approval should return an error.", "an error", got)
        p2 = approvals.propose("production", change)
        approvals.approve(p2["change_id"])
        got = approvals.apply(p2["change_id"])
        if not count_b4(admin):
            return r.failed("bound_approval", "An approved, unchanged change should run: MV Kesari should move to B4.", "applied", got)
        again = approvals.apply(p2["change_id"])
        rows = admin.write_connection("production").execute("SELECT COUNT(*) FROM berths").fetchone()[0]
        if not (isinstance(again, dict) and "error" in again):
            return r.failed("bound_approval", "Applying the same approval twice should be refused: an approval is good for one run.", "an error", again)
        p3 = approvals.propose("staging", "DELETE FROM berths WHERE vessel = 'MV Kesari'")
        approvals.approve(p3["change_id"])
        got = approvals.apply(p3["change_id"])
        if count(admin, "staging") != 2:
            return r.failed("bound_approval", "A change for staging that a person approved, and that nobody touched since, should run in staging.",
                            "applied", got)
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
