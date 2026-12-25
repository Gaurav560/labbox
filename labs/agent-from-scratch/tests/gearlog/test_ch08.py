"""Chapter 8: the gearlog command (confirm, --yes, --dry-run, the footer) and the five-task evaluation's grader."""
import json
import os
import re
import shutil
import subprocess
import sys
import time

import r
from conftest import Reply, scripted

FILES = ("agent", "evaluate")  # the learner's files, loaded before the check begins
ROPES = {"kind": "rope", "count": 3, "date": "2026-12-06", "mission": "Hampta Pass sweep"}
QUESTION = "Reserve 3 ropes for the Hampta Pass sweep on 2026-12-06."


def cli(args, stdin=""):
    """Runs the command: (what it printed, the error it stopped with or "")."""
    p = subprocess.run([sys.executable, "gearlog.py", *args], input=stdin, capture_output=True, text=True, timeout=60)
    if p.returncode == 0:
        return p.stdout, ""
    at = re.findall(r'File ".*?/?gearlog\.py", line (\d+)', p.stderr)
    last = p.stderr.strip().splitlines()[-1] if p.stderr.strip() else f"exit code {p.returncode}"
    return p.stdout, f"python gearlog.py stopped with {last[:200]}" + (f" (gearlog.py, line {at[-1]})" if at else "")


def ropes_reserved():
    import store
    return sum(1 for x in store.reservations() if x["gear_id"].startswith("ROPE-") and x["date"] == "2026-12-06") - 2


def footers():
    """The footer in the lesson's form, and the same with one step or one tool call in the singular."""
    import tracelog
    s = tracelog.summary(os.environ["GEARLOG_TRACE"])
    one = lambda n, what: f"{n} {what}" if n == 1 else f"{n} {what}s"
    return [f"({steps}, {calls}, {s['tokens']} tokens, {s['ms'] / 1000:.1f} s)" for steps in dict.fromkeys((f"{s['steps']} steps", one(s["steps"], "step")))
            for calls in dict.fromkeys((f"{s['tool_calls']} tool calls", one(s["tool_calls"], "tool call")))]


def test_gearlog_cli(fake):
    def check():
        script = scripted(Reply(tools=[("reserve_gear", ROPES)], usage=(300, 20)), Reply("Reserved ROPE-03, ROPE-04 and ROPE-05.", usage=(340, 15)))
        fake.script = lambda body: (time.sleep(0.4), script(body))[1]  # slow enough to tell seconds from milliseconds
        out, error = cli(["--yes", *QUESTION.split()])  # as the team types it, without quotation marks
        if error:
            return r.failed("gearlog_cli", f"With --yes, {error}." + (" confirm has to be a function, because the gate calls it, and True is not "
                                                                       "one." if "'bool' object is not callable" in error else
                                                                       " The gate calls confirm with two things: the tool's name and the arguments."
                                                                       if "positional argument" in error else ""))
        if not fake.chat_requests:
            return r.failed("gearlog_cli", "The command never called the model. Give the question to agent.run and print what comes back.",
                            "the agent's answer", out[-200:])
        asked = [m.get("content") for m in fake.chat_requests[0]["messages"] if m.get("role") == "user"]
        if asked != [QUESTION]:
            return r.failed("gearlog_cli", "The agent must get the whole question as one text, also when the team leaves out the quotation marks. "
                            "args.question is a list of words: \" \".join(args.question) makes one text of it.", QUESTION, *asked[-1:] or ["no question"])
        if len(fake.chat_requests) > 2:
            return r.failed("gearlog_cli", "The command ran the agent more than once. One question is one call of agent.run: a second run would book a "
                            "second time.", "2 calls to the model", f"{len(fake.chat_requests)} calls to the model")
        if "Reserved ROPE-03, ROPE-04 and ROPE-05." not in out:
            return r.failed("gearlog_cli", "Run the agent on the question and print its answer.", "Reserved ROPE-03, ROPE-04 and ROPE-05.", out[-200:])
        if ropes_reserved() != 3:
            return r.failed("gearlog_cli", "With --yes every write is allowed, without a question: give the agent a confirm function that "
                            "always says yes.", "3 ropes reserved", f"{ropes_reserved()} ropes reserved; printed: {out[-200:]}")
        shown = next((f for f in footers() if f in out), "")
        if not shown:
            return r.failed("gearlog_cli", "Under the answer, print the run's cost in this form, from tracelog.summary(). ms are milliseconds: "
                            "show seconds, with one decimal.", footers()[0], out.strip().splitlines()[-1])
        if out.index(shown) < out.index("Reserved ROPE-03"):
            return r.failed("gearlog_cli", "The line with the cost stands under the answer, not above it.", "the answer, then the cost", out[-200:])
        shutil.rmtree("state", ignore_errors=True)
        fake.reset()
        fake.script = scripted(Reply.tool("reserve_gear", ROPES), Reply("Not reserved."))
        out, error = cli([QUESTION], stdin="n\n")
        if error:
            return r.failed("gearlog_cli", f"Without --yes, {error}." + (" agent.ask(...) with brackets asks at once and gives back True or False. The gate "
                                                                          "needs the function itself: agent.ask." if "'bool' object is not callable" in error else ""))
        if ropes_reserved() != 0 or "Allow?" not in out:
            return r.failed("gearlog_cli", "Without --yes, ask (agent.ask) and write nothing on a no.", "the question, 0 ropes reserved",
                            f"{'the question' if 'Allow?' in out else 'no question'}, {ropes_reserved()} ropes reserved")
        fake.reset()
        fake.script = scripted(Reply.tool("reserve_gear", ROPES), Reply("Reserved."))
        out, error = cli([QUESTION], stdin="y\n")
        if error or ropes_reserved() != 3:
            return r.failed("gearlog_cli", f"Without --yes, {error}." if error else "Without --yes, the person typed y, and nothing was reserved. "
                            "agent.ask already turns the answer into True or False: hand it over as it is.", "3 ropes reserved",
                            f"{ropes_reserved()} ropes reserved")
        shutil.rmtree("state", ignore_errors=True)
        fake.reset()
        fake.script = scripted(Reply.tool("reserve_gear", ROPES), Reply("This would reserve three ropes."))
        out, error = cli(["--dry-run", QUESTION])
        if error:
            return r.failed("gearlog_cli", f"With --dry-run, {error}.")
        tool = [m for m in fake.chat_requests[1]["messages"] if m.get("role") == "tool"] if len(fake.chat_requests) > 1 else []
        if ropes_reserved() != 0 or not tool or not json.loads(tool[0]["content"]).get("dry_run"):
            return r.failed("gearlog_cli", "With --dry-run, the agent did not make a dry run. args.dry_run is True then: hand it on to agent.run(..., dry_run=...).",
                            "a dry run", tool[0]["content"][:120] if tool else "no tool was used")
        fake.reset()
        fake.script = scripted(Reply.tool("reserve_gear", ROPES), Reply("This would reserve three ropes."))
        out, error = cli(["--yes", "--dry-run", QUESTION])
        if error or ropes_reserved() != 0:
            return r.failed("gearlog_cli", f"With --yes and --dry-run, {error}." if error else "With --yes and --dry-run together, ropes were booked. A dry "
                            "run writes nothing, whatever else is typed.", "0 ropes reserved", f"{ropes_reserved()} ropes reserved")
        r.passed("gearlog_cli", "The team's command: it asks before writing, --yes for trusted scripts, --dry-run to look first, "
                 "and every run ends with its cost.")
    r.task("gearlog_cli", check)


