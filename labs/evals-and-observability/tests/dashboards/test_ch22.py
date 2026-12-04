"""Chapter 22: span metrics from the week's traces through the learner's Collector config, quantiles from histograms, and
alert rules that pass the promtool unit tests."""
import json
import os
import subprocess
import sys

import r


def test_span_metrics():
    def check():
        import dashboard as mine
        b = [(1000.0, 10.0), (2000.0, 60.0), (5000.0, 95.0), (float("inf"), 100.0)]
        for q, want in ((0.5, 1800.0), (0.95, 5000.0), (0.99, 5000.0), (0.05, 500.0)):
            got = mine.histogram_quantile(q, b)
            if got != want:
                return r.failed("span_metrics", f"histogram_quantile({q}) on buckets {b}: interpolate inside the bucket that reaches "
                                "the rank; in the +Inf bucket, the last finite bound.", want, got)
        if os.path.exists("dashboard.json"):
            os.remove("dashboard.json")
        p = subprocess.run([sys.executable, "dashboard.py"], capture_output=True, text=True, timeout=120)
        if not os.path.exists("dashboard.json"):
            return r.failed("span_metrics", "dashboard.py wrote no dashboard.json: " + ((p.stderr or p.stdout).strip().splitlines() or ["?"])[-1][:200])
        got = json.load(open("dashboard.json"))
        want = {"invoke_agent": (313, 2932.6, 5630.6), "chat": (628, 1548.1, 2843.8), "execute_tool": (356, 168.6, 924.4)}
        for op, (calls, p50, p95) in want.items():
            g = got.get(op) or {}
            if (g.get("calls"), g.get("p50"), g.get("p95")) != (calls, p50, p95):
                return r.failed("span_metrics", f"{op}: sum the bucket samples by le across the six service instances, then take "
                                "the quantiles.", {"calls": calls, "p50": p50, "p95": p95},
                                {k: g.get(k) for k in ("calls", "p50", "p95")})
        r.passed("span_metrics", "313 answers, p95 5630.6 ms from the histogram against 5605.4 exact. Tools: p50 168.6 against 10.1, "
                 "because a first bucket of 250 ms cannot see inside it.")
    r.task("span_metrics", check)


def test_alert_rules():
    def check():
        p = subprocess.run(["promtool", "check", "rules", "rules.yml"], capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            return r.failed("alert_rules", "promtool check rules rules.yml: " + (p.stdout + p.stderr).strip().splitlines()[-1][:200])
        p = subprocess.run(["promtool", "test", "rules", "tests.yml"], capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            out = (p.stdout + p.stderr).strip().splitlines()
            first = next((l.strip() for l in out if "alertname" in l), out[-1] if out else "?")
            return r.failed("alert_rules", "promtool test rules tests.yml failed at: " + first[:200])
        rules = open("rules.yml").read()
        if "invoke_agent ledgerline" not in rules or "sum by (le)" not in rules.replace("sum by(le)", "sum by (le)"):
            return r.failed("alert_rules", "LedgerlineSlowAnswers should take the quantile of whole answers (span_name \"invoke_agent "
                            "ledgerline\"), summed by le.")
        r.passed("alert_rules", "Both alerts pass their tests: slow answers page after 10 minutes, a tool's slowness pages nobody, "
                 "and a low pass rate opens a ticket after two hours.")
    r.task("alert_rules", check)
