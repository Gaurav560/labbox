"""Chapter 23: the kind BusRoute with a schema that accepts good routes and refuses bad ones, and the operator with exactly
the rights it needs, which keeps a ConfigMap per route, puts a deleted one back and handles a new route."""
import copy
import json
import re
import time

from common import Fail, get, items, kubectl, need, wait_rollout

CRD = "busroutes.busboard.io"
DISCOVERY = "busroute-operator-discovery"
NUMBERS = ["1", "4", "7", "9", "12", "15"]
GOOD = {"number": "8", "name": "Fort", "everyMinutes": 10, "stops": ["Old Fort", "Clock Tower"]}
# what is changed in a good route, whether it may be stored, and what to say when the schema decides otherwise
TRIES = [
    ({}, True, "a good route (number \"8\", name \"Fort\", every 10 minutes, two stops)"),
    ({"number": "210"}, True, "a good route with a number of three digits"),
    ({"name": "Pier", "everyMinutes": 3}, True, "a good route that runs every 3 minutes"),
    ({"name": "Zoo", "everyMinutes": 60, "stops": ["A", "B", "C"]}, True, "a good route: a name of 3 characters, every 60 minutes"),
    ({"number": "A7"}, False, "the number \"A7\". A number is one to three digits, and nothing else"),
    ({"number": "7A"}, False, "the number \"7A\". Does your pattern end with the sign for the end of the text?"),
    ({"number": "1234"}, False, "the number \"1234\". One to three digits are allowed"),
    ({"number": ""}, False, "an empty number. At least one digit is needed"),
    ({"number": 7}, False, "a number without quotes. The field is a text: its type is string"),
    ({"name": "Xy"}, False, "a name of 2 characters. At least 3 are needed"),
    ({"stops": ["Only One"]}, False, "a route with a single stop. At least 2 are needed"),
    ({"stops": [1, 2]}, False, "stops that are numbers. Each item of the list is a text"),
    ({"stops": None}, False, "a route without stops. All four fields stand under `required:` in the starter's file"),
    ({"name": None}, False, "a route without a name. All four fields stand under `required:` in the starter's file"),
    ({"everyMinutes": 2}, False, "a bus every 2 minutes. 3 is the smallest value"),
    ({"everyMinutes": 61}, False, "a bus every 61 minutes. 60 is the largest value"),
    ({"everyMinutes": 7.5}, False, "a bus every 7.5 minutes. The field is a whole number"),
]


def routes_of_varunpur() -> list[dict]:
    return [r for r in items("busroutes") if not r["metadata"]["name"].startswith("labbox-check")]


def busroute_crd(here: str) -> str:
    crd = get("crd", CRD, ns=None)
    if crd is None:
        raise Fail(f"There is no CRD {CRD} yet. Describe the four fields in k8s/crd.yaml and apply it.", expected=CRD, actual="none")
    if not any(c["type"] == "Established" and c["status"] == "True" for c in crd.get("status", {}).get("conditions", [])):
        raise Fail(f"The API server does not serve the new kind yet. `kubectl describe crd {CRD}` says why.", expected="Established",
                   actual="not Established")
    version = next((v for v in crd["spec"]["versions"] if v["name"] == "v1"), {})
    fields = version.get("schema", {}).get("openAPIV3Schema", {}).get("properties", {}).get("spec", {}).get("properties", {})
    missing = [f for f in ("number", "name", "stops", "everyMinutes") if f not in fields]
    if missing:
        raise Fail(f"The kind BusRoute in the cluster does not describe {', '.join(missing)} yet. The fields stand under `properties:` of "
                   "`spec`, as deep as offsetMinutes. Is the newest crd.yaml applied?", expected="number, name, stops, everyMinutes",
                   actual=", ".join(sorted(fields)) or "no fields")
    for change, wanted, what in TRIES:
        body = {"apiVersion": "busboard.io/v1", "kind": "BusRoute", "metadata": {"name": "labbox-check-try", "namespace": "busboard"},
                "spec": {k: v for k, v in {**copy.deepcopy(GOOD), **change}.items() if v is not None}}
        r = kubectl("create", "--dry-run=server", "-f", "-", stdin=json.dumps(body))
        said = " ".join((r.stderr or r.stdout).split())
        if r.returncode != 0 and "is invalid" not in said and "ValidationError" not in said:
            raise Fail(f"Check could not offer a route to the API server: {said[-250:]}")
        if (r.returncode == 0) != wanted:
            if wanted:
                raise Fail(f"Your schema refuses {what}. The API server says: {said[-250:]}", expected="accepted", actual="refused")
            raise Fail(f"The schema in the cluster accepts {what}{'' if what.endswith('?') else '.'} If k8s/crd.yaml forbids it already, apply the file again, "
                       "and read what kubectl answers.", expected="refused", actual="accepted")
    there = {r["spec"].get("number") for r in routes_of_varunpur()}
    gone = [n for n in NUMBERS if n not in there]
    if gone:
        raise Fail(f"The kind is right, and Varunpur's routes are missing: {', '.join(gone)}. Apply k8s/routes.yaml.",
                   expected="routes 1, 4, 7, 9, 12 and 15", actual=", ".join(sorted(there)) or "no routes")
    good = sum(t[1] for t in TRIES)
    return f"BusRoute is a kind of its own: Check offered {len(TRIES)} routes, and the API server took the {good} good ones and refused the {len(TRIES) - good} bad ones."


