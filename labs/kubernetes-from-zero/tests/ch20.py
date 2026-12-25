"""Chapter 20: Prometheus scraping the API's /metrics, and Busboard's alert rules, with FeedStale proven by a drill."""
import json
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

from common import Fail, get, image_name, items, kubectl, need, probe, wait_rollout

PROM = ["exec", "-n", "monitoring", "deploy/prometheus", "--"]


def _prom(path: str) -> dict:
    r = kubectl(*PROM, "wget", "-qO-", f"http://localhost:9090{path}")
    if r.returncode != 0:
        raise Fail("Check could not ask Prometheus (in the namespace monitoring).", expected="an answer", actual=(r.stderr or r.stdout).strip()[-200:])
    return json.loads(r.stdout)


def _prometheus_runs() -> None:
    need("deployment", "prometheus", ns="monitoring", how="Apply the folder k8s/ of this chapter: monitoring.yaml makes it.")
    need("configmap", "prometheus-config", ns="monitoring", how="It is made from the folder prometheus/, and Prometheus cannot start without it.")
    wait_rollout("deployment", "prometheus", ns="monitoring")


# Several tries: in its first seconds a new pod is refused even where a policy lets it in, and one refusal would prove nothing.
KNOCK = "for i in 1 2 3 4 5 6 7; do wget -q -O /dev/null -T 4 http://api.busboard.svc.cluster.local/health && exit 0; sleep 2; done; exit 1"


def _only_prometheus(kept_out: str) -> None:
    """The NetworkPolicy lets Prometheus in, and nobody else: knock as a new Prometheus, and as two pods that have no business there."""
    knocks = [("monitoring", {"app.kubernetes.io/name": "prometheus"}, ""), ("monitoring", {}, "another pod of the namespace monitoring"), ("default", {}, "a pod of the namespace default")]
    with ThreadPoolExecutor(3) as pool:
        codes = list(pool.map(lambda k: probe(["sh", "-c", KNOCK], ns=k[0], labels=k[1])[0], knocks))
    if codes[0] != 0:
        raise Fail("Prometheus still gets its numbers, but only through a connection from before your last change. Check knocked with a new pod that has the same label, from the namespace "
                   f"monitoring, and it was not let in: after its next restart Prometheus would stand outside.{kept_out}", expected="an answer for a new pod of Prometheus", actual="no answer")
    for code, (ns, _, who) in list(zip(codes, knocks))[1:]:
        if code == 0:
            raise Fail(f"Prometheus gets its numbers, and so could a stranger: {who} asked the API, and it answered. Your entry in k8s/api-policy.yaml "
                       "lets in more than Prometheus. Does it stand below `from`, beside Traefik's? And is there one dash too many? With a dash of its own, "
                       "podSelector is a second way in, and no longer a condition.", expected="no answer for " + who, actual="an answer")


def _picks(selector: dict | None, labels: dict) -> bool:
    """Does this label selector pick something with these labels? An empty one picks everything."""
    s = selector or {}
    test = {"In": lambda k, v: labels.get(k) in v, "NotIn": lambda k, v: labels.get(k) not in v, "Exists": lambda k, v: k in labels, "DoesNotExist": lambda k, v: k not in labels}
    return (all(labels.get(k) == v for k, v in (s.get("matchLabels") or {}).items())
            and all(test[e["operator"]](e["key"], e.get("values") or []) for e in s.get("matchExpressions") or []))


def _why_kept_out(api: dict) -> str:
    """What the network policies of busboard say about Prometheus, as a sentence, or nothing when they let it in."""
    spaces = {n["metadata"]["name"]: n["metadata"].get("labels", {}) for n in items("namespaces", ns=None)}
    prometheus = {"app.kubernetes.io/name": "prometheus"}
    ways = [f for p in items("networkpolicies") if _picks(p["spec"].get("podSelector"), api) for r in p["spec"].get("ingress") or [] for f in r.get("from") or [{}]]
    from_monitoring = [f for f in ways if not f or ("namespaceSelector" in f and _picks(f["namespaceSelector"], spaces.get("monitoring", {})))]
    if any(_picks(f.get("podSelector"), prometheus) for f in from_monitoring):
        return ""
    if from_monitoring:
        return " The NetworkPolicy api lets another kind of pod in from monitoring, not Prometheus: compare the label (k8s/api-policy.yaml)."
    if any("namespaceSelector" not in f and _picks(f.get("podSelector"), prometheus) for f in ways):
        return (" Your entry in k8s/api-policy.yaml has a podSelector alone, and that means pods of the namespace busboard. Prometheus lives in monitoring: the same entry has to name "
                "its namespace, too, as Traefik's does.")
    if any("namespaceSelector" in f and not any(_picks(f["namespaceSelector"], labels) for labels in spaces.values()) for f in ways):
        return (" A namespaceSelector in k8s/api-policy.yaml asks for a label that no namespace has. `kubectl get namespace monitoring --show-labels` lists what there is; "
                "Traefik's entry uses the one that every namespace gets by itself.")
    return " No rule of the NetworkPolicy api names the namespace monitoring, so Prometheus may not come in (k8s/api-policy.yaml)."


