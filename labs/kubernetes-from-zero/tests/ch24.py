"""Chapter 24: Busboard 1.0 on Kubernetes. Two lists of items, the same ones release_check.py prints: CHART_ITEMS (the release and its
guardrails, tried out on the cluster) and DRILL_ITEMS (break it on purpose, watch it heal). An item returns a short "ok" detail or raises
Fail with what it saw. The tasks also read the learner's report of the drill."""
import json
import os
import re
import subprocess
import time
import uuid
from datetime import datetime

from common import Fail, answers, get, http_get, items, kubectl, need, wait_rollout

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
    if str(rel.get("status")).startswith("pending"):
        raise Fail("an earlier helm command was cut off in the middle, and Helm refuses every further upgrade: roll back to the last revision that was deployed, then upgrade again",
                   f"{CHART}, deployed", f"{rel['chart']}, {rel['status']}")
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


OLDER_BACKUP = ("The CronJob's pod has not all the security settings that the level restricted asks for; chapter 14's file has none. Chapter 17 wrote the newer file, "
                "with the settings: apply 17-pod-security/k8s/db-backup.yaml")


def item_backup():
    spec = need("cronjob", "db-backup")["spec"]
    if spec.get("suspend"):
        raise Fail("no backup of the database will start tonight", "a schedule that runs", "a schedule that is paused")
    ok, said = _dry({"apiVersion": "v1", "kind": "Pod", "metadata": {"name": "labbox-check-backup", "namespace": "busboard", "labels": {"labbox.check": "1"}},
                     "spec": spec["jobTemplate"]["spec"]["template"]["spec"]})
    if not ok and "PodSecurity" in said:
        raise Fail(f"a backup would start tonight, and busboard would refuse its pod. {OLDER_BACKUP}", "a pod that the level restricted takes", said.split("forbidden: ")[-1][:250])
    return f"the next backup starts by itself ({spec.get('schedule')}, {spec.get('timeZone')})"


def item_front_door():
    rt = need("httproute", "board")
    conds = {c["type"]: c["status"] for c in (rt.get("status", {}).get("parents") or [{}])[0].get("conditions", [])}
    if conds.get("Accepted") != "True" or conds.get("ResolvedRefs") != "True":
        raise Fail("the route board is not accepted, or a Service that it names is missing", "Accepted and ResolvedRefs True",
                   ", ".join(f"{k} {v}" for k, v in conds.items()) or "no conditions")
    for _ in range(20):                          # a release has perhaps just restarted the feed: the next arrivals come in some seconds
        code, body = http_get("http://127.0.0.1/api/arrivals", headers=HOST, wait=20)
        data = json.loads(body) if code == 200 and body.startswith("{") else {}
        if data.get("source") == "live" and data.get("age_s", 99) <= 10:
            return f"board.varunpur.local shows live arrivals ({data['age_s']} s old)"
        time.sleep(2)
    raise Fail("the board behind the Gateway shows no fresh arrivals", "200, live, less than 10 s old", f"{code} {body[:80]}")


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
    kubectl("wait", "--for=condition=Ready", "pod/db-0", "-n", "busboard", "--timeout=90s")      # a release has perhaps just restarted it
    before = kubectl("exec", "db-0", "-n", "busboard", "--", "psql", "-U", "postgres", "-tAc", "select count(*) from stops").stdout.strip()
    if not before.isdigit():
        raise Fail("the database does not answer, so there is nothing to try out yet", "db-0 is ready, and has the table stops",
                   kubectl("get", "pod", "db-0", "-n", "busboard", "--no-headers").stdout.strip() or "no pod db-0")
    old = need("pod", "db-0")["metadata"]["uid"]
    kubectl("delete", "pod", "db-0", "-n", "busboard", "--wait=false", check=True)
    start = time.time(); arrivals = []; code, body = 0, ""
    time.sleep(3)
    while time.time() - start < 150:
        a, _ = http_get("http://127.0.0.1/api/arrivals", headers=HOST)
        arrivals.append(a)
        try:
            code, body = http_get("http://127.0.0.1/api/stops", headers=HOST, timeout=8)
        except Fail as f:                        # no answer within 8 seconds: ask again
            code, body = 0, f.message
        if code == 200 and body.count('"route"') == int(before) and (get("pod", "db-0") or {"metadata": {"uid": old}})["metadata"]["uid"] != old:
            if set(arrivals) != {200}:
                raise Fail("while db-0 was gone, the arrivals failed too: the API should need only Redis for them", "200 each time",
                           ", ".join(str(x) for x in arrivals))
            return f"db-0 deleted: the stops were back after {round(time.time() - start)} s, all {before} of them; the arrivals never stopped"
        time.sleep(1)
    raise Fail("after db-0 was deleted, /api/stops did not come back with every stop", f"{before} stops within 150 s", f"{code} {body[:80]}")


