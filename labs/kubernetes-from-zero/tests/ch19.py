"""Chapter 19: disruption budgets that stop an eviction of the database, a clean-stop grace period, preferred
anti-affinity for the API, and the database's PriorityClass."""
import json
import math
import os
import re
import time

from common import Fail, answers, chosen, get, is_ready, items, kubectl, label_slip, need, pod_problem, pods_of, wait_rollout

COMPONENT = "app.kubernetes.io/component"
ALL = ("api", "api-canary", "web", "feed", "cache", "db", "migrate", "backup", "operator")


def _evict_dry_run(pod: str) -> tuple[int, str]:
    body = {"apiVersion": "policy/v1", "kind": "Eviction", "metadata": {"name": pod, "namespace": "busboard"},
            "deleteOptions": {"dryRun": ["All"]}}
    r = kubectl("create", "--raw", f"/api/v1/namespaces/busboard/pods/{pod}/eviction", "-f", "-", stdin=json.dumps(body))
    return r.returncode, (r.stdout + r.stderr).strip()


def _selects(selector: dict, component: str) -> bool:
    """Does this selector pick the pods of this component, and only those?"""
    return bool(selector) and [c for c in ALL if chosen(selector, {"app.kubernetes.io/part-of": "busboard", COMPONENT: c})] == [component]


def _stay(spec: dict, copies: int) -> int:
    """How many of so many copies have to stay available with this budget, as the cluster counts it (a percentage is rounded up)."""
    def number(x) -> int:
        return math.ceil(int(x[:-1]) * copies / 100) if isinstance(x, str) and x.endswith("%") else int(x)
    return number(spec["minAvailable"]) if "minAvailable" in spec else copies - number(spec.get("maxUnavailable", copies))


def _budget(name: str) -> dict:
    """The budget with this name, when it is about the right pods and has Busboard's label. A second one for the same pods makes every eviction an error."""
    pods = {"app.kubernetes.io/part-of": "busboard", COMPONENT: name}
    others = [p["metadata"]["name"] for p in items("pdb") if p["metadata"]["name"] != name and p["spec"].get("selector") and chosen(p["spec"]["selector"], pods)]
    pdb = get("pdb", name)
    if pdb is None and others and not set(others) & {"api", "db"}:
        raise Fail(f"There is a budget for the pods of {name}, but it is called {others[0]}. The task asks for the name {name}. Delete this one (`kubectl delete pdb {others[0]} -n busboard`), "
                   "correct the name in k8s/pdb.yaml, and apply the file.", expected=f"pdb/{name}", actual=f"pdb/{others[0]}")
    pdb = pdb or need("pdb", name, how="Write it in k8s/pdb.yaml and apply the file.")
    spec = pdb["spec"]
    if not _selects(spec.get("selector", {}), name):
        raise Fail(f"The budget {name} does not protect the pods with the component {name}, or not only those: look at its selector.",
                   expected=f"selector: matchLabels: {COMPONENT}: {name}", actual=json.dumps(spec.get("selector", {})))
    if others:
        raise Fail(f"Two budgets are about the pods of {name}: {name} and {others[0]}. The cluster cannot work with two: each eviction ends with an error, and so does a drain. "
                   + ("Look at the two selectors." if others[0] in ("api", "db") else f"The other one is probably left from an earlier try: `kubectl delete pdb {others[0]} -n busboard`."),
                   expected=f"one budget for the pods of {name}", actual=[name, *others])
    if slip := label_slip(pdb["metadata"].get("labels"), {"app.kubernetes.io/part-of": "busboard"}):
        raise Fail(f"The budget {name} {slip}. Everything of Busboard carries it (k8s/pdb.yaml, under metadata).", expected="app.kubernetes.io/part-of=busboard",
                   actual=pdb["metadata"].get("labels") or "no labels")
    return spec


def _says(spec: dict) -> str:
    return ", ".join(f"{k}: {spec[k]}" for k in ("minAvailable", "maxUnavailable") if k in spec) or "neither minAvailable nor maxUnavailable"


