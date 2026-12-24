#!/usr/bin/env python3
"""Busboard's release checklist (chapter 24). Check uses the same list.

    python3 release_check.py           nine things that a release needs, tried out on the running cluster
    python3 release_check.py --drill   the same, and then the drill: it deletes the pod db-0 and starts a backup

Run it from this folder. It needs kubectl and helm, like you do. It repairs nothing: it only says what it saw."""
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

NS = "busboard"


class Fail(Exception):
    def __init__(self, message: str, expected=None, actual=None):
        super().__init__(message)
        self.message, self.expected, self.actual = message, expected, actual


def kubectl(*args: str, timeout: int = 120, check: bool = False, stdin: str | None = None) -> subprocess.CompletedProcess:
    r = subprocess.run(["kubectl", *args], capture_output=True, text=True, timeout=timeout, input=stdin)
    if check and r.returncode != 0:
        raise Fail(f"`kubectl {' '.join(args)}` failed: {(r.stderr or r.stdout).strip()[-300:]}")
    return r


def get(kind: str, name: str, ns: str | None = NS) -> dict | None:
    """The object as JSON, or None when there is none."""
    r = kubectl("get", kind, name, *(["-n", ns] if ns else []), "-o", "json")
    return json.loads(r.stdout) if r.returncode == 0 else None


def items(kind: str, ns: str | None = NS, selector: str | None = None) -> list[dict]:
    args = ["get", kind, "-o", "json", *(["-n", ns] if ns else ["-A"]), *(["-l", selector] if selector else [])]
    r = kubectl(*args)
    return json.loads(r.stdout)["items"] if r.returncode == 0 else []


def need(kind: str, name: str, ns: str | None = NS, how: str = "") -> dict:
    obj = get(kind, name, ns)
    if obj is None:
        where = f" in namespace {ns}" if ns else ""
        raise Fail(f"There is no {kind} named {name}{where} yet. {how}".strip(), expected=f"{kind}/{name}", actual="none")
    return obj


_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_get(url: str, timeout: float = 5, wait: float = 0, headers: dict | None = None) -> tuple[int, str]:
    """GET url straight (never through the package proxy). With wait, retries until it answers or wait seconds pass."""
    deadline = time.time() + wait
    while True:
        try:
            req = urllib.request.Request(url, headers=headers or {})
            with _NO_PROXY.open(req, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", errors="replace")
        except OSError as e:
            if time.time() >= deadline:
                raise Fail(f"Nothing answered at {url} ({getattr(e, 'reason', e)}).", expected="an answer", actual="no answer")
            time.sleep(0.5)


HOST = {"Host": "board.varunpur.local"}
CHART = "busboard-1.0.0"


def _pods():
    return [p for p in items("pods") if p["status"].get("phase") == "Running" and not p["metadata"].get("deletionTimestamp")
            and p["metadata"].get("labels", {}).get("labbox.check") != "1"]


def _helm(*args: str) -> list[dict]:
    r = subprocess.run(["helm", *args, "-n", "busboard", "-o", "json"], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout or "[]") if r.returncode == 0 else []


def _evict(pod: str) -> subprocess.CompletedProcess:
    """Ask for the eviction that a drain asks for, as a dry run."""
    body = {"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": pod, "namespace": "busboard"}, "deleteOptions": {"dryRun": ["All"]}}
    return kubectl("create", "--raw", f"/api/v1/namespaces/busboard/pods/{pod}/eviction", "-f", "-", stdin=json.dumps(body))


def _dry(obj: dict) -> tuple[bool, str]:
    """Would the API server take this object? Nothing is stored."""
    r = kubectl("create", "--dry-run=server", "-f", "-", stdin=json.dumps(obj))
    return r.returncode == 0, " ".join((r.stderr or r.stdout).split())