def item_drain():
    for _ in range(30):                          # after the crash the new pod must be ready first: a budget counts ready pods
        r = _evict("db-0")
        if r.returncode != 0 and "disruption budget" in r.stderr:
            return "a drain asked for db-0, and was refused"
        if r.returncode == 0:
            break
        time.sleep(1)
    raise Fail("a drain would take db-0 away", "refused", (r.stderr or r.stdout).strip()[-150:])


def _dump_in(log: str) -> tuple[str, int | None]:
    """The dump that a backup's log names, and its size in bytes when the log says it (the script ends with `ls -l`)."""
    if lines := re.findall(r"\s(\d+)\s+\w{3}\s+\d+\s+[\d:]+\s+(/backups/\S+\.dump)(?!\S)", log):
        return lines[-1][1], int(lines[-1][0])
    names = re.findall(r"/backups/\S+\.dump(?!\S)", log)
    return names[-1] if names else "", None


def _no_pod(job: str) -> str:
    """Why the cluster makes no pod for this Job, in its own words, or nothing."""
    r = kubectl("get", "events", "-n", "busboard", "-o", "json", "--field-selector", f"involvedObject.kind=Job,involvedObject.name={job},reason=FailedCreate")
    said = [e.get("message", "") for e in json.loads(r.stdout)["items"]] if r.returncode == 0 else []
    return said[-1] if said else ""


def item_backup_runs():
    name = f"labbox-check-release-{uuid.uuid4().hex[:5]}"
    kubectl("create", "job", name, "-n", "busboard", "--from=cronjob/db-backup", check=True)
    try:
        st, end = {}, time.time() + 180
        while time.time() < end and not st.get("succeeded") and not any(c["type"] == "Failed" and c["status"] == "True" for c in st.get("conditions", [])):
            time.sleep(2)
            st = (get("job", name) or {}).get("status", {})
            if not st.get("active") and "PodSecurity" in (refused := _no_pod(name)):
                raise Fail(f"the cluster refuses the pod of a backup. {OLDER_BACKUP}", "a backup that runs", refused.split("forbidden: ")[-1][:250])
        # by label: a Job that needed a second try has two pods, and `kubectl logs job/...` would read only one of them
        log = kubectl("logs", "-n", "busboard", "-l", f"batch.kubernetes.io/job-name={name}", "--tail=-1").stdout.strip()
        wrong = next((x for x in log.splitlines() if "error" in x.lower()), "")[:200]
        if not st.get("succeeded"):
            raise Fail("a backup that was started from db-backup did not complete", "Complete",
                       wrong or (log.splitlines() or [_no_pod(name)[-250:] or "not finished, and nothing in its log"])[-1][:250])
        file, size = _dump_in(log)
        if not file:
            raise Fail("the backup's log names no .dump file", "/backups/...dump", "none")
        if size == 0:
            raise Fail("a backup ran and counts as complete, but its file is empty: pg_dump did not reach the database. The network policies refuse a new pod in its first seconds, and the "
                       "script did not wait. Write the line `until pg_isready -q; do sleep 1; done` above pg_dump in 17-pod-security/k8s/db-backup.yaml, and apply this file",
                       "a dump with something in it", "0 bytes" + (f"; {wrong}" if wrong else ""))
        return f"a backup ran, and wrote {file}"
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


