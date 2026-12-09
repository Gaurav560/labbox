"""Chapter 12: API 1.2.0 rolled out with no request lost, and a bad hotfix that stalled at its deadline, rolled back."""
import json
import time
import uuid

from common import Fail, get, items, kubectl, need, probe, wait_rollout


def _redis_url(tmpl: dict) -> str:
    for e in tmpl["spec"]["containers"][0].get("env", []):
        if e.get("name") == "REDIS_URL":
            return e.get("value", "")
    return ""


def zero_downtime_update(here: str) -> str:
    d = need("deployment", "api")
    spec, c = d["spec"], d["spec"]["template"]["spec"]["containers"][0]
    if c.get("image") != "busboard-api:1.2.0":
        raise Fail("api should run busboard-api:1.2.0 (build it from api-1.2.0 first).", expected="busboard-api:1.2.0", actual=c.get("image"))
    ru = spec.get("strategy", {}).get("rollingUpdate", {})
    got = {"maxSurge": str(ru.get("maxSurge")), "maxUnavailable": str(ru.get("maxUnavailable")),
           "minReadySeconds": spec.get("minReadySeconds", 0), "progressDeadlineSeconds": spec.get("progressDeadlineSeconds")}
    want = {"maxSurge": "1", "maxUnavailable": "0", "minReadySeconds": 5, "progressDeadlineSeconds": 60}
    if got != want:
        raise Fail("api's rollout settings are not the ones asked for.", expected=want, actual=got)
    if not c.get("lifecycle", {}).get("preStop"):
        raise Fail("api has no preStop pause.", expected="lifecycle.preStop.sleep.seconds: 5")
    cause = d["metadata"].get("annotations", {}).get("kubernetes.io/change-cause", "")
    if "1.2" not in cause:
        raise Fail("The change-cause should say why this version (it mentions 1.2).", expected="a reason mentioning 1.2", actual=cause)
    wait_rollout("deployment", "api", timeout=180)
    code, out = probe(["wget", "-qO-", "-T", "4", "http://api/version"])
    if '"1.2.0"' not in out:
        raise Fail("The api Service does not answer as version 1.2.0 yet.", expected='{"version":"1.2.0"}', actual=out[-120:])
    name = f"labbox-check-poller-{uuid.uuid4().hex[:5]}"
    loop = ("ok=0; bad=0; for i in $(seq 150); do if wget -q -O /dev/null -T 2 http://api/health/ready; then ok=$((ok+1)); "
            "else bad=$((bad+1)); fi; sleep 0.2; done; echo ok=$ok failed=$bad")
    pod = {"apiVersion": "v1", "kind": "Pod", "metadata": {"name": name, "namespace": "busboard", "labels": {"labbox.check": "1"}},
           "spec": {"restartPolicy": "Never", "automountServiceAccountToken": False, "securityContext": {"runAsNonRoot": True, "runAsUser": 65534, "seccompProfile": {"type": "RuntimeDefault"}}, "containers": [{"securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}}, "name": "poll", "image": "busybox:1.37", "command": ["sh", "-c", loop],
                    "resources": {"requests": {"cpu": "10m", "memory": "16Mi"}, "limits": {"memory": "32Mi"}}}]}}
    kubectl("apply", "-f", "-", stdin=json.dumps(pod), check=True)
    try:
        time.sleep(3)
        kubectl("rollout", "restart", "deployment/api", "-n", "busboard", check=True)
        wait_rollout("deployment", "api", timeout=180)
        for _ in range(60):
            if (get("pod", name) or {}).get("status", {}).get("phase") in ("Succeeded", "Failed"):
                break
            time.sleep(1)
        result = kubectl("logs", name, "-n", "busboard").stdout.strip().splitlines()[-1:]
    finally:
        kubectl("delete", "pod", name, "-n", "busboard", "--ignore-not-found", "--wait=false")
    line = result[0] if result else ""
    if not line.startswith("ok=") or not line.endswith("failed=0"):
        raise Fail("Check restarted api while asking it 5 times a second, and some requests failed. minReadySeconds and "
                   "the preStop pause are what close that gap.", expected="failed=0", actual=line or "no result")
    return f"Check restarted api while asking it 5 times a second: {line}. Version 1.2.0, rolled out with no request lost."


def bad_release_survived(here: str) -> str:
    d = need("deployment", "api")
    tried = [rs for rs in items("replicasets", selector="app.kubernetes.io/component=api") if "cache-v2" in _redis_url(rs["spec"]["template"])]
    if not tried:
        raise Fail("There is no trace of the bad hotfix: no ReplicaSet of api ever pointed at cache-v2. Try it as the lesson "
                   "shows, watch it stall, then roll it back.", expected="a ReplicaSet with REDIS_URL redis://cache-v2:6379/0")
    if any(rs["spec"].get("replicas", 0) > 0 for rs in tried):
        raise Fail("The bad hotfix's ReplicaSet still has pods: it has not been rolled back.", expected="0 replicas", actual=[rs["spec"]["replicas"] for rs in tried])
    if "cache-v2" in _redis_url(d["spec"]["template"]):
        raise Fail("api still points at cache-v2. Roll back with kubectl rollout undo.", expected="no cache-v2")
    cond = {c["type"]: c["status"] for c in d.get("status", {}).get("conditions", [])}
    if cond.get("Available") != "True" or d["spec"]["template"]["spec"]["containers"][0].get("image") != "busboard-api:1.2.0":
        raise Fail("After the rollback, api should be Available on version 1.2.0.", expected="Available, 1.2.0",
                   actual=f"{cond}, {d['spec']['template']['spec']['containers'][0].get('image')}")
    return "The bad hotfix never took the board down: it stalled at its deadline, and one undo brought 1.2.0 back."
