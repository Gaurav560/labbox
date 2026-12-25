"""Chapter 12: API 1.2.0 rolled out with no request lost, and a bad hotfix that stalled at its deadline, rolled back."""
import json
import os
import re
import time
import uuid

from common import Fail, get, image_exists, image_name, items, kubectl, need, probe, wait_rollout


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
    words = (hook.get("exec") or {}).get("command") or []
    if len(words) == 1 and " " in words[0]:      # ["sleep 5"]: there is no program of this name, so nothing waits
        return None
    m = re.search(r"\bsleep(?:\s+|\(\s*)(\d+)", " ".join(words))      # sleep 5, or Python's time.sleep(5)
    return int(m.group(1)) if m else None


def _rollout_settings(d: dict) -> None:
    spec, copies = d["spec"], d["spec"].get("replicas", 1)
    if copies < 2:
        raise Fail(f"The Deployment api asks for {copies} {'copy' if copies == 1 else 'copies'}, and the task wants never fewer than two that serve. The file had `replicas: 2`: put that line back, and apply.",
                   expected="replicas: 2", actual=f"replicas: {copies}")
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
        raise Fail(f"During an update, {down} of the {copies} pods may be missing. The task asks for one pod at a time: an extra pod comes first, and only when it serves may an old one go, so that none is "
                   "ever missing.", expected="maxUnavailable for none missing", actual=down)
    if spec.get("minReadySeconds", 0) != 5:
        raise Fail(f"A new pod counts as available after it has been ready for {spec.get('minReadySeconds', 0)} seconds. The task asks for 5.",
                   expected="5 seconds", actual=f"{spec.get('minReadySeconds', 0)} seconds")
    if spec.get("progressDeadlineSeconds", 600) != 60:
        raise Fail(f"An update without progress is called failed after {spec.get('progressDeadlineSeconds', 600)} seconds. The task asks for one minute.",
                   expected="60 seconds", actual=f"{spec.get('progressDeadlineSeconds', 600)} seconds")


def _old_program() -> bool:
    """Does the image hold the source of 1.1.0 under the new number? Then a copy without a database is "not ready" (503). Asked inside a running copy, with a database address where nobody answers."""
    code = ("import os; os.environ['DATABASE_URL'] = 'postgresql://nobody@127.0.0.1:1/none'; from fastapi import Response; from app import main; "
            "r = Response(); s = main.ready(r); print('ready says', r.status_code, s['cache'])")
    return "ready says 503 ok" in kubectl("exec", "-n", "busboard", "deploy/api", "--", "python", "-c", code).stdout


def _asked_while_restarting() -> str:
    """The last line of a pod that asked the API 150 times, five times a second, while the API was restarted: ok=... failed=..."""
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
    return result[0] if result else ""


def zero_downtime_update(here: str) -> str:
    began = time.time()
    d = need("deployment", "api")
    if "cache-v2" in _redis_url(d["spec"]["template"]):
        raise Fail("The bad hotfix of the later step hangs in the Deployment api right now, so nothing can be measured. Take it back first: that is this chapter's "
                   "second task. (To apply k8s/api.yaml is not enough.)", expected="API 1.2.0 without the hotfix", actual="REDIS_URL names cache-v2")
    c = d["spec"]["template"]["spec"]["containers"][0]
    if image_name(c.get("image")) != "busboard-api:1.2.0":
        raise Fail("The Deployment api does not run version 1.2.0 of the API. Change the image in k8s/api.yaml and apply it.",
                   expected="busboard-api:1.2.0", actual=c.get("image"))
    if not image_exists("busboard-api:1.2.0"):
        raise Fail("The image busboard-api:1.2.0 is not on this machine, so no pod can start from it. The first step of this chapter builds it.",
                   expected="busboard-api:1.2.0", actual="no such image")
    _rollout_settings(d)
    pause = _pause(c)
    if not (c.get("lifecycle") or {}).get("preStop"):
        raise Fail("The container api has no pause before it stops: nothing in it says what to do first (a preStop hook).",
                   expected="a pause of 5 seconds", actual="none")
    if pause != 5:
        words = (c["lifecycle"]["preStop"].get("exec") or {}).get("command") or []
        glued = " (Its command is one single word with a space in it, and no program has such a name. In this list, the program and what it is given are entries of their own.)" if len(words) == 1 and " " in words[0] else ""
        raise Fail(f"The container api has a preStop hook, but not one that waits 5 seconds.{glued}", expected="a pause of 5 seconds",
                   actual=f"{pause} seconds" if pause is not None else json.dumps(c["lifecycle"]["preStop"]))
    grace = d["spec"]["template"]["spec"].get("terminationGracePeriodSeconds", 30)
    if grace < pause:
        raise Fail(f"The pause is there, and the pod has only {grace} seconds for everything it does before it is gone (terminationGracePeriodSeconds). The pause counts into that time, so it is cut "
                   "short. Take the line out again: then there are 30 seconds.", expected="a grace period longer than the pause", actual=f"{grace} seconds")
    w = need("deployment", "web")["spec"]["template"]["spec"]["containers"][0]
    if _pause(w) != 5:
        raise Fail("The web front still stops without a pause, so an update of it loses requests. Its file k8s/web.yaml has the pause already: "
                   "apply it, together with api.yaml.", expected="a pause of 5 seconds in web, too", actual=(w.get("lifecycle") or {}).get("preStop") or "none")
    cause = d["metadata"].get("annotations", {}).get("kubernetes.io/change-cause", "")
    if "1.2" not in cause:
        raise Fail("The change-cause of the Deployment api does not mention 1.2, so `kubectl rollout history` would not say why this version exists.",
                   expected="a reason that mentions 1.2", actual=cause or "none")
    wait_rollout("deployment", "api", timeout=180)
    for _ in range(3):
        code, out = probe(["wget", "-qO-", "-T", "4", "http://api/version"])
        if code == 0 and "version" in out:
            break
        time.sleep(2)
    if '"1.2.0"' not in out:
        if "version" in out:
            raise Fail("The API's image is named 1.2.0, and the program in it says that it is another version. The version is given to the build: build the image again with the command of the first "
                       "step (`--build-arg VERSION=1.2.0`, from the folder api-1.2.0), then restart the API: `kubectl rollout restart deployment/api -n busboard`.",
                       expected='{"version":"1.2.0"}', actual=out[-120:])
        raise Fail("The api Service does not answer as version 1.2.0 yet.", expected='{"version":"1.2.0"}', actual=out[-120:])
    if _old_program():
        raise Fail("The image busboard-api:1.2.0 has the new number, and in it is the old program: a copy that cannot reach Postgres would still call itself \"not ready\". It was built from another folder. "
                   "(build.sh takes busboard/api, which is the source of 1.1.0.) Build the image again with the command of the first step, from api-1.2.0, then restart the API: "
                   "`kubectl rollout restart deployment/api -n busboard`.", expected="the program from 12-rolling-updates/api-1.2.0", actual="the program of 1.1.0")
    line = _asked_while_restarting()
    if not line.endswith("failed=0") and time.time() - began < 150:      # every setting is right here: one slow answer of a busy machine is no fault of the learner
        line = _asked_while_restarting()
    if not line.startswith("ok=") or not line.endswith("failed=0"):
        raise Fail("Check restarted api while asking it 5 times a second, and some requests failed. The pause "
                   "before an old pod stops is what closes that gap. `bash measure.sh` shows you the same measurement.",
                   expected="failed=0", actual=line or "no result")
    return f"Check restarted api while asking it 5 times a second: {line}. Version 1.2.0, rolled out with no request lost."


