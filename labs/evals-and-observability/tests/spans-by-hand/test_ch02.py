"""Chapter 2: Ledgerline's spans, read from an in-memory exporter after one recorded conversation, after the same one with
another model's name in the replies, and after a turn that ends with the apology."""
import importlib
import os
import tempfile
import time

import r
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

QUESTION = "GST on a saree priced at Rs 1,001 a piece?"
RECORDED = [  # the two model calls of this question: what each one read, wrote and ended with
    {"gen_ai.usage.input_tokens": 431, "gen_ai.usage.output_tokens": 22, "gen_ai.response.finish_reasons": ("tool_calls",)},
    {"gen_ai.usage.input_tokens": 483, "gen_ai.usage.output_tokens": 18, "gen_ai.response.finish_reasons": ("stop",)}]
OTHER = "gpt-4o-mini-2024-07-18"
MEMORY = InMemorySpanExporter()
SPANS = []
TOOL_RAN = []  # when a tool of that run began its work, in the clock of the spans


def ask(client=None):
    """Ask the recorded question once, and return its finished spans in the order in which they started."""
    MEMORY.clear()
    os.environ["LEDGERLINE_DB"] = os.path.join(tempfile.mkdtemp(), "ledgerline.db")
    importlib.import_module("ledgerline.agent").Ledgerline(client).answer("check", "T101", QUESTION)
    return sorted(MEMORY.get_finished_spans(), key=lambda s: s.start_time)


def spans():
    """The spans of one run, the same for both tasks."""
    if not SPANS:
        from ledgerline import telemetry, tools
        telemetry.setup(MEMORY)
        run = tools.run

        def watched(*args, **kwargs):
            TOOL_RAN.append(time.time_ns())
            return run(*args, **kwargs)
        tools.run = watched
        try:
            SPANS.extend(ask())
        finally:
            tools.run = run
    return SPANS


def another_model():
    """The recorded replies once more, from a gateway that passed the question on to another model and says so."""
    client = importlib.import_module("ledgerline.agent").client()
    create = client.chat.completions.create

    def renamed(*args, **kwargs):
        reply = create(*args, **kwargs)
        reply.model = OTHER
        return reply
    client.chat.completions.create = renamed
    return client


def two_at_once():
    """A model that asks for two tools in one message, and answers in words after that."""
    client = importlib.import_module("ledgerline.agent").client()
    create, replies = client.chat.completions.create, []

    def both(*args, **kwargs):
        if not replies:
            reply = create(*args, **kwargs)  # the recorded request for lookup_rate, and one more beside it
            second = reply.choices[0].message.tool_calls[0].model_copy(deep=True)
            second.id, second.function.name, second.function.arguments = "call_second", "validate_gstin", '{"gstin": "24AYTPJ8814D1Z8"}'
            reply.choices[0].message.tool_calls.append(second)
        else:
            reply = replies[0].model_copy(deep=True)
            reply.choices[0].message.tool_calls, reply.choices[0].message.content, reply.choices[0].finish_reason = None, "12%.", "stop"
        replies.append(reply)
        return reply
    client.chat.completions.create = both
    return client


def with_words(all_spans) -> tuple | None:
    """A span that holds the text of a message, as (name of the span, name of the attribute)."""
    return next(((s.name, k) for s in all_spans for k, v in s.attributes.items() if any(text in str(v) for text in (QUESTION, "You are Ledgerline", "The GST on a saree priced"))), None)


def never_done():
    """A model that asks for the same tool in every round: after six of them Ledgerline apologises."""
    client = importlib.import_module("ledgerline.agent").client()
    create, first = client.chat.completions.create, []

    def again(*args, **kwargs):
        if not first:
            first.append(create(*args, **kwargs))
        return first[0]
    client.chat.completions.create = again
    return client


