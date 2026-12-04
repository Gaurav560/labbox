"""Chapter 5: ids on every span (in-memory spans), and no PAN in what the learner's Collector exports."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

import r
from opentelemetry import baggage
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

PAN = re.compile(r"[A-Z]{5}[0-9]{4}[A-Z]")


def test_conversation_ids():
    def check():
        from ledgerline import telemetry
        memory = InMemorySpanExporter()
        telemetry.setup(memory)
        os.environ["LEDGERLINE_DB"] = tempfile.mktemp(suffix=".db")
        from ledgerline.agent import Ledgerline
        Ledgerline().answer("check-c012", "T101", "GST on a saree priced at Rs 1,001 a piece?")
        spans = memory.get_finished_spans()
        missing = [s.name for s in spans if s.attributes.get("gen_ai.conversation.id") != "check-c012"
                   or s.attributes.get("ledgerline.trader_id") != "T101"]
        if missing:
            return r.failed("conversation_ids", "every span of the turn needs gen_ai.conversation.id and ledgerline.trader_id: put both in "
                            "the baggage in answer(), and copy them onto each span in BaggageToAttributes.on_start.",
                            "all spans", f"missing on: {sorted(set(missing))}")
        if baggage.get_baggage("gen_ai.conversation.id") is not None:
            return r.failed("conversation_ids", "the baggage is still attached after answer() returned: detach it in a finally block, or "
                            "the next request would carry this conversation's id.")
        r.passed("conversation_ids", f"All {len(spans)} spans of the turn carry conversation check-c012 and trader T101, and the baggage "
                 "is gone once the answer is sent.")
    r.task("conversation_ids", check)


def test_redact_pii():
    def check():
        if os.path.exists("traces.jsonl"):
            os.remove("traces.jsonl")
        col = subprocess.Popen(["otelcol-labbox", "--config", "collector.yaml"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        try:
            time.sleep(2)
            if col.poll() is not None:
                return r.failed("redact_pii", "the Collector did not start with your collector.yaml: " + col.stderr.read().strip().splitlines()[-1][:200])
            subprocess.run([sys.executable, "ask_traced.py"], capture_output=True, text=True, timeout=120,
                           env={**os.environ, "LEDGERLINE_CAPTURE_CONTENT": "1"})
            for _ in range(40):
                if os.path.exists("traces.jsonl") and os.path.getsize("traces.jsonl"):
                    break
                time.sleep(0.25)
            time.sleep(1)
        finally:
            col.terminate()
            col.wait(10)
        if not os.path.exists("traces.jsonl") or not os.path.getsize("traces.jsonl"):
            return r.failed("redact_pii", "no spans reached traces.jsonl: keep the file exporter in the traces pipeline.")
        raw = open("traces.jsonl").read()
        if "gen_ai.input.messages" not in raw:
            return r.failed("redact_pii", "the messages are gone from the spans: mask the personal data, do not drop the attribute.")
        leaks = sorted(set(PAN.findall(raw)))
        if leaks:
            return r.failed("redact_pii", "PAN numbers still leave the lab: add a redaction processor with blocked_values for a PAN, "
                            "and put it in the traces pipeline.", "no PAN", f"{len(leaks)} found, like {leaks[0][:3]}...")
        masked = raw.count("****")
        r.passed("redact_pii", f"Content capture on, and not one PAN in the exported spans: {masked} values masked, like the "
                 "trader's GSTIN in every system prompt, which now reads 24****1ZB.")
    r.task("redact_pii", check)
