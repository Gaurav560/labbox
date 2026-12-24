"""Chapter 12: API 1.2.0 rolled out with no request lost, and a bad hotfix that stalled at its deadline, rolled back."""
import json
import re
import time
import uuid

from common import Fail, get, image_exists, items, kubectl, need, probe, wait_rollout


def _redis_url(tmpl: dict) -> str:
    for e in tmpl["spec"]["containers"][0].get("env", []):
        if e.get("name") == "REDIS_URL":
            return e.get("value", "")
    return ""


def _pause(c: dict) -> int | None:
    """How long the container waits before it is told to stop: the seconds of a sleep, 0 for no hook, None for another hook."""
    hook = (c.get("lifecycle") or {}).get("preStop")
    if not hook:
        return 0
    if hook.get("sleep"):
        return hook["sleep"].get("seconds", 0)
    m = re.search(r"\bsleep\s+(\d+)", " ".join(hook.get("exec", {}).get("command", [])))
    return int(m.group(1)) if m else None


def _rollout_settings(d: dict) -> None:
    spec = d["spec"]
    if spec.get("strategy", {}).get("type", "RollingUpdate") != "RollingUpdate":
        raise Fail("The strategy of the Deployment api stops every old pod before it starts a new one. The task asks for an update that moves "
                   "one pod at a time.", expected="RollingUpdate", actual=spec["strategy"]["type"])
    ru = spec.get("strategy", {}).get("rollingUpdate", {})
    surge, down = str(ru.get("maxSurge", "25%")), str(ru.get("maxUnavailable", "25%"))
    if "%" in surge or "%" in down:
        raise Fail("The Deployment api still counts its extra and missing pods in percent (25% each when the file says nothing). That works out today, and "
                   "changes its meaning when replicas does. The task asks for plain numbers.",
                   expected="maxSurge and maxUnavailable as numbers", actual=f"maxSurge {surge}, maxUnavailable {down}")
    if surge != "1":
        raise Fail(f"During an update, {surge} extra pods may exist. One is asked for.", expected="maxSurge for one extra pod", actual=surge)
    if down != "0":
        raise Fail(f"During an update, {down} of the pods may be missing. The task asks that there are never fewer than two that serve.",
                   expected="maxUnavailable for none missing", actual=down)
    if spec.get("minReadySeconds", 0) != 5:
        raise Fail(f"A new pod counts as available after it has been ready for {spec.get('minReadySeconds', 0)} seconds. The task asks for 5.",
                   expected="5 seconds", actual=f"{spec.get('minReadySeconds', 0)} seconds")
    if spec.get("progressDeadlineSeconds", 600) != 60:
        raise Fail(f"An update without progress is called failed after {spec.get('progressDeadlineSeconds', 600)} seconds. The task asks for one minute.",
                   expected="60 seconds", actual=f"{spec.get('progressDeadlineSeconds', 600)} seconds")


def zero_downtime_update(here: str) -> str:
    d = need("deployment", "api")
    c = d["spec"]["template"]["spec"]["containers"][0]
    if c.get("image") != "busboard-api:1.2.0":
        raise Fail("The Deployment api does not run version 1.2.0 of the API. Change the image in k8s/api.yaml and apply it.",
                   expected="busboard-api:1.2.0", actual=c.get("image"))
    if not image_exists("busboard-api:1.2.0"):
        raise Fail("The image busboard-api:1.2.0 is not on this machine, so no pod can start from it. The first step of this chapter builds it.",
                   expected="busboard-api:1.2.0", actual="no such image")
    _rollout_settings(d)
    pause = _pause(c)
    if pause == 0:
        raise Fail("The container api has no pause before it stops: nothing in it says what to do first (a preStop hook).",
                   expected="a pause of 5 seconds", actual="none")
    if pause != 5:
        raise Fail("The container api has a preStop hook, but not one that waits 5 seconds.", expected="a pause of 5 seconds",
                   actual=c["lifecycle"]["preStop"])
    w = need("deployment", "web")["spec"]["template"]["spec"]["containers"][0]
    if _pause(w) != 5:
        raise Fail("The web front still stops without a pause, so an update of it loses requests. Its file k8s/web.yaml has the pause already: "
                   "apply it, together with api.yaml.", expected="a pause of 5 seconds in web, too", actual=(w.get("lifecycle") or {}).get("preStop") or "none")
    cause = d["metadata"].get("annotations", {}).get("kubernetes.io/change-cause", "")
    if "1.2" not in cause:
        raise Fail("The change-cause of the Deployment api does not mention 1.2, so `kubectl rollout history` would not say why this version exists.",
                   expected="a reason that mentions 1.2", actual=cause or "none")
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
        raise Fail("Check restarted api while asking it 5 times a second, and some requests failed. The pause "
                   "before an old pod stops is what closes that gap. `bash measure.sh` shows you the same measurement.",
                   expected="failed=0", actual=line or "no result")
    return f"Check restarted api while asking it 5 times a second: {line}. Version 1.2.0, rolled out with no request lost."


def bad_release_survived(here: str) -> str:
    d = need("deployment", "api")
    tried = [rs for rs in items("replicasets", selector="app.kubernetes.io/component=api") if "cache-v2" in _redis_url(rs["spec"]["template"])]
    if not tried:
        raise Fail("There is no trace of the bad hotfix: no ReplicaSet of api ever pointed at cache-v2. Push it as the step "
                   "\"A bad hotfix\" shows, watch it stall, then take it back.", expected="a ReplicaSet for cache-v2", actual="none")
    if any(rs["spec"].get("replicas", 0) > 0 for rs in tried):
        raise Fail("The hotfix is still there: its ReplicaSet has a pod, which will never be ready. Bring the version before it back.",
                   expected="no pod for cache-v2", actual=f"{sum(rs['spec'].get('replicas', 0) for rs in tried)} pod(s)")
    if "cache-v2" in _redis_url(d["spec"]["template"]):
        raise Fail("The Deployment api still names cache-v2 in its template. Bring the version before the hotfix back.", expected="no cache-v2",
                   actual=_redis_url(d["spec"]["template"]))
    cond = {c["type"]: c["status"] for c in d.get("status", {}).get("conditions", [])}
    if cond.get("Available") != "True" or d["spec"]["template"]["spec"]["containers"][0].get("image") != "busboard-api:1.2.0":
        raise Fail("After the rollback, api should be Available on version 1.2.0.", expected="Available, 1.2.0",
                   actual=f"{cond}, {d['spec']['template']['spec']['containers'][0].get('image')}")
    return "The bad hotfix never took the board down: it stalled at its deadline, and one undo brought 1.2.0 back."
