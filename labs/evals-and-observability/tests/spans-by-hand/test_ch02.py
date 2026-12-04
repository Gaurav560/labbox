"""Chapter 2: Ledgerline's spans, read from an in-memory exporter after one recorded conversation."""
import importlib
import os
import tempfile

import r
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

QUESTION = "GST on a saree priced at Rs 1,001 a piece?"
MEMORY = InMemorySpanExporter()


def spans():
    """Run one recorded question once, and return its finished spans."""
    if not MEMORY.get_finished_spans():
        from ledgerline import telemetry
        telemetry.setup(MEMORY)
        os.environ["LEDGERLINE_DB"] = tempfile.mktemp(suffix=".db")
        agent = importlib.import_module("ledgerline.agent")
        agent.Ledgerline().answer("check", "T101", QUESTION)
    return MEMORY.get_finished_spans()


def test_chat_span():
    def check():
        chats = [s for s in spans() if s.name.startswith("chat")]
        if not chats:
            return r.failed("chat_span", "no span named \"chat lab-chat\" was recorded. Wrap the model call in "
                            "TRACER.start_as_current_span(f\"chat {MODEL}\", kind=SpanKind.CLIENT).",
                            "chat lab-chat spans", [s.name for s in spans()] or "no spans at all")
        s = chats[0]
        if s.name != "chat lab-chat" or s.kind.name != "CLIENT":
            return r.failed("chat_span", "the span name is the operation and the model, and the kind is CLIENT: the model is "
                            "another service Ledgerline calls.", "chat lab-chat [CLIENT]", f"{s.name} [{s.kind.name}]")
        want = {"gen_ai.operation.name": "chat", "gen_ai.provider.name": "openai", "gen_ai.request.model": "lab-chat"}
        for k, v in want.items():
            if s.attributes.get(k) != v:
                return r.failed("chat_span", f"set {k} to {v!r} when the span starts.", v, s.attributes.get(k))
        for k in ("gen_ai.response.model", "gen_ai.usage.input_tokens", "gen_ai.usage.output_tokens", "gen_ai.response.finish_reasons"):
            if k not in s.attributes:
                return r.failed("chat_span", f"{k} is missing: set it from the reply after the call returns.")
        tokens = sum(c.attributes["gen_ai.usage.input_tokens"] for c in chats)
        r.passed("chat_span", f"{len(chats)} chat spans, finish reasons {[c.attributes['gen_ai.response.finish_reasons'][0] for c in chats]}, "
                 f"{tokens} input tokens in all.")
    r.task("chat_span", check)


def test_tool_spans():
    def check():
        all_spans = spans()
        roots = [s for s in all_spans if s.name == "invoke_agent ledgerline"]
        if len(roots) != 1:
            return r.failed("tool_spans", "one INTERNAL span \"invoke_agent ledgerline\" should wrap the whole turn.",
                            1, len(roots))
        root = roots[0]
        if root.attributes.get("gen_ai.operation.name") != "invoke_agent" or root.attributes.get("gen_ai.agent.name") != "ledgerline":
            return r.failed("tool_spans", "the agent span needs gen_ai.operation.name \"invoke_agent\" and gen_ai.agent.name \"ledgerline\".")
        tools = [s for s in all_spans if s.name.startswith("execute_tool")]
        if not tools:
            return r.failed("tool_spans", "no execute_tool span: wrap each tools.run(...) call in one.")
        t = tools[0]
        if t.name != f"execute_tool {t.attributes.get('gen_ai.tool.name')}" or not t.attributes.get("gen_ai.tool.call.id"):
            return r.failed("tool_spans", "name it \"execute_tool \" + the tool's name, and set gen_ai.tool.name and "
                            "gen_ai.tool.call.id (call.id).", "execute_tool lookup_rate", t.name)
        orphans = [s.name for s in all_spans if s is not root and (s.parent is None or s.context.trace_id != root.context.trace_id)]
        if orphans:
            return r.failed("tool_spans", "every chat and execute_tool span should sit inside the invoke_agent span (start them "
                            "inside its with block), so one turn is one trace.", "one trace", f"outside it: {orphans}")
        r.passed("tool_spans", f"One trace for the turn: invoke_agent ledgerline, with {len(tools)} execute_tool span(s) "
                 f"({', '.join(sorted({s.attributes['gen_ai.tool.name'] for s in tools}))}) between the chat spans.")
    r.task("tool_spans", check)
