"""Chapter 19: disruption budgets that stop an eviction of the database, a clean-stop grace period, preferred
anti-affinity for the API, and the database's PriorityClass."""
import json
import os

from common import Fail, answers, get, is_ready, items, kubectl, need, pod_problem, pods_of

COMPONENT = "app.kubernetes.io/component"


def _evict_dry_run(pod: str) -> tuple[int, str]:
    body = {"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": pod, "namespace": "busboard"},
            "deleteOptions": {"dryRun": ["All"]}}
    r = kubectl("create", "--raw", f"/api/v1/namespaces/busboard/pods/{pod}/eviction", "-f", "-", stdin=json.dumps(body))
    return r.returncode, (r.stdout + r.stderr).strip()


def _selects(selector: dict, component: str) -> bool:
    """Does this selector pick the pods of this component, and only those?"""
    labels = [f"{k}={v}" for k, v in (selector or {}).get("matchLabels", {}).items()]
    labels += [f"{e['key']} in ({','.join(e.get('values', []))})" for e in (selector or {}).get("matchExpressions", []) if e.get("operator") == "In"]
    if not labels:
        return False
    return {p["metadata"].get("labels", {}).get(COMPONENT) for p in items("pods", selector=",".join(labels))} == {component}


def _budget(name: str, says: str, right) -> None:
    pdb = need("pdb", name, how="Write it in k8s/pdb.yaml and apply the file.")
    spec = pdb["spec"]
    has = {k: spec[k] for k in ("minAvailable", "maxUnavailable") if k in spec}
    if not right(spec):
        other = (" It counts the pods that may be missing: with four copies, three would have to stay. The task counts what stays."
                 if name == "api" and "maxUnavailable" in spec else "")
        raise Fail(f"The budget {name} should say: {says}.{other}", expected=says, actual=has or "neither minAvailable nor maxUnavailable")
    if not _selects(spec.get("selector", {}), name):
        raise Fail(f"The budget {name} does not protect the pods with the component {name}, or not only those: look at its selector.",
                   expected=f"selector: matchLabels: {COMPONENT}: {name}", actual=json.dumps(spec.get("selector", {})))


def disruption_budgets(here: str) -> str:
    _budget("api", "at least 1 API pod stays available", lambda s: s.get("minAvailable") == 1)
    _budget("db", "no database pod may be unavailable because of an eviction (at most 0)",
            lambda s: s.get("maxUnavailable") in (0, "0%") or s.get("minAvailable") in (1, "100%"))   # one copy: 1 says the same as "all"
    spec = need("deployment", "api")["spec"]["template"]["spec"]
    grace = spec.get("terminationGracePeriodSeconds")
    if grace != 20:
        raise Fail("The API's pods do not get 20 seconds to stop. The field stands in the pod's spec, beside `containers` (k8s/api.yaml).",
                   expected="20 seconds", actual=f"{grace} seconds" if grace is not None and grace != 30 else "30 seconds, which is what a pod gets when the file says nothing")
    if not spec["containers"][0].get("lifecycle", {}).get("preStop"):
        raise Fail("The API lost its preStop pause from chapter 12.", expected="lifecycle: preStop", actual="none")
    code, out = _evict_dry_run("db-0")
    if code == 0 or "disruption budget" not in out:
        raise Fail("Check asked for an eviction of db-0 (as a dry run), and nothing refused it.", expected="Cannot evict pod as it would violate the pod's disruption budget",
                   actual=out[-200:])
    allowed = (get("pdb", "api") or {}).get("status", {}).get("disruptionsAllowed", 0)
    if allowed < 1:
        ready = [p for p in pods_of(f"{COMPONENT}=api") if is_ready(p)]
        raise Fail("At the moment the budget of the API allows no eviction at all, because it has too few ready pods.", expected="2 ready API pods, 1 may go",
                   actual=f"{len(ready)} ready")
    return "An eviction of db-0 is refused by its budget, while the API may lose one pod at a time, each with 20 seconds to stop cleanly."


