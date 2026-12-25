"""Chapter 5: ids on every span (in-memory spans), and no PAN or mobile number in what the learner's Collector sends out."""
import json
import os
import re
import subprocess
import sys
import tempfile

import r
from opentelemetry import baggage, context, trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from otlp_sink import collector, file_spans, last_words, read_config, wait_for

PAN, MOBILE = re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]"), re.compile(r"(?<![0-9])[6-9][0-9]{4} ?[0-9]{5}(?![0-9])")
IDS = ("gen_ai.conversation.id", "ledgerline.trader_id")
SPANS = 12  # what ask_traced.py's three questions leave
PROBE = {   # one more span, from the check: personal data in every form, and a text with nothing to hide
    "note": "Call Jyoti on 97125 66308, 9712566308 or 63540 12789, PAN BLVPR2788H, buyer's GSTIN 24BQKPP7310M1ZI.",
    "gen_ai.input.messages": [
        {"role": "user", "parts": [{"type": "text", "content": "Send the bill to 9825041733 please."}]},
        {"role": "assistant", "parts": [{"type": "tool_call", "id": "call_1", "name": "draft_invoice",
                                         "arguments": {"buyer_gstin": "24BGHPM1063R1Z1", "phone": "98241 35596", "amount": 112000}}]}],
    "order": "HSN 6211, order 4512345678, total Rs 1,12,000 on 2026-12-24"}


HALL = {"market.hall": "3"}  # what the web service in front of Ledgerline may have put into the baggage already


def turn(ledgerline, *question) -> tuple[dict, dict]:
    """One turn inside a context that has an entry of its own. Gives the baggage during the turn, and the baggage after it."""
    from ledgerline import tools
    during, real = {}, tools.run

    def spy(*args, **kwargs):
        during.update(baggage.get_all())
        with trace.get_tracer("another.library").start_as_current_span("a span of another library"):
            return real(*args, **kwargs)
    tools.run, token = spy, context.attach(baggage.set_baggage("market.hall", "3"))
    try:
        ledgerline.answer(*question)
    except KeyError:  # the trader of the second turn does not exist
        pass
    finally:
        after, tools.run = dict(baggage.get_all()), real
        context.detach(token)
    return during, after