def refused(log: str) -> str:
    """The first right that the operator's log misses, in words, or nothing."""
    for m in re.finditer(r'cannot (\w+) resource \\?"([\w./]+)\\?" in API group \\?"([\w.]*)\\?"( at the cluster scope)?', log):
        verb, res, group, wide = m.groups()
        return f"it may not {verb} {res} (API group \"{group}\"{', in the whole cluster' if wide else ', in busboard'})"
    return ""


def can(verb: str, what: str, *more: str) -> bool:
    r = kubectl("auth", "can-i", verb, what, "--as=system:serviceaccount:busboard:busroute-operator", *more)
    return r.stdout.strip().startswith("yes")


def _other_bindings() -> str:
    """Bindings that give the operator more than the two of the task, as a sentence with the commands that take them away, or nothing. An older one outlives a corrected file."""
    def about_it(b: dict) -> bool:
        return any(s.get("name") == "busroute-operator" and s.get("namespace") == "busboard" or s.get("name") == "system:serviceaccount:busboard:busroute-operator" for s in b.get("subjects") or [])
    more = [f"rolebinding {b['metadata']['name']} -n busboard" for b in items("rolebindings") if b["metadata"]["name"] != "busroute-operator" and about_it(b)]
    more += [f"clusterrolebinding {b['metadata']['name']}" for b in items("clusterrolebindings", ns=None) if b["metadata"]["name"] != DISCOVERY and about_it(b)]
    return (f" Another binding gives it rights, too. Is it left from an earlier try? A corrected file does not take it away: `kubectl delete {more[0]}`." if more else "")