def prometheus_scraping(here: str) -> str:
    _prometheus_runs()
    d = need("deployment", "api")
    template = d["spec"]["template"]
    image = template["spec"]["containers"][0].get("image")
    if image_name(image) != "busboard-api:1.3.0":
        raise Fail("The API in the cluster is not version 1.3.0, the one with /metrics. Apply this chapter's k8s/api.yaml.", expected="busboard-api:1.3.0", actual=image)
    ann = template["metadata"].get("annotations", {})
    for key, want in (("prometheus.io/scrape", "true"), ("prometheus.io/port", "8080"), ("prometheus.io/path", "/metrics")):
        if ann.get(key) == want or (key.endswith("path") and key not in ann):   # without a path Prometheus asks for /metrics by itself
            continue
        top = d["metadata"].get("annotations", {}).get(key)
        raise Fail(f"The API's pods do not carry the annotation {key} with the right value." + (
            " It stands at the Deployment itself, where Prometheus does not look: move it into the pod template, beside the labels there." if top else ""),
            expected=f'{key}: "{want}"', actual=ann.get(key, "not in the pod template"))
    wait_rollout("deployment", "api", timeout=150)
    api = up = []
    kept_out = _why_kept_out(template["metadata"].get("labels", {}))
    for n in range(30):
        targets = _prom("/api/v1/targets?state=active")["data"]["activeTargets"]
        api = [t for t in targets if t["labels"].get("job") == "busboard-api"]
        up = [t for t in api if t.get("health") == "up"]
        if len(up) >= 2 and len(up) == len(api):
            _only_prometheus(kept_out)
            return f"Prometheus scrapes {len(up)} API pods, all of them up, and no other pod of the cluster gets in with it."
        if kept_out and api and n > 5:                     # the policies are clear, and after 20 seconds the targets agree with them
            break
        time.sleep(3)
    errors = sorted({(t.get("lastError") or "not scraped yet").split(": ", 1)[-1] for t in api if t.get("health") != "up"})
    why = kept_out if api else " It has no target at all: its ConfigMap has to hold the file prometheus.yml of this chapter (step 5)."
    raise Fail(f"Prometheus does not get the numbers of two API pods.{why}", expected="2 targets up", actual=f"{len(up)} up of {len(api)}" + (f"; {'; '.join(errors)[:200]}" if errors else ""))


def _unit(name: str, series: dict[str, str], at: str) -> bool:
    """Does this alert of the loaded rules.yml fire at this time, if Prometheus had seen these made-up series? (promtool test rules)"""
    doc = {"rule_files": ["/etc/prometheus/rules.yml"], "evaluation_interval": "15s", "tests": [{
        "interval": "15s", "input_series": [{"series": k, "values": v} for k, v in series.items()],
        "promql_expr_test": [{"expr": f'count(ALERTS{{alertname="{name}",alertstate="firing"}}) > bool 0', "eval_time": at, "exp_samples": [{"labels": "{}", "value": 1}]}]}]}
    file = "/prometheus/labbox-check-rules.yml"
    r = kubectl("exec", "-i", *PROM[1:], "sh", "-c", f"cat > {file}; TMPDIR=/prometheus promtool test rules {file} 2>&1; code=$?; rm -f {file}; exit $code", stdin=json.dumps(doc))
    if r.returncode != 0 and "got:" not in r.stdout:      # it did not come as far as an answer
        raise Fail("Check could not try your rules with promtool.", expected="a test of rules.yml", actual=(r.stdout + r.stderr).strip()[-250:])
    return r.returncode == 0


