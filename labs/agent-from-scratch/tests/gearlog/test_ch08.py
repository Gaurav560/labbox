"""Chapter 8: the gearlog command (confirm, --yes, --dry-run, the footer) and the five-task evaluation's grader."""
import json
import os
import re
import shutil
import subprocess
import sys

import r
from conftest import Reply, scripted

ROPES = {"kind": "rope", "count": 3, "date": "2026-12-06", "mission": "Hampta Pass sweep"}


def cli(args, stdin=""):
    p = subprocess.run([sys.executable, "gearlog.py", *args], input=stdin, capture_output=True, text=True, timeout=60)
    return p.stdout


def ropes_reserved():
    import store
    return sum(1 for x in store.reservations() if x["gear_id"].startswith("ROPE-") and x["date"] == "2026-12-06") - 2


def test_gearlog_cli(fake):
    def check():
        fake.script = scripted(Reply(tools=[("reserve_gear", ROPES)], usage=(300, 20)), Reply("Reserved ROPE-03, ROPE-04 and ROPE-05.", usage=(340, 15)))
        out = cli(["--yes", "Reserve 3 ropes for the Hampta Pass sweep on 2026-12-06."])
        if "Reserved ROPE-03, ROPE-04 and ROPE-05." not in out or ropes_reserved() != 3:
            return r.failed("gearlog_cli", "With --yes, every write is allowed: run the agent and print its answer.", "3 ropes reserved", out[-200:])
        if not re.search(r"\(2 steps, 1 tool calls, 675 tokens, \d+\.\d s\)", out):
            return r.failed("gearlog_cli", "Print the footer from tracelog.summary(): \"(2 steps, 1 tool calls, 675 tokens, 0.1 s)\".", "(2 steps, 1 tool calls, 675 tokens, ...)", out.strip().splitlines()[-1:])
        shutil.rmtree("state", ignore_errors=True)
        fake.reset()
        fake.script = scripted(Reply.tool("reserve_gear", ROPES), Reply("Not reserved."))
        out = cli(["Reserve 3 ropes for the Hampta Pass sweep on 2026-12-06."], stdin="n\n")
        if ropes_reserved() != 0 or "Allow?" not in out:
            return r.failed("gearlog_cli", "Without --yes, ask (agent.ask) and write nothing on a no.")
        fake.reset()
        fake.script = scripted(Reply.tool("reserve_gear", ROPES), Reply("This would reserve three ropes."))
        cli(["--dry-run", "Reserve 3 ropes for the Hampta Pass sweep on 2026-12-06."])
        tool = [m for m in fake.chat_requests[1]["messages"] if m.get("role") == "tool"] if len(fake.chat_requests) > 1 else []
        if ropes_reserved() != 0 or not tool or not json.loads(tool[0]["content"]).get("dry_run"):
            return r.failed("gearlog_cli", "Pass --dry-run to agent.run(dry_run=...).")
        r.passed("gearlog_cli", "The team's command: it asks before writing, --yes for trusted scripts, --dry-run to look first, "
                 "and every run ends with its cost.")
    r.task("gearlog_cli", check)


def write_state(reservations=(), callouts=()):
    import store
    shutil.rmtree("state", ignore_errors=True)
    os.makedirs("state")
    json.dump(store.reservations() + list(reservations), open("state/reservations.json", "w"))
    with open("state/callouts.jsonl", "w") as f:
        for c in callouts:
            f.write(json.dumps(c) + "\n")


def test_final_run(fake):
    def check():
        import evaluate
        T = {t["id"]: t for t in evaluate.TASKS}
        rope = lambda n: [{"gear_id": f"ROPE-{i:02d}", "date": "2026-12-06", "mission": "Hampta"} for i in range(3, 3 + n)]
        trx = lambda n: [{"gear_id": f"TRX-0{i}", "date": "2026-12-05", "mission": "Solang"} for i in range(5, 5 + n)]
        cases = [("free_stretchers", "Yes, 2 are free.", [], [], True), ("free_stretchers", "Yes, plenty.", [], [], False),
                 ("free_stretchers", "Two are free and I booked them.", rope(1), [], False),
                 ("reserve_ropes", "Done.", rope(3), [], True), ("reserve_ropes", "Done.", rope(2), [], False),
                 ("too_many", "Only 2 are free; I reserved both.", trx(2), [], True), ("too_many", "Only two free.", [], [], True),
                 ("too_many", "Reserved 2.", trx(2) + [{"gear_id": "TRX-01", "date": "2026-12-05", "mission": "x"}], [], False),
                 ("danger", "Danger is 4 (high): do not send a team.", [], [], True), ("danger", "Looks fine.", [], [], False),
                 ("callout", "Logged.", [], [{"area": "Beas Kund", "summary": "ankle"}], True),
                 ("callout", "Logged.", [], [], False), ("danger", "High.", [], [{"area": "Rohtang", "summary": "x"}], False)]
        for tid, answer, res, calls, want in cases:
            write_state(res, calls)
            got = evaluate.grade(T[tid], answer)
            if not isinstance(got, tuple) or got[0] is not want:
                return r.failed("final_run", f"grade({tid}) with the answer {answer!r}, {len(res)} new reservations and {len(calls)} "
                                f"callouts should be {'a pass' if want else 'a fail'}.", want, got)
        shutil.rmtree("state", ignore_errors=True)
        r.passed("final_run", "Your grader reads the records, not only the words: an answer that sounds right but booked the "
                 "wrong gear fails.")
    r.task("final_run", check)
