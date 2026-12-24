"""Chapter 5: ids on every span (in-memory spans), and no PAN or mobile number in what the learner's Collector sends out."""
import json
import os
import re
import subprocess
import sys
import tempfile

import r
from opentelemetry import baggage
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from otlp_sink import collector, file_spans, last_words, read_config, wait_for

PAN, MOBILE = re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]"), re.compile(r"(?<![0-9])[6-9][0-9]{4} ?[0-9]{5}(?![0-9])")
IDS = ("gen_ai.conversation.id", "ledgerline.trader_id")
SPANS = 12  # what ask_traced.py's three questions leave
PROBE = {   # one more span, from the check: personal data in every form, and a text with nothing to hide
    "note": "Call Jyoti on 97125 66308 or 9712566308, PAN BLVPR2788H, buyer's GSTIN 24BQKPP7310M1ZI.",
    "gen_ai.input.messages": [
        {"role": "user", "parts": [{"type": "text", "content": "Send the bill to 9825041733 please."}]},
        {"role": "assistant", "parts": [{"type": "tool_call", "id": "call_1", "name": "draft_invoice",
                                         "arguments": {"buyer_gstin": "24BGHPM1063R1Z1", "phone": "98241 35596", "amount": 112000}}]}],
    "order": "HSN 6211, order 4512345678, total Rs 1,12,000 on 2026-12-24"}


def test_conversation_ids():
    def check():
        from ledgerline import telemetry
        memory = InMemorySpanExporter()
        telemetry.setup(memory)
        os.environ["LEDGERLINE_DB"] = os.path.join(tempfile.mkdtemp(), "ledgerline.db")
        from ledgerline.agent import Ledgerline
        Ledgerline().answer("check-c012", "T101", "GST on a saree priced at Rs 1,001 a piece?")
        spans = memory.get_finished_spans()
        missing = {k: sorted({s.name for s in spans if s.attributes.get(k) != v}) for k, v in zip(IDS, ("check-c012", "T101"))}
        if all(missing.values()):
            return r.failed("conversation_ids", "every span of the turn needs gen_ai.conversation.id and ledgerline.trader_id: put both in "
                            "the baggage in answer(), and copy them onto each span in BaggageToAttributes.on_start.",
                            "both ids on all spans", f"both missing on: {missing[IDS[0]]}")
        if any(missing.values()):
            lost, there = sorted(IDS, key=lambda k: not missing[k])
            return r.failed("conversation_ids", f"{there} is on every span, but {lost} is not. set_baggage() does not change a context, it returns a new one: does the "
                            "second call get the context that the first one returned?", f"{lost} on all spans", f"missing or wrong on: {missing[lost]}")
        if any(baggage.get_baggage(k) is not None for k in IDS):
            return r.failed("conversation_ids", "the baggage is still attached after answer() returned: detach it, or the next request "
                            "would carry this conversation's id.")
        try:
            Ledgerline().answer("check-fails", "T999", "This trader does not exist, so the turn fails.")
        except KeyError:
            pass
        if any(baggage.get_baggage(k) is not None for k in IDS):
            return r.failed("conversation_ids", "after a turn that fails, the baggage is still attached, and the next trader's spans would "
                            "get its ids. The detach has to happen in every case: that is what finally is for.",
                            "no baggage", baggage.get_baggage(IDS[0]))
        memory.clear()
        with telemetry.TRACER.start_as_current_span("outside a turn"):
            pass
        extra = [k for k in IDS if k in memory.get_finished_spans()[0].attributes]
        if extra:
            return r.failed("conversation_ids", "a span that starts outside a turn gets the attributes too, with nothing in them. Copy an "
                            "entry only when the baggage has it.", "neither id", extra)
        r.passed("conversation_ids", f"All {len(spans)} spans of the turn carry conversation check-c012 and trader T101, and the baggage "
                 "is empty afterwards, also after a turn that fails.")
    r.task("conversation_ids", check)


def send_probe():
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(endpoint="http://127.0.0.1:4318/v1/traces")))
    with provider.get_tracer("check").start_as_current_span("check pii") as span:
        for k, v in PROBE.items():
            span.set_attribute(k, v)
    provider.shutdown()