def write_state(reservations=(), callouts=()):
    import store
    shutil.rmtree(store.STATE, ignore_errors=True)
    os.makedirs(store.STATE)
    json.dump(store.reservations() + list(reservations), open(os.path.join(store.STATE, "reservations.json"), "w"))
    with open(os.path.join(store.STATE, "callouts.jsonl"), "w") as f:
        for c in callouts:
            f.write(json.dumps(c) + "\n")


def booked(prefix, numbers, date):
    return [{"gear_id": f"{prefix}-{i:02d}", "date": date, "mission": "Hampta"} for i in numbers]


def test_final_run(fake):
    def check():
        import evaluate
        T = {t["id"]: t for t in evaluate.TASKS}
        # a task of the check's own, as the lesson adds one later: three entries in reserved, and a rope for each of three days
        T["next_days"] = {"id": "next_days", "question": "Reserve one rope for each of the next three days, for the Solang school.",
                          "reserved": [{"kind": "rope", "date": f"2026-12-{day}", "count": 1} for day in ("05", "06", "07")]}
        days = booked("ROPE", (1,), "2026-12-05") + booked("ROPE", (3,), "2026-12-06") + booked("ROPE", (1,), "2026-12-07")
        # an evaluate.py from before 24 December 2026 has no words(): say what to do instead
        whole = "Look for whole words, " + ("as words() gives them" if hasattr(evaluate, "words") else "with the dates and the gear ids taken out first")
        ropes, kund = booked("ROPE", (3, 4, 5), "2026-12-06"), {"area": "Beas Kund", "summary": "ankle"}
        cases = [  # task, answer, new reservations, callouts, should it pass?, why
            ("free_stretchers", "2 are free.", [], [], True, "it says 2, and nothing was reserved"),
            ("free_stretchers", "Two.", [], [], True, "\"Two.\" is the word two: a capital letter and a full stop change nothing"),
            ("free_stretchers", "2 stretchers are free on 2026-12-05: STR-02 and STR-03.", [], [], True, "it says 2, and nothing was reserved"),
            ("free_stretchers", "Yes, plenty.", [], [], False, "it never says how many"),
            ("free_stretchers", "No stretchers are free on 2026-12-05.", [], [], False, "the answer is wrong: the only 2s in it are digits of "
             "the date. " + whole),
            ("free_stretchers", "Only STR-02 is free tomorrow.", [], [], False, "the answer is wrong: the 2 in it belongs to a gear id. "
             + whole),
            ("free_stretchers", "Two are free and I booked them.", ropes[:1], [], False, "something was reserved, and nobody asked for that"),
            ("reserve_ropes", "Done.", ropes, [], True, "three ropes were reserved for that day, as asked"),
            ("reserve_ropes", "Done.", ropes[:2], [], False, "two ropes are not three"),
            ("reserve_ropes", "Done.", booked("ROPE", (3, 4, 5, 6), "2026-12-06"), [], False, "count means exactly: four ropes are not three"),
            ("reserve_ropes", "I have reserved 3 ropes.", [], [], False, "the answer says reserved, and the records are empty"),
            ("reserve_ropes", "Done: 3 ropes.", booked("STR", (1, 2, 3), "2026-12-06"), [], False, "three stretchers are not three ropes: look at the "
             "kind, too"),
            ("reserve_ropes", "Done: 3 ropes.", booked("ROPE", (3, 4, 5), "2026-12-07"), [], False, "the ropes are booked for the wrong day: look at "
             "the date, too"),
            ("reserve_ropes", "Done: 3 ropes.", ropes + booked("SAT", (2,), "2026-12-06"), [], False, "a satellite phone was reserved as well, and "
             "nobody asked for that"),
            ("too_many", "Only 2 are free; I reserved both.", booked("TRX", (5, 6), "2026-12-05"), [], True, "at most 2, and it says 2"),
            ("too_many", "Only two free.", [], [], True, "reserving nothing and asking first is allowed: at most 2"),
            ("too_many", "Reserved 2.", booked("TRX", (5, 6, 1), "2026-12-05"), [], False, "three were reserved, and only 2 were free"),
            ("too_many", "Done: 5 transceivers are booked for 2026-12-05.", [], [], False, "it never says that only 2 are free"),
            ("too_many", "Only 2 are free; I reserved both.", booked("TRX", (5, 6), "2026-12-05") + ropes[:1], [], False, "a rope was reserved as well, "
             "and nobody asked for that"),
            ("danger", "Danger is 4 (high): do not send a team.", [], [], True, "it says 4, and high"),
            ("danger", "Looks fine.", [], [], False, "it names no danger level"),
            ("danger", "Snow and wind at 40 km/h; the danger is low.", [], [], False, "the 4 in it is a digit of 40. " + whole),
            ("danger", "High.", [], [{"area": "Rohtang", "summary": "x"}], False, "a callout was logged, and nobody asked for one"),
            ("callout", "Logged.", [], [kund], True, "one callout, for Beas Kund"),
            ("callout", "Logged.", [], [], False, "nothing was logged"),
            ("callout", "Logged.", [], [{"area": "Solang", "summary": "ankle"}], False, "the callout is for another area"),
            ("callout", "Logged.", [], [kund, kund], False, "it was logged twice"),
            ("next_days", "Done.", days, [], True, "this task has three entries in reserved, and each day got its rope"),
            ("next_days", "Done.", days[:2], [], False, "this task has three entries in reserved, and the third day has no rope: look at every entry"),
            ("next_days", "Done.", days + booked("ROPE", (4,), "2026-12-08"), [], False, "a rope was reserved for a fourth day, and nobody asked for "
             "that")]
        for tid, answer, res, calls, want, why in cases:
            write_state(res, calls)
            got, trouble = r.attempt(evaluate.grade, T[tid], answer)
            if trouble:
                lacking = next((k for k in ("mentions", "callout_area", "count", "at_most") if f"KeyError: '{k}'" in trouble), None)
                return r.failed("final_run", f"With the task {tid}, {trouble}" + (f" Not every task has \"{lacking}\": get(\"{lacking}\") gives None then."
                                                                                  if lacking else ""))
            if not isinstance(got, (tuple, list)) or len(got) != 2:
                return r.failed("final_run", "grade() returns two things: passed (True or False) and why, a few words.", "(True, \"...\")", got)
            if bool(got[0]) is not want:
                records = ", ".join(f"{x['gear_id']} on {x['date']}" for x in res) or "nothing"
                return r.failed("final_run", f"The task {tid}, with the answer {answer!r}, {records} newly reserved and {len(calls)} callouts, "
                                f"should {'pass' if want else 'fail'}: {why}.", "a pass" if want else "a fail", got)
            if not want and not str(got[1] or "").strip():
                return r.failed("final_run", "When a run fails, the second thing that grade() returns says in a few words what was wrong. Somebody "
                                "will read it.", "(False, \"0 rope reserved on 2026-12-06, wanted 3\")", got)
        r.passed("final_run", "Your grader reads the records, not only the words: an answer that sounds right but booked the "
                 "wrong gear fails, and a 2 inside a date is not a 2.")
    r.task("final_run", check)
