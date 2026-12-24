"""Chapter 20: Prometheus scraping the API's /metrics, and Busboard's alert rules, with FeedStale proven by a drill."""
import json
import subprocess
import time

from common import Fail, items, kubectl, need, wait_rollout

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


def prometheus_scraping(here: str) -> str:
    _prometheus_runs()
    d = need("deployment", "api")
    template = d["spec"]["template"]
    image = template["spec"]["containers"][0].get("image")
    if image != "busboard-api:1.3.0":
        raise Fail("The API in the cluster is not version 1.3.0, the one with /metrics. Apply this chapter's k8s/api.yaml.", expected="busboard-api:1.3.0", actual=image)
    ann = template["metadata"].get("annotations", {})
    for key, want in (("prometheus.io/scrape", "true"), ("prometheus.io/port", "8080"), ("prometheus.io/path", "/metrics")):
        if ann.get(key) == want or (key.endswith("path") and key not in ann):   # without a path Prometheus asks for /metrics by itself
            continue
        top = d["metadata"].get("annotations", {}).get(key)
        raise Fail(f"The API's pods do not carry the annotation {key} with the right value." + (
            " It stands at the Deployment itself, where Prometheus does not look: move it into the pod template, beside the labels there." if top else ""),
            expected=f'{key}: "{want}"', actual=ann.get(key, "not in the pod template"))
    api = up = []
    for _ in range(30):
        targets = _prom("/api/v1/targets?state=active")["data"]["activeTargets"]
        api = [t for t in targets if t["labels"].get("job") == "busboard-api"]
        up = [t for t in api if t.get("health") == "up"]
        if len(up) >= 2 and len(up) == len(api):
            return f"Prometheus scrapes {len(up)} API pods, all of them up."
        time.sleep(3)
    errors = sorted({(t.get("lastError") or "not scraped yet").split(": ", 1)[-1] for t in api if t.get("health") != "up"})
    ways_in = [f for p in items("networkpolicies") if p["metadata"]["name"] == "api" for r in p["spec"].get("ingress") or [] for f in r.get("from") or []]
    monitored = [f for f in ways_in if (f.get("namespaceSelector") or {}).get("matchLabels", {}).get("kubernetes.io/metadata.name") == "monitoring"]
    if api and not monitored:
        why = " No rule of the NetworkPolicy api names the namespace monitoring, so Prometheus may not come in (k8s/api-policy.yaml)."
    elif api and (monitored[0].get("podSelector") or {}).get("matchLabels") not in (None, {"app.kubernetes.io/name": "prometheus"}):
        why = " The NetworkPolicy api lets another kind of pod in from monitoring, not Prometheus: compare the label."
    else:
        why = ""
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


def _rule(name: str, seconds: int) -> None:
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


UP = 'up{job="busboard-api",instance="10.0.0.%d:8080",pod="api-%d"}'
AGE = 'busboard_arrivals_age_seconds{job="busboard-api",instance="10.0.0.%d:8080",pod="api-%d"}'


def alert_rules(here: str) -> str:
    loaded = need("configmap", "prometheus-config", ns="monitoring", how="It is made from the folder prometheus/.").get("data", {}).get("rules.yml", "")
    image = need("deployment", "prometheus", ns="monitoring")["spec"]["template"]["spec"]["containers"][0]["image"]
    r = subprocess.run(["docker", "run", "--rm", "-i", "--entrypoint", "promtool", image, "check", "rules"], input=loaded, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:            # say it at once: with such a file Prometheus does not start, and its pod only shows restarts
        said = [x.strip() for x in (r.stdout + r.stderr).splitlines() if x.strip() and "standard input" not in x and "FAILED" not in x]
        raise Fail("promtool does not accept the rules.yml that you loaded, and Prometheus does not start with it. Repair the file, then load it again (step 2).",
                   expected="SUCCESS: 2 rules found", actual="; ".join(dict.fromkeys(said))[:300])
    _prometheus_runs()
    _rule("BusboardApiDown", 60)
    _rule("FeedStale", 30)
    fine, gone = "1x20", "1x3 0x20"
    if not _unit("BusboardApiDown", {UP % (1, 1): gone, UP % (2, 2): gone}, "4m"):
        raise Fail("Check gave your rule BusboardApiDown two targets that are both down for three minutes, and it stayed silent.", expected="firing", actual="silent")
    if not _unit("BusboardApiDown", {'up{job="something-else",instance="10.0.0.9:80"}': fine}, "4m"):
        raise Fail("Check took every target of the job busboard-api away, as if the Deployment were deleted, and BusboardApiDown stayed silent. With no targets there is "
                   "nothing to add up. Which function gives 1 when a series is missing?", expected="firing", actual="silent")
    if _unit("BusboardApiDown", {UP % (1, 1): gone, UP % (2, 2): fine}, "4m"):
        raise Fail("Check gave your rule one target that is down and one that works, and BusboardApiDown fired. The API still answers then: nobody has to wake up.",
                   expected="silent while one copy answers", actual="firing")
    if not _unit("FeedStale", {AGE % (1, 1): "2x3 45x20", AGE % (2, 2): "2x3 45x20"}, "3m"):
        raise Fail("Check gave your rule arrivals that are 45 seconds old for two minutes, and FeedStale stayed silent.", expected="firing", actual="silent")
    if not _unit("FeedStale", {AGE % (1, 1): "2x3 45x20", AGE % (2, 2): "2x23"}, "3m"):
        raise Fail("Check gave your rule one API pod that reports 45 seconds and one that reports 2, and FeedStale stayed silent. The task asks for the largest age.",
                   expected="firing", actual="silent")
    if _unit("FeedStale", {AGE % (1, 1): "20x20", AGE % (2, 2): "20x20"}, "3m"):
        raise Fail("Check gave your rule arrivals that are 20 seconds old, and FeedStale fired. The limit is 30 seconds.", expected="silent", actual="firing")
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
