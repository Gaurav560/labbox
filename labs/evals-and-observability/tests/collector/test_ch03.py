"""Chapter 3: the learner's Collector configuration, run for real (otlp_sink plays Phoenix's part). Then skew.json."""
import json
import os
import subprocess
import sys

import r
from otlp_sink import PHOENIX, collector, file_spans, last_words, read_config, wait_for

SPANS, TURNS = 12, 3  # what ask_traced.py's three questions leave: 3 agent spans, 6 model calls, 3 tool calls


def test_collector_pipeline():
    def check():
        def bad(why, want=None, got=None):
            return r.failed("collector_pipeline", why, want, got)
        conf = read_config("03-collector")
        ok = subprocess.run(["otelcol-labbox", "validate", "--config", "collector.yaml"], capture_output=True, text=True)
        if ok.returncode != 0:
            why = [line.strip() for line in (ok.stderr or ok.stdout).splitlines() if line.strip()][-1:] or ["?"]
            return bad("otelcol-labbox validate rejects collector.yaml. It says: " + why[0][:240])
        http = (((conf.get("receivers") or {}).get("otlp") or {}).get("protocols") or {}).get("http") or {}
        if http.get("endpoint") not in ("127.0.0.1:4318", "localhost:4318"):
            return bad("receive OTLP over HTTP at the address where ledgerline/telemetry.py sends.", "127.0.0.1:4318", http.get("endpoint"))
        exporters = conf.get("exporters") or {}
        pipe = ((conf.get("service") or {}).get("pipelines") or {}).get("traces") or {}
        names = pipe.get("exporters") or []
        want = "debug, otlp_http/phoenix, file"
        for kind in ("debug", "file"):
            if not any(n.split("/")[0] == kind for n in names):
                return bad(f"the traces pipeline does not send to a {kind} exporter. An exporter that no pipeline names does nothing.", want, names)
        if "otlp_http/phoenix" not in names:
            why = "the traces pipeline does not name the exporter to Phoenix, so Phoenix gets nothing." if "otlp_http/phoenix" in exporters \
                else "the exporter to Phoenix is an otlp_http exporter with the name phoenix: otlp_http/phoenix."
            return bad(why, want, names)
        files = [str((exporters[n] or {}).get("path")) for n in names if n.split("/")[0] == "file"]
        if "traces.jsonl" not in [os.path.normpath(path) for path in files]:
            return bad("the file exporter writes to another file than the one the task names.", "./traces.jsonl", files[0])
        phoenix = exporters["otlp_http/phoenix"] or {}
        if str(phoenix.get("endpoint", "")).rstrip("/") != PHOENIX:
            return bad("the endpoint of otlp_http/phoenix is only the address of Phoenix; the exporter adds /v1/traces itself.",
                       PHOENIX, phoenix.get("endpoint"))
        if any(p.split("/")[0] == "batch" for p in pipe.get("processors") or []):
            return bad("this pipeline uses the batch processor. It still runs, but it is deprecated since November 2026, and the "
                       "Collector warns about it. Take it out, and let the exporter to Phoenix do the grouping, in its sending_queue.",
                       "no batch processor", pipe.get("processors"))
        queue = phoenix.get("sending_queue") or {}
        if "batch" not in queue or (queue["batch"] or {}).get("enabled") is False or queue.get("enabled") is False:
            return bad("otlp_http/phoenix sends every delivery as a request of its own. Switch batching on in its sending_queue, so "
                       "that it sends in groups.", "sending_queue with batch enabled", queue or "no sending_queue")
        with collector(conf) as (sink, process, log):
            if process.poll() is not None:
                return bad("the Collector did not start with your collector.yaml. It says: " + last_words(log))
            out = subprocess.run([sys.executable, "ask_traced.py"], capture_output=True, text=True, timeout=120)
            wait_for(lambda: len(file_spans()) >= SPANS and len(sink.spans()) >= SPANS)
            spans, sent = file_spans(), len(sink.spans())
        if not spans:
            return bad("the Collector ran and ask_traced.py sent its spans, but ./traces.jsonl stayed empty." +
                       (f" ask_traced.py did not finish: {r.said(out)}" if out.returncode else ""))
        turns = sum(1 for s in spans if s["name"] == "invoke_agent ledgerline")
        if (len(spans), turns) != (SPANS, TURNS):
            return bad("not every span of the three questions reached traces.jsonl.", f"{SPANS} spans, {TURNS} turns", f"{len(spans)} spans, {turns} turns")
        if sent != SPANS:
            return bad("not every span of the three questions was sent on to Phoenix's address.", f"{SPANS} spans", f"{sent} spans")
        r.passed("collector_pipeline", f"Your Collector received {len(spans)} spans from three questions ({turns} turns) and passed all of "
                 "them on: to the console, to traces.jsonl and to Phoenix.")
    r.task("collector_pipeline", check)


def test_version_skew():
    def check():
        if os.path.exists("skew.json"):
            os.remove("skew.json")
        out = subprocess.run([sys.executable, "compare_names.py"], capture_output=True, text=True, timeout=120)
        if not os.path.exists("skew.json"):
            if "openai_v2" in out.stderr:
                return r.failed("version_skew", "the library has a new name. Import OpenAIInstrumentor from "
                                "opentelemetry.instrumentation.genai.openai; this lab no longer has the old openai_v2 package.")
            hint = ""
            if ".instrument(" not in open("compare_names.py").read():
                hint = " Nothing in the file switches the OpenAI instrumentation on yet, so the library leaves no spans."
            elif "StopIteration" in out.stderr:
                hint = " next() found no span that fits. The instrumentation has to be on before the question is asked."
            return r.failed("version_skew", "compare_names.py wrote no skew.json: " + r.said(out) + hint)
        got = json.load(open("skew.json"))
        want = {"only_hand": [], "only_instrumentation": ["gen_ai.request.temperature", "gen_ai.response.id"],
                "metrics": ["gen_ai.client.inference.duration", "gen_ai.client.inference.operation.input_tokens",
                            "gen_ai.client.inference.operation.output_tokens", "gen_ai.client.inference.usage.input_tokens",
                            "gen_ai.client.inference.usage.output_tokens"]}
        for k, v in want.items():
            if k not in got:
                return r.failed("version_skew", f"skew.json has no \"{k}\".", v, "missing")
            if got[k] != v:
                why = "Compare the gen_ai.* attribute names of the first chat span with scope ledgerline and the first one with another scope."
                if k == "metrics":
                    why = "It should hold the name of every metric the reader collected, each name once, sorted."
                elif any(not str(n).startswith("gen_ai.") for n in got[k]):
                    why = "Only names that start with gen_ai. count here; server.address and server.port are about the connection."
                if isinstance(got[k], list) and sorted({str(n) for n in got[k]}) == v:
                    return r.failed("version_skew", f"\"{k}\" has the right names. The task asks for each name once, in sorted order.", v, got[k])
                return r.failed("version_skew", f"\"{k}\" is not what the library and your code send. {why}", v, got[k])
        r.passed("version_skew", "The library adds gen_ai.request.temperature and gen_ai.response.id, and sends five metrics under "
                 "gen_ai.client.inference, the names of the conventions since November 2026.")
    r.task("version_skew", check)