# ---------- the two tasks (only Check uses what stands below) ----------
def _first_failure(done: list[tuple], total: int, how: str) -> None:
    bad = [d for d in done if not d[1]]
    if bad:
        good = len(done) - len(bad)
        raise Fail(f"{good} of {total} items pass. This one does not: {bad[0][0]}: {bad[0][2]}. {how}", bad[0][3], bad[0][4])


def release_chart(here: str) -> str:
    _first_failure(run_items(CHART_ITEMS), len(CHART_ITEMS), "python3 release_check.py, in 24-ship, lists them all, and the table in the lesson "
                   "says which chapter each belongs to.")
    inside = next((x.get("app_version") for x in _helm("list") if x["name"] == "busboard"), "")
    if inside != "1.3.0":
        raise Fail(f"All {len(CHART_ITEMS)} items pass, and one thing in Chart.yaml is not true: appVersion says {inside}. It names the API inside the chart, and that is still 1.3.0. Only "
                   "the chart itself has a new version. Put appVersion back, and upgrade the release once more.", expected="appVersion: 1.3.0", actual=f"appVersion: {inside}")
    return f"All {len(CHART_ITEMS)} release items pass: Busboard 1.0.0 is released, and every guardrail is back in place."


def _word(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _names(text: str, name: str) -> bool:
    """Does this answer give this name, alone, behind its kind (`pdb/db`), or in a few words (`the claim data-db-0`)? Another kind of name in it does not count."""
    words = re.findall(r"[a-z0-9][a-z0-9-]*", re.sub(r"\(.*?\)|\.policy\b", " ", text.lower()))
    known = {"the", "a", "called", "named", "claim", "pvc", "persistentvolumeclaim", "budget", "pdb", "poddisruptionbudget", "poddisruptionbudgets", "busboard", "in", "its", "of"}
    return name.lower() in words and all(w in known or w == name.lower() for w in words)


def _budgets_of(pod: dict) -> set[str]:
    """The PodDisruptionBudgets that cover this pod."""
    labels = pod["metadata"].get("labels", {})
    return {b["metadata"]["name"] for b in items("pdb") if (m := (b["spec"].get("selector") or {}).get("matchLabels")) and all(labels.get(k) == v for k, v in m.items())}


def _dumps() -> set[str]:
    """The files in the volume behind the claim backups, read on the node."""
    pv = get("pv", need("pvc", "backups")["spec"].get("volumeName", ""), ns=None) or {"spec": {}}
    folder = (pv["spec"].get("hostPath") or pv["spec"].get("local") or {}).get("path", "")
    return {f for f in os.listdir(folder) if f.endswith(".dump")} if os.path.isdir(folder) else set()


def _released_at() -> float:
    """When chart 1.0.0 first became a revision of the release."""
    for h in _helm("history", "busboard"):
        if h.get("chart") == CHART:
            return datetime.fromisoformat(re.sub(r"\.\d+", "", h["updated"].replace("Z", "+00:00"))).timestamp()
    raise Fail("The drill is for release 1.0.0, and the release busboard has no revision with that chart yet. Do the first task first.",
               expected=CHART, actual=(_helm("list") or [{}])[0].get("chart", "no release"))


def release_drill(here: str) -> str:
    released = _released_at()
    said = answers(os.path.join(here, "drill-report.txt"))
    empty = [k for k in ("pod_made_by", "rows_kept_by", "drain_refused_by", "backup_file") if not said.get(k)]
    if empty:
        raise Fail("The report of the drill is not complete: 24-ship/drill-report.txt has no answer yet for " + ", ".join(empty) + ". Run the drill "
                   "(python3 release_check.py --drill), then look at the cluster.", expected="four answers", actual=f"{4 - len(empty)} answers")
    who = _word(said["pod_made_by"])
    if not ("statefulset" in who or who in ("sts", "stsdb")) or re.search(r"replicaset|deployment|daemonset|kubelet|scheduler|job", who):
        raise Fail(f"pod_made_by: \"{said['pod_made_by']}\" did not make the new pod db-0. Every pod names its owner: "
                   "`kubectl get pod db-0 -n busboard -o yaml` shows it under ownerReferences.", expected="the kind of its owner", actual=said["pod_made_by"])
    wait_rollout("statefulset", "db")            # Check pressed right after a drill or a release: db-0 may be on its way
    kept = _word(said["rows_kept_by"]); claims = {c["metadata"]["name"] for c in items("pvc")}
    mine = next((v["persistentVolumeClaim"]["claimName"] for v in need("pod", "db-0")["spec"].get("volumes", []) if v.get("persistentVolumeClaim")), "")
    if not _names(said["rows_kept_by"], mine):
        more = (" That is a claim of another program." if kept in {_word(c) for c in claims} else
                " The question asks for its name." if kept in ("pvc", "persistentvolumeclaim", "claim", "volume", "persistentvolume", "pv") else "")
        raise Fail(f"rows_kept_by: \"{said['rows_kept_by']}\" is not the claim that the pod db-0 mounts.{more} `kubectl describe pod db-0 -n busboard` "
                   "lists its volumes.", expected="the name of the claim behind db-0", actual=said["rows_kept_by"])
    if not any(_names(said["drain_refused_by"], b) for b in _budgets_of(need("pod", "db-0")) or {"db"}):
        raise Fail(f"drain_refused_by: \"{said['drain_refused_by']}\" is not the budget that covers db-0. `kubectl get pdb -n busboard` lists the "
                   "budgets of Busboard; the question asks for a name.", expected="the name of a budget", actual=said["drain_refused_by"])
    name = os.path.basename(said["backup_file"].rstrip("/")); there = _dumps()
    m = re.fullmatch(r"busboard-(\d{8}-\d{6})\.dump", name)
    if not m or name not in there:
        raise Fail(f"backup_file: there is no file \"{said['backup_file']}\" in the volume of the backups. (It keeps only the newest seven, and every drill writes "
                   "one.) Run the drill again, and copy the name from its line \"backup runs\".", expected="a file that your drill wrote", actual=said["backup_file"])
    folder_time = _file_time(name)
    if folder_time and folder_time < released - 5:
        raise Fail(f"backup_file: {name} is older than your release of chart 1.0.0. Run the drill now, after the release, and write down the file that it "
                   "names.", expected="a backup from after the release", actual=name)
    wait_rollout("deployment", "api")
    done = run_items(DRILL_ITEMS, stop=True)
    _first_failure(done, len(DRILL_ITEMS), "The drill stops there. `python3 release_check.py --drill`, in 24-ship, shows the same.")
    if _newest_dump_is_empty():
        raise Fail("The backup of the drill counts as complete, but the file that it wrote is empty. pg_dump did not reach the database, and your script went on: let it stop at an error "
                   "(set -e), and wait until pg_isready says yes before it dumps.", expected="a dump with something in it", actual="0 bytes")
    return f"Your report is right, and Check ran the drill once more: all {len(DRILL_ITEMS)} items pass. Busboard lost its database and got it back."


def _newest_dump_is_empty() -> bool:
    """Does the newest dump in the claim have 0 bytes? For a script of the learner's own whose log does not say how large the file is."""
    pv = get("pv", need("pvc", "backups")["spec"].get("volumeName", ""), ns=None) or {"spec": {}}
    folder = (pv["spec"].get("hostPath") or pv["spec"].get("local") or {}).get("path", "")
    files = [os.path.join(folder, f) for f in _dumps()]
    return bool(files) and os.path.getsize(max(files, key=os.path.getmtime)) == 0


def _file_time(name: str) -> float:
    pv = get("pv", need("pvc", "backups")["spec"].get("volumeName", ""), ns=None) or {"spec": {}}
    path = os.path.join((pv["spec"].get("hostPath") or pv["spec"].get("local") or {}).get("path", ""), name)
    return os.path.getmtime(path) if os.path.isfile(path) else 0.0