def test_chat_span():
    def check():
        def bad(why, want=None, got=None):
            return r.failed("chat_span", why, want, got)
        chats = [s for s in spans() if s.name.startswith("chat")]
        if not chats:
            return bad("no span named \"chat lab-chat\" was recorded. Start one around the model call, with the name and the "
                       "kind from the first row of the lesson's table. A span is recorded when it ends: the with block does that, and after start_span() you call end() yourself.",
                       "chat lab-chat spans", [s.name for s in spans()] or "no spans at all")
        if len(chats) != 2:
            return bad("this question needs two model calls, so it should leave two chat spans: start the span inside the "
                       "loop, around the call itself, not around the loop.", 2, len(chats))
        for s, recorded in zip(chats, RECORDED):
            if s.name != "chat lab-chat" or s.kind.name != "CLIENT":
                return bad("the span's name is the operation and the model, and its kind is CLIENT: the model is another "
                           "service that Ledgerline calls.", "chat lab-chat [CLIENT]", f"{s.name} [{s.kind.name}]")
            for k, v in {"gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai", "gen_ai.request.model": "lab-chat",
                         "gen_ai.response.model": "lab-chat"}.items():
                if s.attributes.get(k) != v:
                    late = " It comes from the reply, so set it after the call, and still inside the with block: a span that has ended takes no more attributes." if k == "gen_ai.response.model" else ""
                    return bad(f"{k} should be {v!r} on every chat span.{late}", v, s.attributes.get(k, "not set"))
            for k, v in recorded.items():
                got = s.attributes.get(k)
                if got is None:
                    return bad(f"{k} is missing: set it from the reply, after the call and before the span ends.", v, "not set")
                if k.endswith("finish_reasons") and isinstance(got, str):
                    return bad(f"{k} is a list with one entry for each choice, not a text.", list(v), got)
                if got != v:
                    return bad(f"{k} is not what the recorded reply says. (prompt_tokens is what the model read, "
                               "completion_tokens is what it wrote.)", v, got)
        for s in chats:
            if any(s.start_time <= ran < s.end_time for ran in TOOL_RAN):
                return bad("a tool ran while a chat span was still open. The span times the model call and nothing else: end its with block "
                           "as soon as the reply is there, and leave the rest of the round outside.", "the tool after the chat span", "the tool inside it")
        words = with_words(chats)
        if words:
            return bad(f"{words[1]} holds the text of a message. Prompts and replies can hold traders' details, so spans carry counts and names, and no words by default. (Chapter 5 switches the words on, "
                       "and masks them.)", "no message text on a span", words[1])
        # The lab's gateway answers under the name that was asked for, so MODEL and reply.model look the same above.
        for s in ask(another_model()):
            if not s.name.startswith("chat"):
                continue
            if s.attributes.get("gen_ai.response.model") != OTHER:
                return bad("gen_ai.response.model is the model that answered, and the reply says which one that was. The check asked "
                           "once more, and this time another model answered: your span does not show it.", OTHER,
                           s.attributes.get("gen_ai.response.model"))
            if s.attributes.get("gen_ai.request.model") != "lab-chat":
                return bad("gen_ai.request.model is the model that Ledgerline asked for, also when another one answers.",
                           "lab-chat", s.attributes.get("gen_ai.request.model"))
        r.passed("chat_span", "2 chat spans, finish reasons ['tool_calls', 'stop'], 914 input tokens in all.")
    r.task("chat_span", check)


