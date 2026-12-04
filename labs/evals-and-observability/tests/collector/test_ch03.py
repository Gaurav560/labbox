"""Chapter 3: the learner's Collector config, run for real (Phoenix is not reachable from the check, the file exporter is
read instead), and skew.json from compare_names.py."""
import json
import os
import subprocess
import sys
import time

import r
import yaml


def test_collector_pipeline():
    def check():
        conf = yaml.safe_load(open("collector.yaml")) or {}
        ok = subprocess.run(["otelcol-labbox", "validate", "--config", "collector.yaml"], capture_output=True, text=True)
        if ok.returncode != 0:
            why = (ok.stderr or ok.stdout).strip().splitlines()[-1:] or ["?"]
            return r.failed("collector_pipeline", "otelcol-labbox validate rejects collector.yaml: " + why[0][:200])
        http = (((conf.get("receivers") or {}).get("otlp") or {}).get("protocols") or {}).get("http") or {}
        if http.get("endpoint") != "127.0.0.1:4318":
            return r.failed("collector_pipeline", "receive OTLP over HTTP on 127.0.0.1:4318, where Ledgerline sends its spans.",
                            "127.0.0.1:4318", http.get("endpoint"))
        exporters = conf.get("exporters") or {}
        phoenix = next((v for k, v in exporters.items() if k.startswith("otlp_http")), None)
        if not phoenix or phoenix.get("endpoint") != "http://phoenix:6006":
            return r.failed("collector_pipeline", "an otlp_http exporter (otlp_http/phoenix) with endpoint http://phoenix:6006: "
                            "the exporter adds /v1/traces itself.", "http://phoenix:6006", (phoenix or {}).get("endpoint"))
        pipe = (((conf.get("service") or {}).get("pipelines") or {}).get("traces") or {})
        names = pipe.get("exporters") or []
        for want in ("debug", "file"):
            if not any(n.split("/")[0] == want for n in names):
                return r.failed("collector_pipeline", f"the traces pipeline should export to {want} too.", "debug, otlp_http/phoenix, file", names)
        if os.path.exists("traces.jsonl"):
            os.remove("traces.jsonl")
        col = subprocess.Popen(["otelcol-labbox", "--config", "collector.yaml"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            time.sleep(2)
            out = subprocess.run([sys.executable, "ask_traced.py"], capture_output=True, text=True, timeout=120)
            for _ in range(40):
                if os.path.exists("traces.jsonl") and os.path.getsize("traces.jsonl") > 0:
                    break
                time.sleep(0.25)
            time.sleep(1)
        finally:
            col.terminate()
            col.wait(10)
        if not os.path.exists("traces.jsonl") or not os.path.getsize("traces.jsonl"):
            return r.failed("collector_pipeline", "the Collector ran, ask_traced.py sent its spans, but traces.jsonl stayed empty. "
                            "Is the file exporter in the traces pipeline, with the batch processor?" +
                            (f" ask_traced.py said: {out.stderr.strip().splitlines()[-1][:120]}" if out.returncode else ""))
        spans = [s for line in open("traces.jsonl") for rs in json.loads(line)["resourceSpans"]
                 for ss in rs["scopeSpans"] for s in ss["spans"]]
        turns = sum(1 for s in spans if s["name"] == "invoke_agent ledgerline")
        r.passed("collector_pipeline", f"Your Collector received {len(spans)} spans from three questions ({turns} turns) and wrote "
                 "them to traces.jsonl; in the lab the same spans go to Phoenix and the console at once.")
    r.task("collector_pipeline", check)


def test_version_skew():
    def check():
        if os.path.exists("skew.json"):
            os.remove("skew.json")
        out = subprocess.run([sys.executable, "compare_names.py"], capture_output=True, text=True, timeout=120)
        if not os.path.exists("skew.json"):
            last = (out.stderr or out.stdout).strip().splitlines()[-1:] or ["no output"]
            return r.failed("version_skew", "compare_names.py wrote no skew.json. It said: " + last[0][:200])
        got = json.load(open("skew.json"))
        want = {"only_hand": [], "only_instrumentation": ["gen_ai.request.temperature", "gen_ai.response.id"],
                "metrics": ["gen_ai.client.operation.duration", "gen_ai.client.token.usage"]}
        for k, v in want.items():
            if sorted(got.get(k, [])) != v:
                return r.failed("version_skew", f"\"{k}\" is not what the two spans show. Compare the gen_ai.* attribute names of the "
                                "first hand-made chat span (scope ledgerline) and the first one from the other scope.", v, got.get(k))
        r.passed("version_skew", "The library adds gen_ai.request.temperature and gen_ai.response.id, and its metrics still use the "
                 "names the June 2026 conventions replaced (gen_ai.client.token.usage).")
    r.task("version_skew", check)
