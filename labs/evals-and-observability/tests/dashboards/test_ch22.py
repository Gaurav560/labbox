"""Chapter 22: span metrics from the week's traces through the learner's Collector config, quantiles from histograms, and
alert rules that pass the promtool unit tests (alerts.yml here is the tests.yml of the chapter; window.yml is one test more)."""
import json
import os
import re
import subprocess
import sys

import yaml

import r

INF = float("inf")
BOUNDS = [250.0, 500.0, 1000.0, 2000.0, 3000.0, 4000.0, 5000.0, 6000.0, 8000.0, 10000.0, 15000.0]
WEEK = {"invoke_agent": (313, 2932.6, 5630.6), "chat": (628, 1548.1, 2843.8), "execute_tool": (356, 168.6, 924.4)}


def close(a, b):
    return isinstance(a, (int, float)) and abs(a - b) < 0.11


def quantile_case(mine):
    """The histogram of the lesson's worked example."""
    b = [(1000.0, 10.0), (2000.0, 60.0), (5000.0, 95.0), (INF, 100.0)]
    for q, want, why in ((0.5, 1800.0, "Rank 50 is in the bucket from 1000 to 2000, 40 of its 50 answers in."),
                         (0.05, 500.0, "Rank 5 is in the first bucket, which starts at 0."),
                         (0.95, 5000.0, "Rank 95 is the last answer in the bucket up to 5000."),
                         (0.99, 5000.0, "Rank 99 is in the last bucket. It has no upper end, so the answer is the last finite bound.")):
        got = mine.histogram_quantile(q, b)
        if not close(got, want):
            return f"histogram_quantile({q}, ...) for the 100 answers of the worked example. {why}", want, got
    got = mine.histogram_quantile(0.5, [(1000.0, 3.0), (2000.0, 10.0), (INF, 10.0)])
    if not close(got, 1285.7):
        return "histogram_quantile(0.5, ...) for ten answers, 3 up to 1000 ms and 7 more up to 2000. Rank 5 is number 2 of those 7.", 1285.7, got
    if not r.rounded(got, 1):
        return "histogram_quantile() is right for ten made-up answers. The task asks for 1 place.", 1285.7, got


def all_labels(span: str, instance: str, **more) -> dict:
    """Every label that a real sample has."""
    return {"collector_instance_id": "c1", "gen_ai_operation_name": span.split(" ")[0], "instance": instance, "job": "ledgerline",
            "otel_scope_name": "spanmetricsconnector", "otel_scope_schema_url": "", "otel_scope_version": "", "service_name": "ledgerline",
            "span_kind": "SPAN_KIND_CLIENT" if span.startswith("chat") else "SPAN_KIND_INTERNAL", "span_name": span, "status_code": "STATUS_CODE_UNSET", **more}


def bucket_case(mine):
    """Two processes, two operations, and another metric, not in order."""
    rows = []
    for instance, counts in (("a", (10, 9, 1, 5)), ("b", (4, 4, 0, 3))):
        rows += [(mine.METRIC, all_labels("chat lab-chat", instance, le=le), float(n)) for le, n in zip(("+Inf", "10000", "250", "2000"), counts)]
        rows.append((mine.METRIC, all_labels("execute_tool lookup_rate", instance, le="250"), 7.0))
        rows.append(("traces_span_metrics_calls_total", all_labels("chat lab-chat", instance), 99.0))
    want, got = [(250.0, 1.0), (2000.0, 8.0), (10000.0, 13.0), (INF, 14.0)], mine.buckets(rows, "chat")
    if isinstance(got, (list, tuple)) and [tuple(x) for x in got] == want:
        return None
    why = "One entry for each bound, with the counts of both processes added up."
    if got and any(isinstance(x[0], str) for x in got):
        why = 'The bounds are numbers. "+Inf" is float("inf").'
    elif got and sorted(tuple(x) for x in got) == want:
        why = "The smallest bound comes first."
    elif got and tuple(got[0]) == (250.0, 15.0):
        why = "Yours holds the samples of the tools too. Only those with the operation that buckets() gets belong into this histogram."
    elif got and tuple(got[-1]) == (INF, 212.0):
        why = "Yours holds samples of another metric, traces_span_metrics_calls_total. Only those with the name in METRIC count."
    return f'buckets() for "chat", on samples of two processes, a and b. {why}', want, got