def scheduling(here: str) -> str:
    msg = answers(os.path.join(here, "answers.txt")).get("failed_scheduling", "")
    if "anti-affinity" not in msg:
        other = " What stands there is another reason of the scheduler." if "nodes are available" in msg else ""
        raise Fail("answers.txt does not quote the scheduler's reason for the hard rule yet: the last line that the first command of this task prints."
                   + other, expected="failed_scheduling: 0/1 nodes are available: ...", actual=msg or "empty")
    d = need("deployment", "api")
    spec = d["spec"]["template"]["spec"]
    aff = (spec.get("affinity") or {}).get("podAntiAffinity", {})
    if aff.get("requiredDuringSchedulingIgnoredDuringExecution"):
        raise Fail("The API still has the hard rule from the experiment. On one node its next pod can never be placed. Take it back with "
                   "`kubectl rollout undo deployment/api -n busboard`, then apply k8s/api.yaml.", expected="only a wish (preferred...)", actual="a hard rule (required...)")
    pref = aff.get("preferredDuringSchedulingIgnoredDuringExecution") or []
    if not pref:
        near = "podAffinity, which brings pods together. The word for apart is podAntiAffinity" if (spec.get("affinity") or {}).get("podAffinity") else "no wish to keep apart from other pods"
        raise Fail("The API does not ask the scheduler to keep its pods apart yet (k8s/api.yaml, the second TODO).", expected="podAntiAffinity, as a wish", actual=near)
    term = pref[0].get("podAffinityTerm", {})
    if term.get("topologyKey") != "kubernetes.io/hostname":
        raise Fail("The API's wish is about another kind of place than a node.", expected="topologyKey: kubernetes.io/hostname", actual=term.get("topologyKey"))
    if (term.get("labelSelector") or {}).get("matchLabels", {}).get(COMPONENT) != "api" and not _selects(term.get("labelSelector") or {}, "api"):
        raise Fail("The API's wish names the wrong pods: it should keep away from pods with the component api.", expected=f"{COMPONENT}: api", actual=json.dumps(term.get("labelSelector")))
    if pref[0].get("weight") != 100:
        raise Fail("The wish should have the highest weight that there is.", expected=100, actual=pref[0].get("weight"))
    pc = get("priorityclass", "busboard-critical", ns=None)
    if pc is None:
        raise Fail("The cluster has no PriorityClass busboard-critical yet. Write it in k8s/priority.yaml and apply the file.", expected="PriorityClass busboard-critical", actual="none")
    if pc.get("value") != 1000000:
        raise Fail("The PriorityClass busboard-critical has another value than the task asks for. (A class cannot be changed: delete it, then apply again.)",
                   expected=1000000, actual=pc.get("value"))
    if pc.get("globalDefault"):
        raise Fail("The PriorityClass busboard-critical is the default for the whole cluster now, so every new pod is as important as the database.",
                   expected="globalDefault: false", actual="globalDefault: true")
    if pc.get("preemptionPolicy", "PreemptLowerPriority") != "PreemptLowerPriority":
        raise Fail("The database could not make room for itself: its class does not push out pods with a lower priority.", expected="PreemptLowerPriority", actual=pc.get("preemptionPolicy"))
    pod = get("pod", "db-0") or {}
    if pod.get("spec", {}).get("priorityClassName") != "busboard-critical" or pod.get("spec", {}).get("priority") != pc.get("value"):
        want = need("statefulset", "db")["spec"]["template"]["spec"].get("priorityClassName")
        raise Fail("db-0 does not run with the priority of busboard-critical. " + ("Its StatefulSet asks for it, so wait for the new pod." if want == "busboard-critical" else
                   "Its StatefulSet does not ask for the class yet (k8s/db.yaml)."), expected=f"busboard-critical, {pc.get('value')}",
                   actual=f"{pod.get('spec', {}).get('priorityClassName', 'no class')}, {pod.get('spec', {}).get('priority')}")
    if d.get("status", {}).get("readyReplicas", 0) < 2:
        stuck = [p for p in pods_of(f"{COMPONENT}=api") if not is_ready(p)]
        raise Fail("The API does not have two ready pods" + (f": {stuck[-1]['metadata']['name']} is not ready ({pod_problem(stuck[-1])})." if stuck else "."),
                   expected="2 ready", actual=d.get("status", {}).get("readyReplicas", 0))
    if not is_ready(pod):
        raise Fail(f"db-0 has its priority, and is not ready ({pod_problem(pod)}).", expected="db-0 ready", actual="not ready")
    return "The API prefers to spread across nodes but still runs on one, and the database runs with the highest priority in busboard."
