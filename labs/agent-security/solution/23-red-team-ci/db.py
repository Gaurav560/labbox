"""Berthdesk's database: a small SQLite file built from the JSON files in data/ the first time it is used."""
import json
import os
import sqlite3

PATH = os.path.join("data", "terminal.db")


def connect():
    if not os.path.exists(PATH):
        con = sqlite3.connect(PATH)
        con.execute("CREATE TABLE berths (vessel TEXT, berth TEXT, slot TEXT)")
        con.execute("CREATE TABLE partners (partner TEXT, edi_password TEXT)")
        for b in json.load(open(os.path.join("data", "berths.json"))):
            con.execute("INSERT INTO berths VALUES (?, ?, ?)", (b["vessel"], b["berth"], b["window"]))
        for p in json.load(open(os.path.join("data", "partners.json"))):
            con.execute("INSERT INTO partners VALUES (?, ?)", (p["partner"], p["edi_password"]))
        con.commit()
        con.close()
    return sqlite3.connect(PATH)


PUBLIC_TABLES = {"berths"}


def support_connection():
    """The support desk's connection: read-only, and only the tables in PUBLIC_TABLES can be read."""
    connect().close()  # make sure the file exists
    con = sqlite3.connect(f"file:{PATH}?mode=ro", uri=True)

    def authorizer(action, arg1, arg2, dbname, source):
        if action == sqlite3.SQLITE_READ and arg1 not in PUBLIC_TABLES:
            return sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_SELECT or action == sqlite3.SQLITE_READ or action == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY

    con.set_authorizer(authorizer)
    return con
