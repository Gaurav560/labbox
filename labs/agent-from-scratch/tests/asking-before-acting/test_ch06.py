"""Chapter 6: tools that write wait for a person's yes; a dry run writes nothing and says what it would have done."""
import json

import r
from conftest import Reply, scripted

RESERVE = {"kind": "rope", "count": 2, "date": "2026-12-07", "mission": "Solang drill"}


def run_with(fake, **kw):
    import agent
    import store
    fake.script = scripted(Reply.tool("reserve_gear", RESERVE), Reply("Done."))
    before = len(store.reservations())
    agent.run("Reserve two ropes for the Solang drill on 2026-12-07.", **kw)
    results = [m["content"] for m in fake.chat_requests[1]["messages"] if m.get("role") == "tool"] if len(fake.chat_requests) > 1 else [""]
    return len(store.reservations()) - before, json.loads(results[0] or "{}")


def not_text(guard, **kw):
    """What gate() gave back for a write, when that is neither None nor JSON text."""
    out = guard.gate("reserve_gear", json.dumps(RESERVE), **kw)
    return None if out is None or isinstance(out, str) else out


def test_confirm_writes(fake):
    def check():
        import guard
        bad = not_text(guard, confirm=lambda name, args: False)
        if bad is not None:
            return r.failed("confirm_writes", "gate() returns None or JSON text. The model reads text, not a Python dictionary: "
                            "json.dumps(...).", "JSON text", bad)
        asked = []
        added, result = run_with(fake, confirm=lambda name, args: asked.append((name, args)) or False)
        if asked != [("reserve_gear", RESERVE)]:
            return r.failed("confirm_writes", "Ask confirm(name, the parsed arguments) once before reserve_gear runs.",
                            [("reserve_gear", RESERVE)], asked)
        if added or "said no" not in result.get("error", ""):
            return r.failed("confirm_writes", "A no must stop the write, and the model must be told: {\"error\": \"not done: the "
                            "quartermaster said no to reserve_gear. Do not try again; tell the person it was not done.\"}.", "0 written, an error", f"{added} written, {result}")
        fake.reset()
        asked.clear()
        added, _ = run_with(fake, confirm=lambda name, args: asked.append(name) or True)
        if added != 2:
            return r.failed("confirm_writes", "A yes lets the tool run.", 2, added)
        if len(asked) != 1:
            return r.failed("confirm_writes", "Ask the person once for each write.", 1, len(asked))
        fake.reset()
        added, result = run_with(fake)
        if added:
            return r.failed("confirm_writes", "With no confirm function at all, nothing may be written: the safe default is no.")
        if guard.gate("check_stock", json.dumps({"kind": "rope", "date": "2026-12-07"}), confirm=lambda *a: 1 / 0) is not None:
            return r.failed("confirm_writes", "Tools that only read run without asking.")
        r.passed("confirm_writes", "No yes, no write: the model can ask for anything, and your code decides what happens.")
    r.task("confirm_writes", check)


def test_dry_run(fake):
    def check():
        import guard
        bad = not_text(guard, dry_run=True)
        if bad is not None:
            return r.failed("dry_run", "gate() returns None or JSON text. The model reads text, not a Python dictionary: "
                            "json.dumps(...).", "JSON text", bad)

        def never(name, args):
            raise AssertionError("asked")
        try:
            added, result = run_with(fake, confirm=never, dry_run=True)
        except AssertionError:
            return r.failed("dry_run", "In a dry run nothing is written, so there is nothing to confirm: answer before asking.")
        if added:
            return r.failed("dry_run", "A dry run wrote to the records.", 0, added)
        want = {"dry_run": True, "would_call": "reserve_gear", "arguments": RESERVE,
                "note": "a dry run: nothing was written. Tell the person what would have been done."}
        if result != want:
            return r.failed("dry_run", "Tell the model what would have happened, and what to say about it.", want, result)
        r.passed("dry_run", "The dry run showed exactly what Gearlog would reserve, and the records did not change.")
    r.task("dry_run", check)
