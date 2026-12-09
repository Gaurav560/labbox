"""Chapter 20: Prometheus scraping the API's /metrics, and Busboard's alert rules, with FeedStale proven by a drill."""
import json
import time

from common import Fail, kubectl, need, wait_rollout


def _prom(path: str) -> dict:
    r = kubectl("exec", "-n", "monitoring", "deploy/prometheus", "--", "wget", "-qO-", f"http://localhost:9090{path}")
    if r.returncode != 0:
        raise Fail("Check could not ask Prometheus (in the namespace monitoring).", actual=(r.stderr or r.stdout).strip()[-200:])
    return json.loads(r.stdout)


def prometheus_scraping(here: str) -> str:
    need("deployment", "prometheus", ns="monitoring", how="Apply k8s/monitoring.yaml and the ConfigMap prometheus-config.")
    wait_rollout("deployment", "prometheus", ns="monitoring")
    d = need("deployment", "api")
    if d["spec"]["template"]["spec"]["containers"][0].get("image") != "busboard-api:1.3.0":
        raise Fail("The API should run version 1.3.0, the one with /metrics.", expected="busboard-api:1.3.0",
                   actual=d["spec"]["template"]["spec"]["containers"][0].get("image"))
    ann = d["spec"]["template"]["metadata"].get("annotations", {})
    if ann.get("prometheus.io/scrape") != "true":
        raise Fail("The API's pods do not ask to be scraped (pod annotation prometheus.io/scrape: \"true\").", actual=ann or "none")
    for _ in range(30):
        targets = _prom("/api/v1/targets?state=active")["data"]["activeTargets"]
        api = [t for t in targets if t["labels"].get("job") == "busboard-api"]
        up = [t for t in api if t.get("health") == "up"]
        if len(up) >= 2:
            return f"Prometheus scrapes {len(up)} API pods, all up."
        time.sleep(3)
    errors = [t.get("lastError") for t in api if t.get("health") != "up"]
    raise Fail("Prometheus does not see two API pods up. If the targets exist but are down, the API's NetworkPolicy may not "
               "let Prometheus in.", expected="2 targets up", actual=f"{len(up)} up of {len(api)}; errors: {errors}")


def alert_rules(here: str) -> str:
    r = kubectl("exec", "-n", "monitoring", "deploy/prometheus", "--", "promtool", "check", "rules", "/etc/prometheus/rules.yml")
    if r.returncode != 0:
        raise Fail("promtool does not accept rules.yml as Prometheus loaded it.", actual=(r.stdout + r.stderr).strip()[-250:])
    groups = _prom("/api/v1/rules")["data"]["groups"]
    names = {rule.get("name") for g in groups for rule in g.get("rules", [])}
    if not {"BusboardApiDown", "FeedStale"} <= names:
        raise Fail("Prometheus has not loaded both alerts (did it restart after the ConfigMap changed?).",
                   expected=["BusboardApiDown", "FeedStale"], actual=sorted(names))
    kubectl("scale", "deployment/feed", "-n", "busboard", "--replicas=0", check=True)
    state = "inactive"
    try:
        for _ in range(60):
            time.sleep(3)
            alerts = _prom("/api/v1/alerts")["data"]["alerts"]
            st = [a["state"] for a in alerts if a["labels"].get("alertname") == "FeedStale"]
            if st:
                state = st[0]
                if state in ("pending", "firing"):
                    break
    finally:
        kubectl("scale", "deployment/feed", "-n", "busboard", "--replicas=1", check=True)
    if state not in ("pending", "firing"):
        raise Fail("Check stopped the feed for three minutes and FeedStale never became pending. Does its expression use "
                   "busboard_arrivals_age_seconds?", expected="pending or firing", actual=state)
    return f"Check stopped the feed: FeedStale became {state} by itself, and the feed is back."