def test_span_metrics():
    def check():
        import dashboard as mine
        for case in (quantile_case, bucket_case):
            wrong = case(mine)
            if wrong:
                return r.failed("span_metrics", *wrong)
        if os.path.exists("dashboard.json"):
            os.remove("dashboard.json")
        p = subprocess.run([sys.executable, "dashboard.py"], capture_output=True, text=True, timeout=120)
        if not os.path.exists("dashboard.json"):
            return r.failed("span_metrics", "your two functions are right, but dashboard.py wrote no dashboard.json: " + r.said(p))
        got = json.load(open("dashboard.json"))
        for op, (calls, p50, p95) in WEEK.items():
            g = got.get(op) or {}
            if g.get("calls") == calls and close(g.get("p50"), p50) and close(g.get("p95"), p95):
                continue
            found = sorted({float(labels["le"]) for name, labels, _ in mine.samples(mine.collect()) if name == mine.METRIC and labels["le"] != "+Inf"})
            if found != BOUNDS:
                return r.failed("span_metrics", "the histogram in collector.yaml has other bounds than the task asks for. Each bound needs its unit, such as "
                                "250ms or 1s.", [int(x) for x in BOUNDS], found)
            return r.failed("span_metrics", f"{op}: the functions are right on small examples, but the week's numbers are not.",
                            {"calls": calls, "p50": p50, "p95": p95}, {k: g.get(k) for k in ("calls", "p50", "p95")})
        found = sorted({float(labels["le"]) for name, labels, _ in mine.samples(mine.collect()) if name == mine.METRIC and labels["le"] != "+Inf"})
        if found != BOUNDS:
            return r.failed("span_metrics", "the numbers of this week come out right, but the histogram in collector.yaml has other bounds than the task asks for.", [int(x) for x in BOUNDS], [int(x) for x in found])
        r.passed("span_metrics", "313 answers, p95 5630.6 ms from the histogram against 5605.4 exact. Tools: p50 168.6 against 10.1, "
                 "because nothing can be seen inside a first bucket of 250 ms.")
    r.task("span_metrics", check)


def explain(output):
    """The first failing test of promtool, as (sentence, expected, got)."""
    block = re.split(r"\n\s+name: ", output)[1]
    block = re.split(r"\n\s+alertname: ", block)
    name, first = block[0].strip().rstrip(","), block[1]
    alert, time = re.match(r"(\w+), time: (\w+)", first).groups()
    expected, got = first.split("got:", 1)
    wanted, fires = "Labels" in expected, "Labels" in got
    if wanted and fires:
        labels = re.search(r"Labels:\{(.*)\}", got).group(1)
        return (f'in the test "{name}" the alert fires, but with labels that do not belong to it. Add up the buckets of all processes, so that one '
                "number is left for each bound, and leave the labels of the rule as they are.", re.search(r"Labels:\{(.*)\}", expected).group(1), labels)
    why = {"slow from the start": "p95 is about 10.6 s from the start. The rule has to be true for 10 minutes before anybody is paged, and then it has to page.",
           "normal": "p95 is just under 5 s, so nobody must be paged.",
           "almost too slow": "p95 is about 7.8 s, which is still under the limit. Is it the 0.95 quantile, and is the limit 8000 ms?",
           "only a tool is slow": "Whole answers are not slow there. The rule is about the spans with the name invoke_agent ledgerline.",
           "one small process is slow": "One of two processes is slow, but it gives only 1 answer of 100, so p95 over all answers is under 5 s. Add up the processes "
                                        "for each bound first, then take the quantile.",
           "a good day, then slow": "The counters hold a whole fast day when the slow half hour starts. The rule has to look at the growth over the last 10 minutes.",
           "the pass rate falls": "It is 0.70 for three hours, which is not below 0.70, and then 0.69. The ticket has to wait until it was below for 2 hours."}[name]
    return f'in the test "{name}", {alert} is {"firing" if fires else "silent"} after {time}. {why}', "firing" if wanted else "silent", "firing" if fires else "silent"


def times() -> str:
    """The two times in the learner's rule for slow answers: how far rate() looks back, and how long the condition has to hold."""
    rules = [rule for group in yaml.safe_load(open("rules.yml"))["groups"] for rule in group["rules"]]
    rule = next((rule for rule in rules if rule.get("alert") == "LedgerlineSlowAnswers"), {})
    return (" ".join(re.findall(r"\[[^\]]+\]", str(rule.get("expr")))) or "no time in square brackets") + f", for: {rule.get('for', 'nothing')}"


def test_alert_rules():
    def check():
        p = subprocess.run(["promtool", "check", "rules", "rules.yml"], capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            return r.failed("alert_rules", "promtool cannot read rules.yml: " + (p.stdout + p.stderr).strip().splitlines()[-1].strip()[:240])
        with open("alerts_of_the_check.yml", "w") as f:
            f.write(open(os.path.join(os.path.dirname(__file__), "alerts.yml")).read())
        p = subprocess.run(["promtool", "test", "rules", "alerts_of_the_check.yml"], capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            output = p.stdout + "\n" + p.stderr
            if "\n    name: " not in output:
                return r.failed("alert_rules", "promtool test rules: " + output.strip().splitlines()[-1].strip()[:240])
            return r.failed("alert_rules", *explain(output))
        with open("window_of_the_check.yml", "w") as f:
            f.write(open(os.path.join(os.path.dirname(__file__), "window.yml")).read())
        p = subprocess.run(["promtool", "test", "rules", "window_of_the_check.yml"], capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            return r.failed("alert_rules", "both alerts pass the tests in tests.yml, but the rule for slow answers does not use the times of the task. It has to look at the last 10 minutes "
                            "(the time in the square brackets of rate()) and to hold for 10 minutes (for:).", "[10m], for: 10m", times())
        r.passed("alert_rules", "Both alerts pass their seven tests: slow answers page somebody after 10 minutes, a slow tool or one small slow process pages "
                 "nobody, and a low pass rate opens a ticket after two hours.")
    r.task("alert_rules", check)