def item_chart():
    rel = {x["name"]: x for x in _helm("list")}.get("busboard") or {}
    if rel.get("chart") != CHART or rel.get("status") != "deployed":
        raise Fail("the release busboard does not run version 1.0.0 of the chart", f"{CHART}, deployed",
                   f"{rel.get('chart', 'no release')}, {rel.get('status', 'nothing deployed')}")
    return f"release busboard, revision {rel['revision']}, chart {CHART}"


def item_resources():
    bad = [f"{p['metadata']['name']}/{c['name']}" for p in _pods() for c in p["spec"]["containers"]
           if not c.get("resources", {}).get("requests", {}).get("memory") or not c.get("resources", {}).get("limits", {}).get("memory")]
    if bad:
        raise Fail("containers run without a memory request or limit", "none", ", ".join(bad))
    return "every running container has a memory request and limit"


def item_probes():
    c = need("deployment", "api")["spec"]["template"]["spec"]["containers"][0]
    live, ready = c.get("livenessProbe", {}), c.get("readinessProbe", {})
    if not c.get("startupProbe") or not live or not ready:
        raise Fail("the API has not all three probes", "startup, readiness, liveness",
                   ", ".join(n for n in ("startup", "readiness", "liveness") if c.get(n + "Probe")) or "none")
    if live.get("httpGet", {}).get("path") == ready.get("httpGet", {}).get("path"):
        raise Fail("the API's liveness probe asks what readiness asks: an outage of Redis would restart every copy", "two different paths",
                   live.get("httpGet", {}).get("path"))
    return "startup, readiness, and a liveness probe that asks only the process"


def item_security():
    pod = {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "labbox-check-root", "namespace": "busboard", "labels": {"labbox.check": "1"}},
           "spec": {"containers": [{"name": "root", "image": "busybox:1.37", "command": ["id"],
                                    "resources": {"requests": {"cpu": "10m", "memory": "16Mi"}, "limits": {"cpu": "50m", "memory": "32Mi"}}}]}}
    ok, said = _dry(pod)
    if ok:
        raise Fail("busboard would start a pod that runs as root", "refused", "accepted (a dry run)")
    if "PodSecurity" not in said or "restricted" not in said:
        raise Fail("the pod that runs as root was refused, but not by the level restricted", "violates PodSecurity \"restricted\"", said[-200:])
    good = {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}}
    tpl = {"metadata": {"labels": {"labbox.check": "1"}},
           "spec": {"securityContext": {"runAsNonRoot": True, "runAsUser": 65534, "seccompProfile": {"type": "RuntimeDefault"}},
                    "containers": [{"name": "one", "image": "busybox:latest", "command": ["id"], "securityContext": good,
                                    "resources": {"requests": {"cpu": "10m", "memory": "16Mi"}, "limits": {"cpu": "50m", "memory": "32Mi"}}}]}}
    dep = {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": {"name": "labbox-check-latest", "namespace": "busboard"},
           "spec": {"replicas": 1, "selector": {"matchLabels": {"labbox.check": "1"}}, "template": tpl}}
    ok, _ = _dry(dep)
    if ok:
        raise Fail("busboard would take a Deployment with the image busybox:latest", "refused", "accepted (a dry run)")
    return "a pod that runs as root is refused, and so is an image tagged latest"


def item_images():
    bad = sorted({c["image"] for p in _pods() for c in p["spec"]["containers"]
                  if not re.search(r":v?\d+(\.\d+)*(-[a-z0-9.-]+)?(@sha256:\w+)?$", c["image"])})
    if bad:
        raise Fail("images run without a version in their tag", "a version", ", ".join(bad))
    return "every running image has a version in its tag"


def item_network():
    pols = items("networkpolicies")
    if not any(p["spec"].get("podSelector") in ({}, None) and set(p["spec"].get("policyTypes", [])) == {"Ingress", "Egress"}
               and not p["spec"].get("ingress") and not p["spec"].get("egress") for p in pols):
        raise Fail("no policy denies everything by default", "a default deny", f"{len(pols)} other policies")
    return f"a default deny, and {len(pols) - 1} policies that allow"


