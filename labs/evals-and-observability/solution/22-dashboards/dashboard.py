"""A text dashboard from span metrics: start the Collector with collector.yaml, send it the week's traces, scrape its
Prometheus endpoint, and compute calls, p50 and p95 per operation from the duration histograms, beside the exact values
from the spans themselves (chapter 4).

  python dashboard.py
"""
import json
import math
import re
import subprocess
import time
import urllib.request

TRACES = "/opt/ledgerline/traces/week_traces.jsonl"
METRIC = "traces_span_metrics_duration_milliseconds_bucket"
LINE = re.compile(r'^(\w+)\{(.*)\} (\S+)$')
LABEL = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')


def collect() -> str:
    """Run the Collector, send it every trace, and return what its Prometheus endpoint serves."""
    # The Collector serves metrics about itself too, on :8888. Switched off here: one that still runs from chapter 3 has that port.
    command = ["otelcol-labbox", "--config", "collector.yaml", "--set=service.telemetry.metrics.level=none"]
    col = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=open("collector.log", "w"))
    try:
        for _ in range(50):
            if col.poll() is not None:
                log = open("collector.log").read()
                raise SystemExit("The Collector does not start with your collector.yaml. " + " ".join(log[max(0, log.rfind("Error:")):].split()))
            try:
                urllib.request.urlopen("http://127.0.0.1:4320/", timeout=1)
            except urllib.error.HTTPError:
                break
            except OSError:
                time.sleep(0.2)
        for line in open(TRACES):
            req = urllib.request.Request("http://127.0.0.1:4320/v1/traces", data=line.encode(), headers={"Content-Type": "application/json"})
            urllib.request.urlopen(req, timeout=10).read()
        time.sleep(2.5)
        try:
            return urllib.request.urlopen("http://127.0.0.1:8889/metrics", timeout=5).read().decode()
        except OSError:
            return ""
    finally:
        col.terminate()
        col.wait()


def samples(text: str) -> list[tuple[str, dict, float]]:
    """Every sample of the text format as (metric name, labels, value)."""
    out = []
    for line in text.splitlines():
        m = LINE.match(line)
        if m:
            out.append((m.group(1), dict(LABEL.findall(m.group(2))), float(m.group(3))))
    return out


def exact(operation: str, q: float) -> float:
    """The nearest-rank percentile of the spans' own durations (chapter 4), for comparison."""
    values = []
    for line in open(TRACES):
        for rs in json.loads(line)["resourceSpans"]:
            for ss in rs["scopeSpans"]:
                for s in ss["spans"]:
                    if s["name"].split(" ")[0] == operation:
                        values.append((int(s["endTimeUnixNano"]) - int(s["startTimeUnixNano"])) / 1e6)
    values.sort()
    return round(values[max(0, math.ceil(q * len(values)) - 1)], 1)


def buckets(all_samples: list[tuple[str, dict, float]], operation: str) -> list[tuple[float, float]]:
    summed: dict[float, float] = {}
    for name, labels, value in all_samples:
        if name == METRIC and labels.get("gen_ai_operation_name") == operation:
            le = float("inf") if labels["le"] == "+Inf" else float(labels["le"])
            summed[le] = summed.get(le, 0.0) + value
    return sorted(summed.items())


def histogram_quantile(q: float, cumulative: list[tuple[float, float]]) -> float:
    rank = q * cumulative[-1][1]
    lower, below = 0.0, 0.0
    for bound, count in cumulative:
        if count >= rank:
            if math.isinf(bound):
                return round(lower, 1)
            return round(lower + (bound - lower) * (rank - below) / (count - below), 1)
        lower, below = bound, count
    return round(lower, 1)


if __name__ == "__main__":
    all_samples = samples(collect())
    if not any(name == METRIC for name, _, _ in all_samples):
        raise SystemExit("No span metrics on :8889. Is span_metrics an exporter of the traces pipeline and the receiver of a metrics pipeline, and "
                         "is its metrics_flush_interval 1s?")
    board = {}
    for op in ("invoke_agent", "chat", "execute_tool"):
        b = buckets(all_samples, op)
        if not b:
            raise SystemExit(f'buckets() returned nothing for "{op}". Is gen_ai.operation.name one of the dimensions in collector.yaml?')
        board[op] = {"calls": int(b[-1][1]), "p50": histogram_quantile(0.5, b), "p95": histogram_quantile(0.95, b),
                     "exact_p50": exact(op, 0.5), "exact_p95": exact(op, 0.95)}
    json.dump(board, open("dashboard.json", "w"), indent=1)
    print(f"{'operation':14}{'calls':>7}{'p50':>9}{'p95':>9}{'exact p50':>11}{'exact p95':>11}")
    for op, v in board.items():
        print(f"{op:14}{v['calls']:>7}{v['p50']:>9}{v['p95']:>9}{v['exact_p50']:>11}{v['exact_p95']:>11}")