def test_conversation_ids():
    def check():
        def bad(why, want=None, got=None):
            return r.failed("conversation_ids", why, want, got)
        from ledgerline import telemetry
        memory = InMemorySpanExporter()
        telemetry.setup(memory)
        os.environ["LEDGERLINE_DB"] = os.path.join(tempfile.mkdtemp(), "ledgerline.db")
        from ledgerline.agent import Ledgerline
        want = dict(zip(IDS, ("check-c012", "T101")))
        during, after = turn(Ledgerline(), "check-c012", "T101", "GST on a saree priced at Rs 1,001 a piece?")
        spans = memory.get_finished_spans()
        own = [s for s in spans if s.name != "a span of another library"]
        held = {k: during[k] for k in IDS if k in during}
        missing = {k: sorted({s.name for s in spans if s.attributes.get(k) != v}) for k, v in want.items()}
        if not held:
            if not any(s.attributes.get(k) != v for s in own for k, v in want.items()):
                return bad("your own spans have the ids, but the baggage is empty while the turn runs, so a span that another library starts gets none. Put both ids into the baggage in "
                           "answer(), and let on_start() copy them.", "both ids on every span", "none on: " + missing[IDS[0]][0])
            return bad("the baggage is empty while _answer() works. answer() has to put both ids into it, and a context that set_baggage() returned counts only when it is attached.",
                       "both ids in the baggage", "nothing in the baggage")
        if held != want:
            if [held.get(k) for k in IDS] == [want[k] for k in reversed(IDS)]:
                return bad("the two ids are swapped in the baggage.", f"{IDS[0]}: check-c012, {IDS[1]}: T101", ", ".join(f"{k}: {v}" for k, v in held.items()))
            if len(held) == 1 and set(held.items()) <= set(want.items()):
                (there,), (lost,) = held, set(IDS) - set(held)
                return bad(f"while the turn runs, the baggage holds {there}, but not {lost}. set_baggage() does not change a context, it returns a new one: does the second call get the "
                           "context that the first one returned?", f"{IDS[0]} and {IDS[1]}", f"only {there}")
            return bad("the baggage does not hold the two ids that answer() got.", ", ".join(f"{k}: {v}" for k, v in want.items()), ", ".join(f"{k}: {v}" for k, v in held.items()))
        if any(missing.values()):
            lost = [k for k in IDS if missing[k]]
            return bad("answer() is right: both ids are in the baggage while the turn runs. "
                       + ("Now BaggageToAttributes.on_start() has to copy them onto each new span." if len(lost) == 2 else f"But on_start() copies only one of them. {lost[0]} is not on the spans."),
                       "both ids on every span", f"{' and '.join(lost)} missing or wrong on: {', '.join(missing[lost[0]])}")
        if any(k in after for k in IDS):
            return bad("the baggage is still attached after answer() returned, so the next request would carry this conversation's id. detach() takes it off again, and it needs the token that "
                       "attach() returned.")
        if after != HALL:
            return bad("before the turn, the baggage had an entry of its own, market.hall. After it that entry is gone. detach(), with the token that attach() returned, brings back the context "
                       "from before, with everything in it.", HALL, after or "an empty baggage")
        _, after = turn(Ledgerline(), "check-fails", "T999", "This trader does not exist, so the turn fails.")
        if any(k in after for k in IDS):
            return bad("after a turn that fails, the baggage is still attached, and the next trader's spans would get its ids. The detach has to happen in every case: that is what finally is "
                       "for.", "no baggage of this turn", after.get(IDS[0]))
        memory.clear()
        other = dict(zip(IDS, ("check-other", "T104")))
        elsewhere = baggage.set_baggage(IDS[1], other[IDS[1]], baggage.set_baggage(IDS[0], other[IDS[0]]))
        telemetry.TRACER.start_span("started in another context", context=elsewhere).end()
        got = {k: v for k, v in memory.get_finished_spans()[0].attributes.items() if k in IDS}
        if got != other:
            return bad("a span can start in another context than the current one: start_span(..., context=ctx). on_start() gets that context as its second argument. Hand it to get_baggage(), "
                       "which looks into the current context otherwise.", ", ".join(other.values()), ", ".join(got.values()) or "no ids")
        memory.clear()
        with telemetry.TRACER.start_as_current_span("outside a turn"):
            pass
        extra = [k for k in IDS if k in memory.get_finished_spans()[0].attributes]
        if extra:
            return bad("a span that starts outside a turn gets the attributes too, with nothing in them. Copy an entry only when the baggage has it.", "neither id", extra)
        r.passed("conversation_ids", f"All {len(own)} spans of the turn carry conversation check-c012 and trader T101, and so does a span of another library. Afterwards the baggage is as it "
                 "was before, also after a turn that fails.")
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
                closed = any(str(name).startswith("redaction") and isinstance(part, dict) and part.get("allow_all_keys") is not True for name, part in parts.items())
                return bad(f"attributes are missing on the spans that reach {place}. Mask the personal data, and keep every attribute."
                           + (" Without allow_all_keys: true, the redaction processor removes every attribute that is not on a list of allowed ones." if closed else ""), sorted(PROBE), sorted(probe or {}))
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
                    why = "mobile numbers still leave the lab. They come in one piece, and with a space after the fifth digit. The first digit is 6, 7, 8 or 9."
                return bad(why + f" (Seen in what goes to {place}.)", "nothing personal", [x[:4] + "..." for x in (pans + mobiles)[:4]])
            if probe["order"] != {"stringValue": PROBE["order"]}:
                return bad("your patterns mask more than they should: this text holds no PAN and no mobile number (a mobile number starts "
                           "with 6, 7, 8 or 9).", PROBE["order"], probe["order"].get("stringValue"))
            if "24****1Z1" not in json.dumps(probe["gen_ai.input.messages"]) or "24****1ZI" not in json.dumps(probe["note"]):
                return bad("of a GSTIN only the PAN should disappear, with **** in its place. The buyer's GSTIN in one of the check's own texts comes out differently.", "24****1ZI",
                           str(probe["note"].get("stringValue")).split("GSTIN ")[-1].rstrip("."))
            if "redaction.masked.count" not in probe:
                return bad("a span on which something was masked should say how many values it was: that is the processor's summary "
                           "setting.", "redaction.masked.count", "not on the span")
        masked = json.dumps([s.get("attributes") for s in outputs["traces.jsonl"] if s["name"] != "check pii"]).count("****")
        r.passed("redact_pii", f"Content capture on, and not one PAN or mobile number left the lab: {masked} PANs masked in three questions, "
                 "also inside the messages. A GSTIN now reads 24****1ZB.")
    r.task("redact_pii", check)