def disruption_budgets(here: str) -> str:
    api = _budget("api")
    stay = {n: _stay(api, n) for n in (2, 3, 4)}                    # the autoscaler of chapter 13 keeps two to four copies
    if min(stay.values()) < 1:
        raise Fail("The budget api should say: at least 1 API pod stays available. With yours, all of them may go at once.", expected="at least 1 stays available", actual=_says(api))
    if stay[2] > 1:
        raise Fail("With the budget api and two copies, no API pod may ever go, so a drain waits for ever. The task asks for less: at least 1 of them stays available.",
                   expected="at least 1 stays available", actual=_says(api))
    db = _budget("db")
    if _stay(db, 1) < 1:
        raise Fail("The budget db should say: no database pod may be unavailable because of an eviction (at most 0).", expected="at most 0 unavailable", actual=_says(db))
    spec = need("deployment", "api")["spec"]["template"]["spec"]
    grace = spec.get("terminationGracePeriodSeconds")
    if grace != 20:
        raise Fail("The API's pods do not get 20 seconds to stop. The field stands in the pod's spec, beside `containers` (k8s/api.yaml).",
                   expected="20 seconds", actual=f"{grace} seconds" if grace is not None and grace != 30 else "30 seconds, which is what a pod gets when the file says nothing")
    if not spec["containers"][0].get("lifecycle", {}).get("preStop"):
        raise Fail("The API lost its preStop pause from chapter 12.", expected="lifecycle: preStop", actual="none")
    wait_rollout("statefulset", "db", timeout=90)           # both may be on their way at this moment
    wait_rollout("deployment", "api", timeout=120)
    code, out = _evict_dry_run("db-0")
    if code == 0 or "disruption budget" not in out:
        raise Fail("Check asked for an eviction of db-0 (as a dry run), and nothing refused it.", expected="Cannot evict pod as it would violate the pod's disruption budget",
                   actual=out[-200:])
    for _ in range(15):                                     # the cluster counts the pods of a new budget a moment later
        allowed = (get("pdb", "api") or {}).get("status", {}).get("disruptionsAllowed", 0)
        if allowed >= 1:
            break
        time.sleep(2)
    if allowed < 1:
        ready = [p for p in pods_of(f"{COMPONENT}=api") if is_ready(p)]
        raise Fail("At the moment the budget of the API allows no eviction at all, because it has too few ready pods.", expected="2 ready API pods, 1 may go",
                   actual=f"{len(ready)} ready")
    pod = next((p["metadata"]["name"] for p in pods_of(f"{COMPONENT}=api") if is_ready(p)), "")
    code, out = _evict_dry_run(pod)
    if code != 0:
        raise Fail(f"Check asked for an eviction of the API's pod {pod} (as a dry run). One of two may go, and it was refused.", expected="Success", actual=out[-200:])
    more = (f" (One thing to know: {_says(api)} keeps {stay[4]} of four copies, more than the one that the task asks for. minAvailable: 1 says exactly that.)" if stay[4] > 1 else "")
    return "An eviction of db-0 is refused by its budget, while the API may lose one pod at a time, each with 20 seconds to stop cleanly." + more