def _fired(name: str, series: dict[str, str], at: str) -> list[str]:
    """The summaries of this alert at this time, one for each time that it fires. promtool prints what it got when it was told to expect something else."""
    doc = {"rule_files": ["/etc/prometheus/rules.yml"], "evaluation_interval": "15s", "tests": [{
        "interval": "15s", "input_series": [{"series": k, "values": v} for k, v in series.items()],
        "alert_rule_test": [{"alertname": name, "eval_time": at, "exp_alerts": [{"exp_labels": {"labbox": "x"}, "exp_annotations": {"summary": "x"}}]}]}]}
    file = "/prometheus/labbox-check-rules.yml"
    r = kubectl("exec", "-i", *PROM[1:], "sh", "-c", f"cat > {file}; TMPDIR=/prometheus promtool test rules {file} 2>&1; rm -f {file}", stdin=json.dumps(doc))
    return re.findall(r"Annotations:\{(.*)\}", r.stdout.partition("got:")[2])


def _rule(name: str, seconds: int) -> str:
    """The expression of this alert, as Prometheus has loaded it. Its other parts have to be as the task says."""
    rules = [r for g in _prom("/api/v1/rules")["data"]["groups"] for r in g.get("rules", [])]
    mine = [r for r in rules if r.get("name") == name]
    if not mine:
        raise Fail(f"Prometheus knows no alert {name}. Write it in prometheus/rules.yml, update the ConfigMap, and restart Prometheus: it reads its files when it starts.",
                   expected=f"alert: {name}", actual=[r.get("name") for r in rules] or "no rules")
    r = mine[0]
    if r.get("duration") != seconds:
        raise Fail(f"{name} waits for another time than the task says before it fires.", expected=f"for: {seconds} s", actual=f"for: {int(r.get('duration', 0))} s")
    if r.get("labels", {}).get("severity") != "page":
        raise Fail(f"{name} does not have the label severity: page.", expected="severity: page", actual=r.get("labels") or "no labels")
    if not (r.get("annotations", {}).get("summary") or "").strip():
        raise Fail(f"{name} has no summary, so nobody learns what it is about.", expected="annotations: summary: a sentence", actual=r.get("annotations") or "no annotations")
    return r.get("query") or ""


UP = 'up{job="busboard-api",instance="10.0.0.%d:8080",pod="api-%d"}'
AGE = 'busboard_arrivals_age_seconds{job="busboard-api",instance="10.0.0.%d:8080",pod="api-%d"}'


def _started_before_its_rules() -> bool:
    """Was the ConfigMap changed after this Prometheus started? It reads its files only when it starts."""
    r = kubectl("get", "configmap", "prometheus-config", "-n", "monitoring", "-o", "json", "--show-managed-fields")      # without the option kubectl hides when it was changed
    if r.returncode != 0:
        return False
    cm = json.loads(r.stdout)["metadata"]
    changed = max([f.get("time") or "" for f in cm.get("managedFields") or []] + [cm["creationTimestamp"]])
    started = [c["state"]["running"]["startedAt"] for p in items("pods", "monitoring", "app.kubernetes.io/name=prometheus")
               for c in p.get("status", {}).get("containerStatuses", []) if "running" in c.get("state", {})]
    return bool(started) and max(started) < changed


def alert_rules(here: str) -> str:
    try:
        return _alert_rules()
    except Fail as f:
        if _started_before_its_rules():
            raise Fail(f"{f.message} (Prometheus has been running since before you changed its ConfigMap, so it still works with the old rules. Restart it: "
                       "step 2 has the command.)", f.expected, f.actual) from None
        raise


