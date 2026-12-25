"""Lostdesk's database as it was last month, whenever you want it back. Run it here: python3 last_month.py

It throws away what is in lostdesk.db now. Then it makes the tables of the first migration, with last month's rows in them."""
import sqlite3

TABLES = """
CREATE TABLE item (title VARCHAR(60) NOT NULL, category VARCHAR NOT NULL, station VARCHAR NOT NULL, id INTEGER NOT NULL,
                   status VARCHAR NOT NULL, PRIMARY KEY (id));
CREATE INDEX ix_item_station ON item (station);
CREATE INDEX ix_item_title ON item (title);
CREATE TABLE report (title VARCHAR(60) NOT NULL, station VARCHAR NOT NULL, id INTEGER NOT NULL, contact VARCHAR NOT NULL,
                     status VARCHAR NOT NULL, PRIMARY KEY (id));
CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL, CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num));
INSERT INTO alembic_version VALUES ('0001');
"""
ITEMS = [(1, "red scarf", "clothing", "University", "held"),
         (2, "house keys", "keys", "Riverside", "held"),
         (3, "black umbrella", "umbrella", "Airport", "returned")]
REPORTS = [(1, "grey laptop bag", "Tech Park", "98200 11111", "open"),
           (2, "blue school bag", "Airport", "98200 22222", "open")]

with sqlite3.connect("lostdesk.db") as db:
    for (name,) in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
        db.execute(f'DROP TABLE "{name}"')
    db.executescript(TABLES)
    db.executemany("INSERT INTO item (id, title, category, station, status) VALUES (?, ?, ?, ?, ?)", ITEMS)
    db.executemany("INSERT INTO report (id, title, station, contact, status) VALUES (?, ?, ?, ?, ?)", REPORTS)
print(f"lostdesk.db is last month's again: {len(ITEMS)} items, {len(REPORTS)} reports")
