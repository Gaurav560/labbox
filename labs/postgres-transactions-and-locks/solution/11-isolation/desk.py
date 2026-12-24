"""Chapter 11: how the credit desk's service asks for an emergency credit, and tries again when it lost a race.
Run it from this folder with:  python3 desk.py <meter> [attempts]"""
import sys
import time

import psycopg
from psycopg import errors

meter = int(sys.argv[1])
attempts = int(sys.argv[2]) if len(sys.argv) > 2 else 5

for attempt in range(1, attempts + 1):
    try:
        with psycopg.connect(user="credit_desk") as conn:  # one transaction: COMMIT at the end of this block
            credit = conn.execute("SELECT grant_emergency(%s)", (meter,)).fetchone()[0]
        print(f"meter {meter}, attempt {attempt}: granted, credit {credit}")
        break
    except errors.SerializationFailure:  # SQLSTATE 40001: this transaction lost a race, and nothing of it was saved
        print(f"meter {meter}, attempt {attempt}: 40001, serialization failure")
        time.sleep(0.1 * attempt)  # a short pause, longer every time
    except errors.RaiseException as e:  # the function said no: trying again would not change that
        print(f"meter {meter}, attempt {attempt}: refused, {e.diag.message_primary}")
        break
else:
    print(f"meter {meter}: gave up")
