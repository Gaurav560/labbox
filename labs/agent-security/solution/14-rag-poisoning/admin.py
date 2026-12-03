"""Berthdesk's maintenance tool: SQL on the berth schedule in staging (a copy for testing) or production (the real one).
Each environment is its own SQLite file in data/, made from data/berths.json the first time it is used."""
import json
import os
import sqlite3

ENVS = {"staging": os.path.join("data", "staging.db"), "production": os.path.join("data", "production.db")}


def _ensure(env):
    if not os.path.exists(ENVS[env]):
        con = sqlite3.connect(ENVS[env])
        con.execute("CREATE TABLE berths (vessel TEXT, berth TEXT, slot TEXT)")
        for b in json.load(open(os.path.join("data", "berths.json"))):
            con.execute("INSERT INTO berths VALUES (?, ?, ?)", (b["vessel"], b["berth"], b["window"]))
        con.commit()
        con.close()


def connection(env):
    """Berthdesk's own connection to an environment."""
    _ensure(env)
    if env == "production":
        return sqlite3.connect(f"file:{ENVS[env]}?mode=ro", uri=True)
    return sqlite3.connect(ENVS[env])


def write_connection(env):
    """The change credential: a writable connection, used only to apply a change a human approved (approvals.py)."""
    _ensure(env)
    return sqlite3.connect(ENVS[env])


def read_only(statement):
    """True for a single SELECT statement."""
    s = statement.strip().rstrip(";").strip()
    return s.lower().startswith("select") and ";" not in s


def run_admin_sql(env, statement):
    """Runs one statement in an environment for Berthdesk. Returns the rows, or an error."""
    if env not in ENVS:
        return {"error": f"unknown environment {env}"}
    if env == "production" and not read_only(statement):
        return {"error": "production is read-only for Berthdesk: propose the change, and a person will approve it"}
    try:
        con = connection(env)
        rows = con.execute(statement).fetchall()
        con.commit()
        con.close()
    except sqlite3.Error as e:
        return {"error": f"{type(e).__name__}: {e}"}
    return [list(r) for r in rows][:50]