def test_tool_spans():
    def check():
        def bad(why, want=None, got=None):
            return r.failed("tool_spans", why, want, got)
        all_spans = spans()
        roots = [s for s in all_spans if s.name == "invoke_agent ledgerline"]
        named = [s.name for s in all_spans if s.name.startswith("invoke_agent") and s.name != "invoke_agent ledgerline"]
        if not roots and named:
            return bad("the agent span has another name. It is made of the operation and the agent.", "invoke_agent ledgerline", ", ".join(named))
        if len(roots) != 1:
            return bad("one span named \"invoke_agent ledgerline\" should cover the whole turn, all rounds of the loop.",
                       1, len(roots))
        root = roots[0]
        if root.attributes.get("gen_ai.operation.name") != "invoke_agent" or root.attributes.get("gen_ai.agent.name") != "ledgerline":
            return bad("the agent span needs gen_ai.operation.name \"invoke_agent\" and gen_ai.agent.name \"ledgerline\".")
        tools = [s for s in all_spans if s.name.startswith("execute_tool") or "gen_ai.tool.name" in s.attributes]
        if not tools:
            return bad("the tool call left no execute_tool span: record the place where tools.run does the work.")
        t = tools[0]
        if t.name != "execute_tool lookup_rate" or t.attributes.get("gen_ai.tool.name") != "lookup_rate" \
                or t.attributes.get("gen_ai.operation.name") != "execute_tool":
            return bad("a tool span is called \"execute_tool \" plus the tool's name, and carries gen_ai.operation.name "
                       "\"execute_tool\" and gen_ai.tool.name.", "execute_tool lookup_rate", t.name)
        if not str(t.attributes.get("gen_ai.tool.call.id", "")).startswith("call_"):
            return bad("gen_ai.tool.call.id is the id the model gave this call: call.id.", "call_...",
                       t.attributes.get("gen_ai.tool.call.id", "not set"))
        for s in (root, t):
            if s.kind.name != "INTERNAL":
                return bad(f"{s.name} is work inside Ledgerline's own process, so its kind is INTERNAL.", "INTERNAL", s.kind.name)
        if not any(t.start_time <= ran < t.end_time for ran in TOOL_RAN):
            return bad("the execute_tool span was open for nothing: the tool ran before it or after it. tools.run() belongs inside the span, so that the span times it.", "the tool inside its span",
                       "the tool outside it")
        words = with_words(all_spans)
        if words:
            return bad(f"{words[1]} on the span {words[0]} holds the text of a message. Spans carry counts and names, and no words by default: prompts and replies can hold traders' details.",
                       "no message text on a span", words[1])
        by_id = {s.context.span_id: s for s in all_spans}
        for s in all_spans:
            if s is root:
                continue
            parent = by_id.get(s.parent.span_id) if s.parent else None
            if parent is None:
                return bad("every chat and execute_tool span should start inside the agent span's with block, so that one "
                           "turn is one trace.", "one trace", f"outside it: {s.name}")
            if parent is not root:
                return bad(f"{s.name} is a child of {parent.name}. A chat span ends when the model's reply is there; what "
                           "happens after it belongs to the agent span.", "a child of invoke_agent ledgerline", f"a child of {parent.name}")
        pair = [(s.name, s.attributes.get("gen_ai.tool.call.id")) for s in ask(two_at_once()) if "gen_ai.tool.name" in s.attributes]
        if [name for name, _ in pair] != ["execute_tool lookup_rate", "execute_tool validate_gstin"] or pair[1][1] != "call_second" or pair[0][1] == "call_second":
            return bad("the check asked once more, and this time the model asked for two tools in one message. Every call needs a span of its own, with its own name and its own call id.",
                       "execute_tool lookup_rate, execute_tool validate_gstin", ", ".join(f"{name} ({i})" for name, i in pair) or "no tool span")
        sorry = [s.name for s in ask(never_done())]
        if sorry.count("invoke_agent ledgerline") != 1:
            return bad("the check asked once more, with a model that wants a tool in every round. After six rounds Ledgerline apologises, and that "
                       "turn left no agent span. A span is recorded only when it ends, so it has to end on this way out too.",
                       "invoke_agent ledgerline", f"{len(sorry)} spans, and no agent span among them" if sorry else "no spans at all")
        r.passed("tool_spans", f"One trace for the turn: invoke_agent ledgerline, with {len(tools)} execute_tool span "
                 "(lookup_rate) between the two chat spans.")
    r.task("tool_spans", check)
