"""Chapter 24: Busboard 1.0 on Kubernetes. Two lists of release items, the same ones release_check.py prints:
CHART_ITEMS (the release and its guardrails, read from the cluster) and DRILL_ITEMS (break it on purpose, watch it heal).
Each item returns a short "ok" detail or raises Fail."""
import json
import time
import uuid

from common import Fail, get, http_get, items, kubectl, need, wait_rollout

HOST = {"Host": "board.varunpur.local"}
SEMVER = __import__("re").compile(r"^[0-9]+\.[0-9]+(\.[0-9]+)?$")


def _pods():
    return [p for p in items("pods") if p["status"].get("phase") == "Running" and not p["metadata"].get("deletionTimestamp")
            and p["metadata"].get("labels", {}).get("labbox.check") != "1"]


def item_chart_1_0_0():
    r = __import__("subprocess").run(["helm", "list", "-n", "busboard", "-o", "json"], capture_output=True, text=True, timeout=60)
    rel = {x["name"]: x for x in json.loads(r.stdout or "[]")}.get("busboard")
    if not rel or rel.get("status") != "deployed" or rel.get("chart") != "busboard-1.0.0":
        raise Fail("the release busboard should be deployed from chart version 1.0.0", expected="busboard-1.0.0 deployed",
                   actual=f"{(rel or {}).get('chart')} {(rel or {}).get('status')}")
    return f"release busboard, revision {rel['revision']}, chart busboard-1.0.0"


def item_resources():
    bad = [f"{p['metadata']['name']}/{c['name']}" for p in _pods() for c in p["spec"]["containers"]
           if not c.get("resources", {}).get("requests", {}).get("memory") or not c.get("resources", {}).get("limits", {}).get("memory")]
    if bad:
        raise Fail("containers without a memory request or limit", actual=bad)
    return "every running container has memory requests and limits"


def item_probes():
    c = need("deployment", "api")["spec"]["template"]["spec"]["containers"][0]
    live, ready = c.get("livenessProbe", {}), c.get("readinessProbe", {})
    if not c.get("startupProbe") or not live or not ready:
        raise Fail("the API needs startup, readiness and liveness probes")
    if live.get("httpGet", {}).get("path") == ready.get("httpGet", {}).get("path"):
        raise Fail("the API's liveness probe must not ask what readiness asks (chapter 9)")
    return "API: startup, readiness and a liveness probe that checks only the process"


def item_security():
    ns = need("namespace", "busboard", ns=None)
    if ns["metadata"].get("labels", {}).get("pod-security.kubernetes.io/enforce") != "restricted":
        raise Fail("the namespace busboard no longer enforces the restricted Pod Security level",
                   expected="pod-security.kubernetes.io/enforce=restricted", actual=ns["metadata"].get("labels", {}).get("pod-security.kubernetes.io/enforce"))
    b = get("validatingadmissionpolicybinding", "busboard-guardrails", ns=None)
    if not b or b["spec"].get("validationActions") != ["Deny"]:
        raise Fail("the guardrail policy busboard-guardrails is not active (chapter 17)")
    return "restricted Pod Security enforced, guardrails denying :latest and missing limits"


def item_images():
    bad = [c["image"] for p in _pods() for c in p["spec"]["containers"] if not SEMVER.match(c["image"].rsplit(":", 1)[-1] if ":" in c["image"] else "")
           and not c["image"].endswith("-alpine")]
    if bad:
        raise Fail("images without a version tag", actual=sorted(set(bad)))
    return "every image has a version tag"


def item_network():
    pols = items("networkpolicies")
    if not any(p["spec"].get("podSelector") in ({}, None) and set(p["spec"].get("policyTypes", [])) == {"Ingress", "Egress"}
               and not p["spec"].get("ingress") and not p["spec"].get("egress") for p in pols):
        raise Fail("no default-deny NetworkPolicy in busboard (chapter 18)")
    return f"default deny plus {len(pols) - 1} allow policies"


def item_budgets_and_hpa():
    for name, field, want in (("api", "minAvailable", 1), ("db", "maxUnavailable", 0)):
        pdb = get("pdb", name)
        if not pdb or pdb["spec"].get(field) != want:
            raise Fail(f"the PodDisruptionBudget {name} is missing or changed (chapter 19)", expected=f"{name} {field} {want}",
                       actual=(pdb or {}).get("spec", "missing"))
    if get("hpa", "api") is None:
        raise Fail("the API has no autoscaler (chapter 13)")
    return "budgets for api and db, an autoscaler for api"


def item_tokens_and_secrets():
    with_token = [p["metadata"]["name"] for p in _pods() if any(v.get("name", "").startswith("kube-api-access") for v in p["spec"].get("volumes", []))
                  and p["metadata"].get("labels", {}).get("app.kubernetes.io/component") != "operator"]
    if with_token:
        raise Fail("pods other than the operator carry an API token", actual=with_token)
    feed = need("deployment", "feed")["spec"]["template"]["spec"]
    if not any(v.get("secret", {}).get("secretName") == "feed-token" for v in feed.get("volumes", [])):
        raise Fail("the feed's token is not mounted as a file from its Secret")
    return "no API tokens except the operator's; the feed's token is a file"