def route_operator(here: str) -> str:
    need("deployment", "busroute-operator", how="Build the image busroute-operator:1.0.0 and apply k8s/operator.yaml.")
    wait_rollout("deployment", "busroute-operator", timeout=120)
    if not need("deployment", "busroute-operator").get("status", {}).get("readyReplicas"):
        raise Fail("No copy of the operator runs. `kubectl get deployment,pods -n busboard -l app.kubernetes.io/component=operator` shows how many there should be, and what "
                   "its pod says.", expected="1 copy, ready", actual="none")
    if not routes_of_varunpur():
        raise Fail("There are no BusRoutes in busboard. Do the first task: the kind, and k8s/routes.yaml.", expected="six routes", actual="none")
    here_ns, wide = ["-n", "busboard"], ["-A"]
    for verb, what, where, why in [
            ("list", "busroutes.busboard.io", here_ns, "find the routes"), ("watch", "busroutes.busboard.io", here_ns, "follow the routes"),
            ("patch", "busroutes.busboard.io", here_ns, "leave its notes in a route"),
            ("patch", "busroutes.busboard.io", ["--subresource=status", *here_ns], "write Synced into the status of a route"),
            ("get", "configmaps", here_ns, "read a ConfigMap"), ("create", "configmaps", here_ns, "make a ConfigMap"),
            ("update", "configmaps", here_ns, "correct a ConfigMap"), ("create", "events", here_ns, "write an event"),
            ("create", "events.events.k8s.io", here_ns, "write an event of the group events.k8s.io"),
            ("list", "customresourcedefinitions.apiextensions.k8s.io", wide, "read which kinds exist (the ClusterRole)"),
            ("list", "namespaces", wide, "read which namespaces exist (the ClusterRole)")]:
        if not can(verb, what, *where):
            raise Fail(f"The operator cannot {why}: `kubectl auth can-i {verb} {what} {' '.join(where)} "
                       "--as=system:serviceaccount:busboard:busroute-operator` says no. Is the rule in operator.yaml, bound, and applied?",
                       expected="yes", actual="no")
    for verb, what, where, why in [
            ("get", "secrets", here_ns, "read Busboard's Secrets"), ("list", "secrets", wide, "read every Secret of the cluster"),
            ("delete", "configmaps", here_ns, "delete ConfigMaps"), ("list", "configmaps", wide, "read the ConfigMaps of every namespace"),
            ("delete", "busroutes.busboard.io", here_ns, "delete routes"), ("create", "pods", here_ns, "start pods"),
            ("create", "namespaces", wide, "make namespaces"),
            ("delete", "customresourcedefinitions.apiextensions.k8s.io", wide, "delete kinds of the cluster")]:
        if can(verb, what, *where):
            raise Fail(f"The operator may {why}, and it never does that. Give it only the resources and verbs of the table and of the "
                       "Forbidden messages." + _other_bindings(), expected=f"no right to {verb} {what}", actual="yes")
    crb = get("clusterrolebinding", DISCOVERY, ns=None)
    others = [s.get("name") for s in (crb or {}).get("subjects") or [] if s.get("name") not in ("busroute-operator", "system:serviceaccount:busboard:busroute-operator")]
    if others:
        raise Fail(f"The ClusterRoleBinding {DISCOVERY} gives the two lists to {others[0]} as well. The task is about the operator's ServiceAccount alone.", expected="one subject, busroute-operator",
                   actual=[s.get("name") for s in crb["subjects"]])
    more = "" if crb else f" (One thing to tidy up: the task calls the ClusterRole and its binding {DISCOVERY}, and yours have another name.)"
    waiting = []
    for _ in range(45):
        waiting = [r["metadata"]["name"] for r in routes_of_varunpur() if r.get("status", {}).get("phase") != "Synced"]
        if not waiting:
            break
        time.sleep(2)
    else:
        log = kubectl("logs", "-n", "busboard", "deploy/busroute-operator", "--tail=200").stdout
        why = refused(log)
        raise Fail(f"{', '.join(waiting)} did not become Synced. " + (f"The operator's log says that {why}. If you gave the right a moment ago, "
                   "start the operator again: `kubectl rollout restart deployment/busroute-operator -n busboard`." if why else
                   "Read its log: `kubectl logs -n busboard deploy/busroute-operator --tail=50`."), expected="all Synced", actual=", ".join(waiting))
    kubectl("delete", "configmap", "busroute-7", "-n", "busboard", "--ignore-not-found", check=True)
    for _ in range(40):
        if get("configmap", "busroute-7"):
            break
        time.sleep(1)
    else:
        raise Fail("Check deleted the ConfigMap busroute-7, and the operator did not make it again within 40 s. Its log says why: "
                   "`kubectl logs -n busboard deploy/busroute-operator --tail=50`.", expected="busroute-7 is back", actual="still gone")
    new = {"apiVersion": "busboard.io/v1", "kind": "BusRoute", "metadata": {"name": "labbox-check-route", "namespace": "busboard"},
           "spec": {"number": "99", "name": "Check Route", "everyMinutes": 30, "stops": ["Depot", "Depot again"]}}
    kubectl("apply", "-f", "-", stdin=json.dumps(new), check=True)
    try:
        for _ in range(40):
            cm = get("configmap", "busroute-99")
            if cm and json.loads(cm["data"].get("route.json", "{}")).get("route") == "99":
                return ("The operator has the rights it needs and no more. It keeps one ConfigMap for each route, put busroute-7 back by itself, "
                        "and made one for a new route." + more)
            time.sleep(1)
        raise Fail("Check added a BusRoute with the number 99, and no ConfigMap busroute-99 appeared within 40 s.", expected="busroute-99", actual="none")
    finally:
        kubectl("delete", "busroute", "labbox-check-route", "-n", "busboard", "--ignore-not-found", "--wait=false")
