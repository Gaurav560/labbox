"""Chapter 3: the learner's Collector configuration, run for real (otlp_sink plays Phoenix's part). Then skew.json."""
import json
import os
import re
import subprocess
import sys

import r
from otlp_sink import PHOENIX, collector, file_spans, last_words, read_config, wait_for

SPANS, TURNS = 12, 3  # what ask_traced.py's three questions leave: 3 agent spans, 6 model calls, 3 tool calls


def of_type(names, kind: str) -> list[str]:
    """The names whose type is kind. What comes after a slash is the learner's own: otlp/ledgerline is an otlp receiver too."""
    return [n for n in names or [] if str(n).split("/")[0] == kind]


def hears(address) -> bool:
    """Whether a receiver at this address gets what telemetry.py sends to 127.0.0.1:4318. 0.0.0.0 and [::] mean every address of the machine."""
    host, _, port = str(address).rpartition(":")
    return port == "4318" and host in ("127.0.0.1", "localhost", "0.0.0.0", "[::]", "")


def test_collector_pipeline():
    def check():
        def bad(why, want=None, got=None):
            return r.failed("collector_pipeline", why, want, got)
        conf = read_config("03-collector")
        ok = subprocess.run(["otelcol-labbox", "validate", "--config", "collector.yaml"], capture_output=True, text=True)
        if ok.returncode != 0:
            why = [line.strip() for line in (ok.stderr or ok.stdout).splitlines() if line.strip()][-1:] or ["?"]
            return bad("otelcol-labbox validate rejects collector.yaml. It says: " + why[0][:240])
        pipelines = (conf.get("service") or {}).get("pipelines") or {}
        pipes = of_type(pipelines, "traces")
        if len(pipes) != 1:
            return bad("the task asks for one pipeline for traces. It can name all three exporters." if pipes else
                       "service.pipelines has no pipeline for traces.", "one traces pipeline", ", ".join(map(str, pipes or pipelines)) or "none")
        pipe, receivers, exporters = pipelines[pipes[0]] or {}, conf.get("receivers") or {}, conf.get("exporters") or {}
        protocols = [(receivers.get(n) or {}).get("protocols") or {} for n in of_type(pipe.get("receivers"), "otlp")]
        listens = [(x["http"] or {}).get("endpoint", "localhost:4318") for x in protocols if "http" in x]  # the Collector's own default
        if not any(map(hears, listens)):
            return bad("receive OTLP over HTTP at the address where ledgerline/telemetry.py sends.", "127.0.0.1:4318",
                       ", ".join(map(str, listens)) or ("the protocol " + ", ".join(protocols[0]) if any(protocols) else "no otlp receiver in the pipeline"))
        names = pipe.get("exporters") or []
        want = "debug, otlp_http/phoenix, file"
        for kind in ("debug", "file"):
            if not of_type(names, kind):
                return bad(f"the traces pipeline does not send to a {kind} exporter. An exporter that no pipeline names does nothing.", want, names)
        if "otlp_http/phoenix" not in names:
            why = "the traces pipeline does not name the exporter to Phoenix, so Phoenix gets nothing." if "otlp_http/phoenix" in exporters \
                else "the exporter to Phoenix is an otlp_http exporter with the name phoenix: otlp_http/phoenix."
            return bad(why, want, names)
        loud = next((v for n in of_type(names, "debug") if (v := str((exporters[n] or {}).get("verbosity", "basic")).lower()) != "basic"), None)
        if loud:
            return bad(f"the console should get one line for each delivery. With verbosity: {loud}, the debug exporter prints every span.",
                       "verbosity: basic", f"verbosity: {loud}")
        files = [str((exporters[n] or {}).get("path")) for n in of_type(names, "file")]
        if "traces.jsonl" not in [os.path.normpath(path) for path in files]:
            return bad("the file exporter writes to another file than the one the task names.", "./traces.jsonl", files[0])
        other = next(((k, v) for n in of_type(names, "file") for k, v in (exporters[n] or {}).items() if k in ("format", "compression") and str(v).lower() not in ("json", "none")), None)
        if other:
            return bad(f"with {other[0]}: {other[1]} the file exporter writes something that is not text. Later chapters read traces.jsonl as JSON, one delivery per line. That is its default, so leave the "
                       "setting out.", f"no {other[0]}", f"{other[0]}: {other[1]}")
        phoenix = exporters["otlp_http/phoenix"] or {}
        if phoenix.get("traces_endpoint") == PHOENIX + "/v1/traces":  # the whole address, in the exporter's other setting
            phoenix["endpoint"] = PHOENIX
            del phoenix["traces_endpoint"]
        address = str(phoenix.get("endpoint", "")).rstrip("/")
        if address != PHOENIX:
            why = ("the endpoint of otlp_http/phoenix is only the address of Phoenix; the exporter adds /v1/traces itself." if address.startswith(PHOENIX) else
                   "the endpoint of otlp_http/phoenix is not the address of Phoenix. It begins with http://, not https://, and Phoenix listens on port 6006.")
            return bad(why, PHOENIX, phoenix.get("endpoint"))
        if of_type(pipe.get("processors"), "batch"):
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
        wide = "" if any(str(x).startswith(("127.0.0.1", "localhost")) for x in listens) else (" One thing to know: your receiver listens on every address of the machine. Ledgerline runs on the same one, "
                                                                                               "so 127.0.0.1 is enough, and nobody else can send to it.")
        r.passed("collector_pipeline", f"Your Collector received {len(spans)} spans from three questions ({turns} turns) and passed all of "
                 f"them on: to the console, to traces.jsonl and to Phoenix.{wide}")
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
        if not all(re.search(rf"\b{word}\b", out.stdout) for word in ("tool_calls", "tool_call")):
            return r.failed("version_skew", "skew.json is right. One thing is still open: under the three lists, print the finish reasons of your span and of "
                            "the library's. They are not the same, and no comparison of names shows that.", "tool_calls by hand, tool_call from the library",
                            (out.stdout.strip().splitlines() or ["nothing printed"])[-1][:120])
        r.passed("version_skew", "The library adds gen_ai.request.temperature and gen_ai.response.id, and sends five metrics under "
                 "gen_ai.client.inference, the names of the conventions since November 2026.")
    r.task("version_skew", check)