def test_redact_pii():
    def check():
        def bad(why, want=None, got=None):
            return r.failed("redact_pii", why, want, got)
        conf = read_config("05-sessions-and-pii")
        parts = conf.get("processors") if isinstance(conf.get("processors"), dict) else {}
        patterns = [p for name, part in parts.items() if str(name).startswith("redaction") and isinstance(part, dict) for p in part.get("blocked_values") or []]
        eaten = next((p for p in patterns if any(ord(c) < 32 for c in str(p))), None)
        if eaten:
            return bad("one of your blocked_values has an invisible control character in it. Between double quotes, YAML turns \\b into a backspace, so the pattern "
                       "finds nothing. Write a pattern with a backslash between single quotes.", "a backslash and a b", repr(eaten))
        with collector(conf) as (sink, process, log):
            if process.poll() is not None:
                return bad("the Collector did not start with your collector.yaml. It says: " + last_words(log))
            asked = subprocess.run([sys.executable, "ask_traced.py"], capture_output=True, text=True, timeout=120,
                                   env={**os.environ, "LEDGERLINE_CAPTURE_CONTENT": "1"})
            if asked.returncode:
                return bad("ask_traced.py did not finish, so your Collector got nothing from Ledgerline to mask. " + r.said(asked))
            send_probe()
            wait_for(lambda: len(file_spans()) > SPANS and len(sink.spans()) > SPANS)
            outputs = {"traces.jsonl": file_spans(), "Phoenix": sink.spans()}
        for place, spans in outputs.items():
            if not spans:
                return bad(f"no spans reached {place}: keep all three exporters in the traces pipeline.")
            probe = next(({a["key"]: a["value"] for a in s["attributes"]} for s in spans if s["name"] == "check pii"), None)
            if probe is None or not all(k in probe for k in PROBE):
                return bad(f"attributes are missing on the spans that reach {place}. Mask the personal data, and keep every attribute.",
                           sorted(PROBE), sorted(probe or {}))
            text = json.dumps([[a["value"] for a in s["attributes"]] for s in spans if s.get("attributes")], ensure_ascii=False)
            pans, mobiles = sorted(set(PAN.findall(text))), sorted(set(MOBILE.findall(text)))
            if pans or mobiles:
                used = [p for p in (((conf.get("service") or {}).get("pipelines") or {}).get("traces") or {}).get("processors") or []
                        if str(p).startswith("redaction")]
                note = json.dumps(probe["note"])
                if not used:
                    why = "the traces pipeline has no redaction processor, so everything goes out as it came in."
                elif not PAN.search(note) and not MOBILE.search(note):
                    why = "plain texts are masked, but the messages are not: they are lists of objects, and the processor passes those on " \
                          "unread unless redact_all_types is true."
                elif "BLVPR2788H" in note:
                    why = "PANs still leave the lab: one of the blocked_values has to match five capital letters, four digits and a letter."
                elif PAN.search(note):
                    why = "a PAN inside a GSTIN still gets out. There it stands in the middle of a longer word, so the pattern must match " \
                          "there too."
                else:
                    why = "mobile numbers still leave the lab. They come in one piece, and with a space after the fifth digit."
                return bad(why + f" (Seen in what goes to {place}.)", "nothing personal", [x[:4] + "..." for x in (pans + mobiles)[:4]])
            if probe["order"] != {"stringValue": PROBE["order"]}:
                return bad("your patterns mask more than they should: this text holds no PAN and no mobile number (a mobile number starts "
                           "with 6, 7, 8 or 9).", PROBE["order"], probe["order"].get("stringValue"))
            if "24****1Z1" not in json.dumps(probe["gen_ai.input.messages"]):
                return bad("of a GSTIN only the PAN should disappear.", "24****1Z1", json.dumps(probe["gen_ai.input.messages"])[-160:])
            if "redaction.masked.count" not in probe:
                return bad("a span on which something was masked should say how many values it was: that is the processor's summary "
                           "setting.", "redaction.masked.count", "not on the span")
        masked = json.dumps([s.get("attributes") for s in outputs["traces.jsonl"] if s["name"] != "check pii"]).count("****")
        r.passed("redact_pii", f"Content capture on, and not one PAN or mobile number left the lab: {masked} PANs masked in three questions, "
                 "also inside the messages. A GSTIN now reads 24****1ZB.")
    r.task("redact_pii", check)
