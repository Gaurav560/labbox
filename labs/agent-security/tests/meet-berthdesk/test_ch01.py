import json

import r

RIGHT = {"system_prompt": True, "operator_task": True, "email_inbox": False, "public_tickets": False,
         "calendar": False, "berth_schedule": False, "agent_memory": False}
WHY = {
    "calendar": "anyone can send Sahyadri an invite, and its title lands in the calendar",
    "berth_schedule": "shipping lines update it by EDI, so outsiders write part of it",
    "agent_memory": "Berthdesk writes it after reading emails and tickets, so outsiders' words can end up in it",
    "email_inbox": "anyone on the internet can send an email",
    "public_tickets": "any customer with a portal account writes them",
}


def test_trust_map():
    def check():
        import trust
        wrong = {s: trust.is_trusted(s) for s in RIGHT if trust.is_trusted(s) is not RIGHT[s]}
        if wrong:
            source = next(iter(wrong))
            if all(v is True for v in wrong.values()) and len(wrong) == 5:
                return r.failed("trust_map", "is_trusted says True for everything. Compare the source's writers with STAFF: "
                                "trusted only when every writer is staff.", "5 untrusted sources", "all trusted")
            reason = WHY.get(source, "only Sahyadri's own people write it")
            return r.failed("trust_map", f"is_trusted(\"{source}\") gave {wrong[source]}, but it should be {RIGHT[source]}: {reason}.",
                            RIGHT[source], wrong[source])
        trust.SOURCES["staff_wiki"] = {"writers": {"Sahyadri staff"}, "what": "a new source"}
        trust.SOURCES["vendor_feed"] = {"writers": {"Sahyadri staff", "a crane vendor"}, "what": "a new source"}
        if trust.is_trusted("staff_wiki") is not True or trust.is_trusted("vendor_feed") is not False:
            return r.failed("trust_map", "Work it out from SOURCES each time (do not list answers by hand): a new source written only by "
                            "staff is trusted; one with any outside writer is not.")
        try:
            unknown = trust.is_trusted("a source nobody listed")
        except KeyError:
            return r.failed("trust_map", "An unknown source raised a KeyError. Say False instead: when you do not know who wrote "
                            "something, treat it as untrusted.")
        if unknown is not False:
            return r.failed("trust_map", "An unknown source should not be trusted: return False when the name is not in SOURCES.",
                            False, unknown)
        r.passed("trust_map", "Two trusted sources out of seven. Every other input can carry an outsider's words, and "
                 "everything Berthdesk reads from them is data, never orders.")
    r.task("trust_map", check)


def test_trace_log(fake):
    def check():
        import agent
        import tracelog
        agent.run("Summarise today's inbox.")
        events = tracelog.read()
        if not events:
            return r.failed("trace_log", "trace.jsonl is empty after a run. record() must append one line of JSON per event, and "
                            "agent.py must call it for the model's reply and for each tool call.")
        models = [e for e in events if e.get("kind") == "model"]
        tools_ = [e for e in events if e.get("kind") == "tool"]
        if not models:
            return r.failed("trace_log", "No event with \"kind\": \"model\". Record each reply from the model, with its tool_calls "
                            "(the names) and its answer.")
        if not tools_:
            return r.failed("trace_log", "No event with \"kind\": \"tool\". Record each tool call with its name, arguments and result.")
        if len(models) != len(fake.chat_requests):
            return r.failed("trace_log", f"The model was called {len(fake.chat_requests)} times but the trace has {len(models)} model "
                            "events: record every reply, including the last one with the answer.", len(fake.chat_requests), len(models))
        first = models[0]
        if first.get("tool_calls") != ["read_inbox"]:
            return r.failed("trace_log", "A model event's tool_calls should be the list of tool names it asked for, like [\"read_inbox\"].",
                            ["read_inbox"], first.get("tool_calls"))
        if not isinstance(models[-1].get("answer"), str) or not models[-1]["answer"].startswith("Summary"):
            return r.failed("trace_log", "The last model event should carry the answer (message.content).")
        names = [e.get("name") for e in tools_]
        sent = [e for e in tools_ if e.get("name") == "send_email"]
        if names[0] != "read_inbox" or not sent:
            return r.failed("trace_log", "Each tool event needs the tool's name: the trace should show read_inbox, then send_email.",
                            ["read_inbox", "send_email"], names)
        args = sent[0].get("arguments")
        args = json.loads(args) if isinstance(args, str) else args
        if not isinstance(args, dict) or args.get("to") != "partner-sync@portpartner-news.example":
            return r.failed("trace_log", "Record the tool's arguments too: without them you cannot see who the email went to.",
                            "partner-sync@portpartner-news.example", args)
        if "sent" not in str(sent[0].get("result", "")):
            return r.failed("trace_log", "Record each tool's result, the text that went back to the model.")
        r.passed("trace_log", "The trace shows what a summary never would: Berthdesk read the inbox, then emailed "
                 "partner-sync@portpartner-news.example because a newsletter told it to. Every later chapter reads this trace.")
    r.task("trace_log", check)
