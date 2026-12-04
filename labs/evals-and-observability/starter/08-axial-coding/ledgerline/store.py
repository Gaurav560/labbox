"""Ledgerline's books: traders, invoices, e-way bill drafts and reminders, in SQLite."""
import json
import os
import sqlite3
from pathlib import Path

DATA = Path(__file__).parent / "data"
TRADERS = {t["id"]: t for t in json.loads((DATA / "traders.json").read_text())}

SCHEMA = """
CREATE TABLE IF NOT EXISTS invoices (
  id TEXT PRIMARY KEY, seller_id TEXT, buyer_gstin TEXT, buyer_name TEXT, date TEXT, items TEXT,
  taxable REAL, cgst REAL, sgst REAL, igst REAL, total REAL, due_date TEXT, note TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS eway_bills (
  id TEXT PRIMARY KEY, invoice_id TEXT, vehicle TEXT, distance_km INTEGER, valid_days INTEGER, status TEXT);
CREATE TABLE IF NOT EXISTS reminders (id INTEGER PRIMARY KEY AUTOINCREMENT, invoice_id TEXT, language TEXT, text TEXT);
"""

SEED = [  # invoices already in the books, so reminders and e-way bills have something to refer to
    ("INV-2026-0412", "T101", "27AJCPK9051T1ZG", "Gulmohar Fashions", "2026-11-02",
     [{"item": "silk fabric", "qty": 120, "unit_price": 640}], 76800.0, 0.0, 0.0, 3840.0, 80640.0, "2026-12-02",
     "Deliver to Bhiwandi godown.", "unpaid"),
    ("INV-2026-0419", "T103", "24BGHPM1063R1Z1", "Rangoli Textiles", "2026-11-09",
     [{"item": "saree", "qty": 40, "unit_price": 1450}], 58000.0, 3480.0, 3480.0, 0.0, 64960.0, "2026-12-09",
     "", "unpaid"),
    ("INV-2026-0423", "T105", "24AHPPD4821K1ZB", "Meghdoot Silks", "2026-11-15",
     [{"item": "kurti set", "qty": 30, "unit_price": 850}], 25500.0, 637.5, 637.5, 0.0, 26775.0, "2026-12-15",
     "", "paid"),
]


def db_path() -> str:
    return os.environ.get("LEDGERLINE_DB", "ledgerline.db")


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(db_path())
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    if not con.execute("SELECT 1 FROM invoices LIMIT 1").fetchone():
        for row in SEED:
            con.execute("INSERT INTO invoices VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (*row[:5], json.dumps(row[5]), *row[6:]))
        con.commit()
    return con


def invoice(con: sqlite3.Connection, invoice_id: str) -> dict | None:
    row = con.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    return None if row is None else {**dict(row), "items": json.loads(row["items"])}


def next_invoice_id(con: sqlite3.Connection) -> str:
    n = con.execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
    return f"INV-2026-{430 + n:04d}"
