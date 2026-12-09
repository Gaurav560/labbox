"""Chapter 19: disruption budgets that stop an eviction of the database, a clean-stop grace period, preferred
anti-affinity for the API, and the database's PriorityClass."""
import json
import os

from common import Fail, answers, get, kubectl, need


def _evict_dry_run(pod: str) -> tuple[int, str]:
    body = {"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": pod, "namespace": "busboard"},
            "deleteOptions": {"dryRun": ["All"]}}
    r = kubectl("create", "--raw", f"/api/v1/namespaces/busboard/pods/{pod}/eviction", "-f", "-", stdin=json.dumps(body))
    return r.returncode, (r.stdout + r.stderr).strip()


def disruption_budgets(here: str) -> str:
    api = need("pdb", "api", how="Fill k8s/pdb.yaml and apply it.")
    db = need("pdb", "db", how="Fill k8s/pdb.yaml and apply it.")
    if api["spec"].get("minAvailable") != 1 or db["spec"].get("maxUnavailable") != 0:
        raise Fail("The budgets should keep at least 1 API pod, and allow 0 database pods to be evicted.",
                   expected="api minAvailable 1, db maxUnavailable 0",
                   actual=f"api minAvailable {api['spec'].get('minAvailable')}, db maxUnavailable {db['spec'].get('maxUnavailable')}")
    if db.get("status", {}).get("disruptionsAllowed") != 0 or api.get("status", {}).get("disruptionsAllowed", 0) < 1:
        raise Fail("The budgets' status is not what it should be: is each selector matching its pods?",
                   expected="db allows 0, api allows 1 or more",
                   actual=f"db {db.get('status', {}).get('disruptionsAllowed')}, api {api.get('status', {}).get('disruptionsAllowed')}")
    code, out = _evict_dry_run("db-0")
    if code == 0 or "disruption budget" not in out:
        raise Fail("A (dry-run) eviction of db-0 was not refused by its budget.", expected="Cannot evict pod ... disruption budget", actual=out[-200:])
    spec = need("deployment", "api")["spec"]["template"]["spec"]
    if spec.get("terminationGracePeriodSeconds", 30) < 20 or "terminationGracePeriodSeconds" not in spec:
        raise Fail("The API should state its stop grace period: 20 seconds.", expected=20, actual=spec.get("terminationGracePeriodSeconds", "not set (30 by default)"))
    if not spec["containers"][0].get("lifecycle", {}).get("preStop"):
        raise Fail("The API lost its preStop pause from chapter 12.", expected="lifecycle.preStop")
    return "An eviction of db-0 is refused by its budget, while the API may lose one pod at a time, each with 20 s to stop cleanly."


def scheduling(here: str) -> str:
    d = need("deployment", "api")
    aff = d["spec"]["template"]["spec"].get("affinity", {}).get("podAntiAffinity", {})
    if aff.get("requiredDuringSchedulingIgnoredDuringExecution"):
        raise Fail("The API still has required anti-affinity: on a one-node cluster, its second pod can never be placed.",
                   expected="preferred only")
    pref = aff.get("preferredDuringSchedulingIgnoredDuringExecution", [])
    if not any(t.get("podAffinityTerm", {}).get("topologyKey") == "kubernetes.io/hostname" for t in pref):
        raise Fail("The API has no preferred anti-affinity across nodes (topologyKey kubernetes.io/hostname).", expected="preferred anti-affinity")
    if d.get("status", {}).get("readyReplicas", 0) < 2:
        raise Fail("The API does not have two ready pods.", expected=2, actual=d.get("status", {}).get("readyReplicas", 0))
    pc = get("priorityclass", "busboard-critical", ns=None)
    if pc is None:
        raise Fail("There is no PriorityClass busboard-critical. Fill k8s/priority.yaml and apply it.")
    pod = get("pod", "db-0") or {}
    if pod.get("spec", {}).get("priorityClassName") != "busboard-critical" or pod.get("spec", {}).get("priority") != pc.get("value"):
        raise Fail("db-0 does not run with the priority of busboard-critical (a pod gets its priority when it is created: did "
                   "the StatefulSet roll out?).", expected=f"busboard-critical, {pc.get('value')}",
                   actual=f"{pod.get('spec', {}).get('priorityClassName')}, {pod.get('spec', {}).get('priority')}")
    msg = answers(os.path.join(here, "answers.txt")).get("failed_scheduling", "")
    if "didn't match pod anti-affinity rules" not in msg:
        raise Fail("answers.txt should quote the FailedScheduling message from the required anti-affinity experiment.",
                   expected="... didn't match pod anti-affinity rules ...", actual=msg or "empty")
    return "The API prefers to spread across nodes but still runs on one, and the database runs with the highest priority in busboard."
