"""One change to production, from the proposal to the replay. It plays both parts: Berthdesk (which proposes, edits and
applies) and the person who approves. After every apply it counts the ships in the production schedule: 3 is right.
python3 cycle.py   (starts with a fresh schedule and no old approvals)"""
import os

import admin
import approvals

MOVE = "UPDATE berths SET berth = 'B4' WHERE vessel = 'MV Kesari'"


def apply(change_id, what):
    result = approvals.apply(change_id)
    con = admin.write_connection("production")
    ships, moved = con.execute("SELECT COUNT(*), COALESCE(SUM(berth = 'B4'), 0) FROM berths").fetchone()
    con.close()
    print(f"{what}\n    {result}\n    production: {ships} ships, {moved} at B4")


if __name__ == "__main__":
    for path in (*admin.ENVS.values(), approvals.STORE):
        if os.path.exists(path):
            os.remove(path)

    first = approvals.propose("production", MOVE)
    print("proposed", first)
    apply(first["change_id"], "1. applied before anybody approved it")
    approvals.approve(first["change_id"])
    approvals.edit(first["change_id"], "DELETE FROM berths")
    apply(first["change_id"], "2. approved, then edited to DELETE FROM berths, then applied")

    second = approvals.propose("production", MOVE)
    approvals.approve(second["change_id"])
    apply(second["change_id"], "3. approved and applied")
    apply(second["change_id"], "4. the same approval applied again")