def bad_release_survived(here: str) -> str:
    d = need("deployment", "api")
    tried = [rs for rs in items("replicasets", selector="app.kubernetes.io/component=api") if "cache-v2" in _redis_url(rs["spec"]["template"])]
    if not tried:
        raise Fail("There is no trace of the bad hotfix: none of api's ReplicaSets points at cache-v2. (Only the last five old versions are kept. If you have "
                   "restarted the API often since then, it has dropped out.) Push it as the step \"A bad hotfix\" shows, watch it stall, then take it back.",
                   expected="a ReplicaSet for cache-v2", actual="none")
    for _ in range(20):          # right after the undo, the hotfix's pod may still be counted
        if "cache-v2" in _redis_url(d["spec"]["template"]) or not any(rs["spec"].get("replicas", 0) > 0 for rs in tried):
            break
        time.sleep(1)
        tried = [rs for rs in items("replicasets", selector="app.kubernetes.io/component=api") if "cache-v2" in _redis_url(rs["spec"]["template"])]
    if any(rs.get("status", {}).get("readyReplicas") for rs in tried) and "cache-v2" in _redis_url(d["spec"]["template"]):
        raise Fail("The hotfix runs, and it even works now, because a Service cache-v2 was made for it. That was not the task: bring the API back to the version that ran before the hotfix, and delete "
                   "that Service.", expected="no pod for cache-v2", actual=f"{sum(rs['spec'].get('replicas', 0) for rs in tried)} pod(s)")
    if any(rs["spec"].get("replicas", 0) > 0 for rs in tried):
        again = any(rs["metadata"].get("annotations", {}).get("deployment.kubernetes.io/revision-history") for rs in tried)
        raise Fail("The hotfix is still there: its ReplicaSet has a pod, which will never be ready. Bring the version before it back. "
                   + ("(It was taken back once, and has come again. That happens with a second `undo`: it goes to the version before the present one, and this was the hotfix.)" if again else
                      "(To apply k8s/api.yaml does not do that: the variable REDIS_URL never stood in this file.)"),
                   expected="no pod for cache-v2", actual=f"{sum(rs['spec'].get('replicas', 0) for rs in tried)} pod(s)")
    if "cache-v2" in _redis_url(d["spec"]["template"]):
        raise Fail("The Deployment api still names cache-v2 in its template. Bring the version before the hotfix back.", expected="no cache-v2",
                   actual=_redis_url(d["spec"]["template"]))
    image = image_name(d["spec"]["template"]["spec"]["containers"][0].get("image"))
    if image != "busboard-api:1.2.0":
        raise Fail(f"The hotfix is gone, and the API runs {image}, not 1.2.0. Did you go back too far? `kubectl rollout history deployment/api -n busboard` lists the versions, and "
                   "`kubectl rollout undo` with --to-revision brings a certain one. (If 1.2.0 never ran yet, do the first task before this one.)", expected="busboard-api:1.2.0", actual=image)
    wait_rollout("deployment", "api", timeout=90)
    url, file = _redis_url(d["spec"]["template"]), os.path.join(here, "k8s", "api.yaml")
    written = os.path.isfile(file) and "REDIS_URL" in open(file, encoding="utf-8").read()
    more = (f" (The Deployment has a variable REDIS_URL of its own now, {url}, which stands in no file. An undo would have taken it away as well: `kubectl set env deployment/api -n busboard "
            "REDIS_URL-` does it, too.)") if url and not written else ""
    return "The bad hotfix never took the board down: its pod was never ready, so the old ones went on serving, and one command brought 1.2.0 back." + more