def _alert_rules() -> str:
    loaded = need("configmap", "prometheus-config", ns="monitoring", how="It is made from the folder prometheus/.").get("data", {}).get("rules.yml", "")
    image = need("deployment", "prometheus", ns="monitoring")["spec"]["template"]["spec"]["containers"][0]["image"]
    r = subprocess.run(["docker", "run", "--rm", "-i", "--entrypoint", "promtool", image, "check", "rules"], input=loaded, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:            # say it at once: with such a file Prometheus does not start, and its pod only shows restarts
        said = [x.strip() for x in (r.stdout + r.stderr).splitlines() if x.strip() and "standard input" not in x and "FAILED" not in x]
        raise Fail("promtool does not accept the rules.yml that you loaded, and Prometheus does not start with it. Repair the file, then load it again (step 2).",
                   expected="SUCCESS: 2 rules found", actual="; ".join(dict.fromkeys(said))[:300])
    _prometheus_runs()
    asks = _rule("BusboardApiDown", 60)
    _rule("FeedStale", 30)
    jobs = sorted(set(re.findall(r'job\s*=~?\s*"([^"]*)"', asks)))
    about = ("" if "busboard" in asks else f" Its expression asks about the job {', '.join(jobs)}, and the task is about busboard-api." if jobs else
             " Its expression names no job, so it is about every target that Prometheus has. The task is about the job busboard-api.")
    fine, gone = "1x20", "1x3 0x20"
    if not _unit("BusboardApiDown", {UP % (1, 1): gone, UP % (2, 2): gone}, "4m"):
        raise Fail(f"Check gave your rule BusboardApiDown two targets that are both down for three minutes, and it stayed silent.{about}", expected="firing", actual="silent")
    if not _unit("BusboardApiDown", {'up{job="something-else",instance="10.0.0.9:80"}': fine}, "4m"):
        raise Fail("Check took every target of the job busboard-api away, as if the Deployment were deleted, and BusboardApiDown stayed silent. With no targets there is "
                   f"nothing to add up. Which function gives 1 when a series is missing?{about}", expected="firing", actual="silent")
    if _unit("BusboardApiDown", {UP % (1, 1): gone, UP % (2, 2): fine}, "4m"):
        raise Fail(f"Check gave your rule one target that is down and one that works, and BusboardApiDown fired. The API still answers then: nobody has to wake up.{about}",
                   expected="silent while one copy answers", actual="firing")
    if not _unit("FeedStale", {AGE % (1, 1): "2x3 45x20", AGE % (2, 2): "2x3 45x20"}, "3m"):
        raise Fail("Check gave your rule arrivals that are 45 seconds old for two minutes, and FeedStale stayed silent. The limit is 30 seconds. (And is the name of the metric "
                   "right? A metric that does not exist never makes an alert.)", expected="firing", actual="silent")
    if not _unit("FeedStale", {AGE % (1, 1): "2x3 31x20", AGE % (2, 2): "2x3 31x20"}, "3m"):
        raise Fail("Check gave your rule arrivals that are 31 seconds old for two minutes, and FeedStale stayed silent. The limit is 30 seconds.", expected="firing", actual="silent")
    if not _unit("FeedStale", {AGE % (1, 1): "2x3 45x20", AGE % (2, 2): "2x23"}, "3m"):
        raise Fail("Check gave your rule one API pod that reports 45 seconds and one that reports 2, and FeedStale stayed silent. The task asks for the largest age.",
                   expected="firing", actual="silent")
    if _unit("FeedStale", {AGE % (1, 1): "29x20", AGE % (2, 2): "29x20"}, "3m"):
        raise Fail("Check gave your rule arrivals that are 29 seconds old, and FeedStale fired. The limit is 30 seconds.", expected="silent", actual="firing")
    calls = _fired("FeedStale", {AGE % (1, 1): "2x3 41x20", AGE % (2, 2): "2x3 52x20"}, "3m")
    if len(calls) != 1:
        raise Fail(f"Check gave your rule two API pods, one that reports 41 seconds and one that reports 52, and FeedStale fired {len(calls)} times, once for each pod. "
                   "The feed is one fault, and a tired person should get one call: take the largest of the ages first, and compare that with the limit.",
                   expected="1 alert", actual=f"{len(calls)} alerts")
    if "52" not in calls[0]:
        raise Fail("Check gave your rule arrivals that are 52 seconds old. FeedStale fired, and its summary does not say how old they are. The library's rule shows "
                   "how the number that was found gets into the text.", expected="a summary with 52 in it", actual=calls[0][:200])
    if not _prom("/api/v1/query?query=busboard_arrivals_age_seconds")["data"]["result"]:
        raise Fail("Your rules are right. But Prometheus gets no age from the API at the moment, so nothing could fire, and Check did not stop the feed. Finish the first "
                   "task of this chapter, then press Check again.", expected="the metric busboard_arrivals_age_seconds", actual="no such series in Prometheus")
    kubectl("scale", "deployment/feed", "-n", "busboard", "--replicas=0", check=True)
    state = "inactive"
    try:
        for _ in range(60):
            time.sleep(3)
            st = [a["state"] for a in _prom("/api/v1/alerts")["data"]["alerts"] if a["labels"].get("alertname") == "FeedStale"]
            if st:
                state = st[0]
                break
    finally:
        kubectl("scale", "deployment/feed", "-n", "busboard", "--replicas=1", check=True)
    if state not in ("pending", "firing"):
        raise Fail("Your rules are right, but Check stopped the feed for three minutes and FeedStale stayed inactive. Does Prometheus still get the API's numbers? "
                   "(The first task of this chapter.)", expected="pending or firing", actual=state)
    return f"Both rules do what they should, also when no target is left. Then Check stopped the feed: FeedStale became {state} by itself, and the feed is back."