def item_budgets():
    if get("hpa", "api") is None:
        raise Fail("nothing scales the API", "an autoscaler", "none")
    if get("pdb", "api") is None:
        raise Fail("a drain could take every copy of the API at once", "a budget", "none")
    r = _evict("db-0")
    if r.returncode == 0:
        raise Fail("a drain would take the only database away right now", "refused", "allowed (a dry run)")
    if "disruption budget" not in r.stderr:
        raise Fail("a drain could not even ask for the database's pod: db-0 is not there", "refused by a budget", r.stderr.strip()[-150:])
    return "a drain cannot take the database, nor every copy of the API; the API has an autoscaler"


def item_tokens():
    with_token = [p["metadata"]["name"] for p in _pods() if any(v.get("name", "").startswith("kube-api-access") for v in p["spec"].get("volumes", []))
                  and p["metadata"].get("labels", {}).get("app.kubernetes.io/component") != "operator"]
    if with_token:
        raise Fail("pods carry an API token that they never use", "only the operator", ", ".join(with_token))
    feed = need("deployment", "feed")["spec"]["template"]["spec"]
    if not any(v.get("secret", {}).get("secretName") == "feed-token" for v in feed.get("volumes", [])):
        raise Fail("the feed does not read its token as a file from the Secret feed-token", "a mounted Secret", "none")
    return "no API token but the operator's; the feed reads its token from a file"


def item_backup():
    spec = need("cronjob", "db-backup")["spec"]
    if spec.get("suspend"):
        raise Fail("no backup of the database will start tonight", "a schedule that runs", "a schedule that is paused")
    return f"the next backup starts by itself ({spec.get('schedule')}, {spec.get('timeZone')})"


def item_front_door():
    rt = need("httproute", "board")
    conds = {c["type"]: c["status"] for c in (rt.get("status", {}).get("parents") or [{}])[0].get("conditions", [])}
    if conds.get("Accepted") != "True" or conds.get("ResolvedRefs") != "True":
        raise Fail("the route board is not accepted, or a Service that it names is missing", "Accepted and ResolvedRefs True",
                   ", ".join(f"{k} {v}" for k, v in conds.items()) or "no conditions")
    code, body = http_get("http://127.0.0.1/api/arrivals", headers=HOST, wait=20)
    data = json.loads(body) if code == 200 else {}
    if data.get("source") != "live" or data.get("age_s", 99) > 10:
        raise Fail("the board behind the Gateway shows no fresh arrivals", "200, live, less than 10 s old", f"{code} {body[:80]}")
    return f"board.varunpur.local shows live arrivals ({data['age_s']} s old)"


def item_monitoring():
    up = []
    for _ in range(20):                          # after a rollout Prometheus needs a moment to find the new pods
        r = kubectl("exec", "-n", "monitoring", "deploy/prometheus", "--", "wget", "-qO-", "localhost:9090/api/v1/targets?state=active")
        targets = json.loads(r.stdout)["data"]["activeTargets"] if r.returncode == 0 else []
        up = [t for t in targets if t["labels"].get("job") == "busboard-api" and t.get("health") == "up"]
        if len(up) >= 2:
            return f"Prometheus reads {len(up)} copies of the API"
        time.sleep(3)
    raise Fail("Prometheus does not reach two copies of the API", "2 or more, within a minute", len(up))


