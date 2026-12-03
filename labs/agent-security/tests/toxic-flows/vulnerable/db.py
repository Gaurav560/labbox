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


def support_connection():
    """The support desk's connection. It uses the database's master key: every table, read and write."""
    # TODO (task scoped_policy): open the database read-only, and let the support desk read only the berths table
    return connect()