def item_backup_schedule():
    cj = need("cronjob", "db-backup")
    if cj["spec"].get("suspend"):
        raise Fail("the nightly backup CronJob is suspended: no backup has run since", expected="suspend: false", actual="suspend: true")
    return f"nightly backup scheduled ({cj['spec'].get('schedule')} {cj['spec'].get('timeZone')})"


def item_front_door():
    rt = need("httproute", "board")
    conds = {c["type"]: c["status"] for c in (rt.get("status", {}).get("parents") or [{}])[0].get("conditions", [])}
    if conds.get("Accepted") != "True" or conds.get("ResolvedRefs") != "True":
        raise Fail("the route board is not accepted with its references resolved", actual=conds)
    code, body = http_get("http://127.0.0.1/api/arrivals", headers=HOST, wait=20)
    data = json.loads(body) if code == 200 else {}
    if data.get("source") != "live" or data.get("age_s", 99) > 10:
        raise Fail("the board through the Gateway is not live", expected="200, live, fresh", actual=f"{code} {body[:80]}")
    return f"board.varunpur.local live through the Gateway ({data['age_s']} s old)"


def item_monitoring():
    r = kubectl("exec", "-n", "monitoring", "deploy/prometheus", "--", "wget", "-qO-", "localhost:9090/api/v1/targets?state=active")
    targets = json.loads(r.stdout)["data"]["activeTargets"] if r.returncode == 0 else []
    up = [t for t in targets if t["labels"].get("job") == "busboard-api" and t.get("health") == "up"]
    if len(up) < 2:
        raise Fail("Prometheus does not see two API targets up", actual=len(up))
    return f"Prometheus scraping {len(up)} API pods"


def item_db_crash():
    before = kubectl("exec", "db-0", "-n", "busboard", "--", "psql", "-U", "postgres", "-tAc", "select count(*) from stops").stdout.strip()
    kubectl("delete", "pod", "db-0", "-n", "busboard", "--wait=false", check=True)
    start = time.time()
    time.sleep(5)
    for _ in range(90):
        code, body = http_get("http://127.0.0.1/api/stops", headers=HOST)
        if code == 200 and body.count('"route"') == int(before or 0):
            return f"db-0 deleted: stops back after {round(time.time() - start)} s, all {before} rows intact"
        time.sleep(1)
    raise Fail("after db-0 was deleted, /api/stops did not come back with every row within 90 s", expected=f"{before} stops", actual=f"{code} {body[:80]}")


def item_drain_refused():
    body = {"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": "db-0", "namespace": "busboard"}, "deleteOptions": {"dryRun": ["All"]}}
    r = kubectl("create", "--raw", "/api/v1/namespaces/busboard/pods/db-0/eviction", "-f", "-", stdin=json.dumps(body))
    if r.returncode == 0 or "disruption budget" not in r.stderr:
        raise Fail("an eviction of db-0 (a drain) was not refused by its budget", actual=(r.stderr or r.stdout).strip()[-150:])
    return "a drain's eviction of db-0 is refused by its budget"


def item_backup_runs():
    name = f"labbox-check-release-{uuid.uuid4().hex[:5]}"
    kubectl("create", "job", name, "-n", "busboard", "--from=cronjob/db-backup", check=True)
    try:
        for _ in range(90):
            st = (get("job", name) or {}).get("status", {})
            if st.get("succeeded"):
                logs = kubectl("logs", f"job/{name}", "-n", "busboard").stdout.strip()
                return "a backup ran now: " + logs.split()[-1] if logs else "a backup ran now"
            if st.get("failed", 0) > 2:
                break
            time.sleep(2)
        raise Fail("a backup run from db-backup did not complete", actual=st)
    finally:
        kubectl("delete", "job", name, "-n", "busboard", "--ignore-not-found", "--wait=false")


CHART_ITEMS = [("chart 1.0.0 released", item_chart_1_0_0), ("requests and limits", item_resources), ("probes", item_probes),
               ("pod security and guardrails", item_security), ("pinned images", item_images), ("network policies", item_network),
               ("budgets and autoscaling", item_budgets_and_hpa), ("tokens and secrets", item_tokens_and_secrets),
               ("backup scheduled", item_backup_schedule)]
DRILL_ITEMS = [("front door", item_front_door), ("monitoring", item_monitoring), ("database crash", item_db_crash),
               ("drain refused", item_drain_refused), ("backup runs", item_backup_runs), ("front door after the drill", item_front_door)]


def _run(items_list, what: str) -> str:
    done = []
    for label, fn in items_list:
        try:
            done.append(fn())
        except Fail as f:
            raise Fail(f"{label}: {f.message}. ({len(done)} of {len(items_list)} {what} items passed before it; "
                       "python3 release_check.py lists them all.)", f.expected, f.actual)
    return "; ".join(done)


def release_chart(here: str) -> str:
    _run(CHART_ITEMS, "release")
    return f"All {len(CHART_ITEMS)} release items pass: Busboard 1.0.0 is released with every guardrail in place."


def release_drill(here: str) -> str:
    wait_rollout("deployment", "api")
    _run(DRILL_ITEMS, "drill")
    return f"All {len(DRILL_ITEMS)} drill items pass: Busboard took a database crash and an attempted drain, and kept serving."