def scheduling(here: str) -> str:
    msg = answers(os.path.join(here, "answers.txt")).get("failed_scheduling", "")
    if "anti-affinity" not in msg or not re.search(r"\d+/\d+ nodes are available", msg):
        other = (" What stands there is another reason of the scheduler." if "nodes are available" in msg else
                 " Copy the line as it is: you will meet these words again." if len(msg) > 15 else "")
        raise Fail("answers.txt does not quote the scheduler's reason for the hard rule yet: the last line that the first command of this task prints."
                   + other, expected="failed_scheduling: 0/1 nodes are available: ...", actual=msg or "empty")
    d = need("deployment", "api")
    spec = d["spec"]["template"]["spec"]
    aff = (spec.get("affinity") or {}).get("podAntiAffinity", {})
    file = os.path.join(here, "k8s", "api.yaml")
    if aff.get("requiredDuringSchedulingIgnoredDuringExecution"):
        if os.path.isfile(file) and any(re.match(r"\s*requiredDuringScheduling", x) for x in open(file, encoding="utf-8")):
            raise Fail("Your k8s/api.yaml asks for the hard rule, the one of the experiment. On one node the next API pod can never be placed. Write it as a wish: "
                       "the library's website has the shape, with a weight around the same term. Then apply the file.",
                       expected="only a wish (preferred...)", actual="a hard rule (required...)")
        raise Fail("The API still has the hard rule from the experiment. On one node its next pod can never be placed. Take it back with "
                   "`kubectl rollout undo deployment/api -n busboard`, then apply k8s/api.yaml.", expected="only a wish (preferred...)", actual="a hard rule (required...)")
    pref = aff.get("preferredDuringSchedulingIgnoredDuringExecution") or []
    if not pref:
        near = "podAffinity, which brings pods together. The word for apart is podAntiAffinity" if (spec.get("affinity") or {}).get("podAffinity") else "no wish to keep apart from other pods"
        raise Fail("The API does not ask the scheduler to keep its pods apart yet (k8s/api.yaml, the second TODO).", expected="podAntiAffinity, as a wish", actual=near)
    wish = next((w for w in pref if w.get("podAffinityTerm", {}).get("topologyKey") == "kubernetes.io/hostname"), pref[0])      # more wishes beside it do no harm
    term = wish.get("podAffinityTerm", {})
    if term.get("topologyKey") != "kubernetes.io/hostname":
        raise Fail("The API's wish is about another kind of place than a node.", expected="topologyKey: kubernetes.io/hostname", actual=term.get("topologyKey"))
    if not _selects(term.get("labelSelector") or {}, "api"):
        raise Fail("The API's wish names the wrong pods: it should keep away from pods with the component api.", expected=f"{COMPONENT}: api", actual=json.dumps(term.get("labelSelector")))
    if wish.get("weight") != 100:
        raise Fail("The wish should have the highest weight that there is.", expected=100, actual=wish.get("weight"))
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
    if need("statefulset", "db")["spec"]["template"]["spec"].get("priorityClassName") == "busboard-critical":
        wait_rollout("statefulset", "db", timeout=90)       # the new pod is on its way: that is no fault
    pod = get("pod", "db-0") or {}
    if pod.get("spec", {}).get("priorityClassName") != "busboard-critical" or pod.get("spec", {}).get("priority") != pc.get("value"):
        want = need("statefulset", "db")["spec"]["template"]["spec"].get("priorityClassName")
        if pod.get("spec", {}).get("priorityClassName") == want == "busboard-critical":
            raise Fail("db-0 was made when the class had another value, and a pod keeps the number that it got. Make it anew: "
                       "`kubectl rollout restart statefulset/db -n busboard`.", expected=pc.get("value"), actual=pod["spec"].get("priority"))
        raise Fail("db-0 does not run with the priority of busboard-critical. " + ("Its StatefulSet asks for it, so wait for the new pod." if want == "busboard-critical" else
                   "Its StatefulSet does not ask for the class yet (k8s/db.yaml)."), expected=f"busboard-critical, {pc.get('value')}",
                   actual=f"{pod.get('spec', {}).get('priorityClassName', 'no class')}, {pod.get('spec', {}).get('priority')}")
    wait_rollout("deployment", "api", timeout=120)
    d = need("deployment", "api")
    if d.get("status", {}).get("readyReplicas", 0) < 2:
        stuck = [p for p in pods_of(f"{COMPONENT}=api") if not is_ready(p)]
        raise Fail("The API does not have two ready pods" + (f": {stuck[-1]['metadata']['name']} is not ready ({pod_problem(stuck[-1])})." if stuck else "."),
                   expected="2 ready", actual=d.get("status", {}).get("readyReplicas", 0))
    if not is_ready(pod):
        raise Fail(f"db-0 has its priority, and is not ready ({pod_problem(pod)}).", expected="db-0 ready", actual="not ready")
    return "The API prefers to spread across nodes but still runs on one, and the database runs with the highest priority in busboard."