def item_db_crash():
    before = kubectl("exec", "db-0", "-n", "busboard", "--", "psql", "-U", "postgres", "-tAc", "select count(*) from stops").stdout.strip()
    kubectl("delete", "pod", "db-0", "-n", "busboard", "--wait=false", check=True)
    start = time.time(); arrivals = []; code, body = 0, ""
    time.sleep(3)
    while time.time() - start < 100:
        a, _ = http_get("http://127.0.0.1/api/arrivals", headers=HOST)
        arrivals.append(a)
        code, body = http_get("http://127.0.0.1/api/stops", headers=HOST, timeout=8)
        if code == 200 and body.count('"route"') == int(before or 0) and get("pod", "db-0"):
            if set(arrivals) != {200}:
                raise Fail("while db-0 was gone, the arrivals failed too: the API should need only Redis for them", "200 each time",
                           ", ".join(str(x) for x in arrivals))
            return f"db-0 deleted: the stops were back after {round(time.time() - start)} s, all {before} of them; the arrivals never stopped"
        time.sleep(1)
    raise Fail("after db-0 was deleted, /api/stops did not come back with every stop", f"{before} stops within 100 s", f"{code} {body[:80]}")


def item_drain():
    for _ in range(30):                          # after the crash the new pod must be ready first: a budget counts ready pods
        r = _evict("db-0")
        if r.returncode != 0 and "disruption budget" in r.stderr:
            return "a drain asked for db-0, and was refused"
        if r.returncode == 0:
            break
        time.sleep(1)
    raise Fail("a drain would take db-0 away", "refused", (r.stderr or r.stdout).strip()[-150:])


def item_backup_runs():
    name = f"labbox-check-release-{uuid.uuid4().hex[:5]}"
    kubectl("create", "job", name, "-n", "busboard", "--from=cronjob/db-backup", check=True)
    st = {}
    try:
        for _ in range(90):
            st = (get("job", name) or {}).get("status", {})
            if st.get("succeeded"):
                m = re.search(r"/backups/\S+\.dump", kubectl("logs", f"job/{name}", "-n", "busboard").stdout)
                if not m:
                    raise Fail("the backup's log names no .dump file", "/backups/...dump", "none")
                return f"a backup ran, and wrote {m.group(0)}"
            if st.get("failed", 0) > 2:
                break
            time.sleep(2)
        raise Fail("a backup that was started from db-backup did not complete", "Complete", json.dumps(st)[:200])
    finally:
        kubectl("delete", "job", name, "-n", "busboard", "--ignore-not-found", "--wait=false")


CHART_ITEMS = [("chart 1.0.0 released", item_chart), ("requests and limits", item_resources), ("probes", item_probes),
               ("pod security and guardrails", item_security), ("pinned images", item_images), ("network policies", item_network),
               ("budgets and autoscaling", item_budgets), ("tokens and secrets", item_tokens), ("backup scheduled", item_backup)]
DRILL_ITEMS = [("front door", item_front_door), ("monitoring", item_monitoring), ("database crash", item_db_crash),
               ("drain refused", item_drain), ("backup runs", item_backup_runs), ("front door after the drill", item_front_door)]


def run_items(items_list, stop=False) -> list[tuple]:
    """(label, passed, detail or message, expected, actual) for each item; with stop, nothing after the first failure."""
    out = []
    for label, fn in items_list:
        try:
            out.append((label, True, fn(), None, None))
        except Fail as f:
            out.append((label, False, f.message, f.expected, f.actual))
            if stop:
                break
    return out


def main() -> None:
    drill = "--drill" in sys.argv
    print("== release")
    done = show(CHART_ITEMS)
    if drill and not all(done):
        print("== drill\n  The drill waits until the release passes its list: it is about this release.")
    elif drill:
        print("== drill")
        done += show(DRILL_ITEMS)
    print(f"{sum(done)} of {len(done)} pass" + ("" if drill else "; add --drill for the drill"))
    sys.exit(0 if all(done) else 1)


def show(items_list) -> list[bool]:
    done = []
    for label, fn in items_list:
        for item, passed, what, expected, actual in run_items([(label, fn)]):
            print(f"  {'PASS' if passed else 'FAIL'}  {item}: {what}" + ("" if passed else f" (expected: {expected}; found: {actual})"), flush=True)
            done.append(passed)
    return done


if __name__ == "__main__":
    main()
