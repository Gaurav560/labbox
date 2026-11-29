"""The circle office's low-balance page for Satara (circle 3): every meter whose balance is under ₹50 (5,000 paise),
with the consumer's name and phone, so the office can call them before the power goes off.
Run it from this folder with:  python3 page.py

If low_balance.sql holds a query, the page runs that one query. Otherwise it does what the office app does today."""
import time
from pathlib import Path

import psycopg

sql = "\n".join(l for l in Path(__file__).with_name("low_balance.sql").read_text().splitlines()
                if not l.strip().startswith("--")).strip()
conn = psycopg.connect(application_name="office-app")  # host, user, password, database: from the lab's PG* settings
start = time.perf_counter()
if sql:
    rows = conn.execute(sql).fetchall()
    queries = 1
else:
    meters = conn.execute("""SELECT m.id, m.serial, c.name, c.phone FROM meters m JOIN consumers c ON c.id = m.consumer_id
                             WHERE c.circle_id = %s ORDER BY m.serial""", (3,)).fetchall()
    rows = []
    for meter_id, serial, name, phone in meters:  # one more query for every meter: the N+1 pattern
        balance = conn.execute("SELECT balance_paise FROM wallets WHERE meter_id = %s", (meter_id,)).fetchone()[0]
        if balance < 5000:
            rows.append((serial, name, phone, balance))
    queries = 1 + len(meters)
ms = (time.perf_counter() - start) * 1000
print(f"{len(rows)} meters under ₹50 in Satara: {queries} queries, {ms:.0f} ms")
for r in rows[:3]:
    print("  ", *r)
