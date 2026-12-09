"""Chapter 23: the BusRoute CRD with a schema that refuses bad routes, and the operator that keeps a ConfigMap per
route, heals deleted ones and handles new routes."""
import json
import time

from common import Fail, get, items, kubectl, need, wait_rollout


def busroute_crd(here: str) -> str:
    crd = get("crd", "busroutes.busboard.io", ns=None)
    if crd is None:
        raise Fail("There is no CRD busroutes.busboard.io yet. Apply k8s/crd.yaml.", expected="busroutes.busboard.io")
    if not any(c["type"] == "Established" and c["status"] == "True" for c in crd.get("status", {}).get("conditions", [])):
        raise Fail("The CRD is not Established yet.", expected="Established")
    routes = items("busroutes")
    if len([r for r in routes if not r["metadata"]["name"].startswith("labbox-check")]) < 6:
        raise Fail("There should be Varunpur's six BusRoutes in busboard. Apply k8s/routes.yaml.", expected=6, actual=len(routes))
    bad = {"apiVersion": "busboard.io/v1", "kind": "BusRoute", "metadata": {"name": "labbox-check-bad", "namespace": "busboard"},
           "spec": {"number": "A7", "name": "Nowhere", "everyMinutes": 10, "stops": ["One", "Two"]}}
    r = kubectl("apply", "--dry-run=server", "-f", "-", stdin=json.dumps(bad))
    if r.returncode == 0 or "spec.number" not in r.stderr:
        raise Fail("A BusRoute with the number A7 was accepted: the schema should only allow one to three digits.",
                   expected="refused: spec.number should match ...", actual=(r.stderr or r.stdout).strip()[-200:])
    bad["spec"].update({"number": "8", "stops": ["Only One"]})
    r = kubectl("apply", "--dry-run=server", "-f", "-", stdin=json.dumps(bad))
    if r.returncode == 0 or "spec.stops" not in r.stderr:
        raise Fail("A BusRoute with a single stop was accepted: the schema should ask for at least two.",
                   expected="refused: spec.stops should have at least 2 items", actual=(r.stderr or r.stdout).strip()[-200:])
    return "kubectl get busroutes works like a built-in kind, and the API server refuses a malformed route before it is stored."


def route_operator(here: str) -> str:
    need("deployment", "busroute-operator", how="Build the image and apply k8s/operator.yaml.")
    wait_rollout("deployment", "busroute-operator", timeout=120)
    for _ in range(30):
        routes = [r for r in items("busroutes") if not r["metadata"]["name"].startswith("labbox-check")]
        unsynced = [r["metadata"]["name"] for r in routes if r.get("status", {}).get("phase") != "Synced"]
        if not unsynced:
            break
        time.sleep(2)
    else:
        raise Fail("Some BusRoutes are not Synced. `kubectl logs -n busboard deploy/busroute-operator` shows why (Forbidden: "
                   "a missing right).", expected="all Synced", actual=unsynced)
    kubectl("delete", "configmap", "busroute-7", "-n", "busboard", "--ignore-not-found", check=True)
    for _ in range(30):
        if get("configmap", "busroute-7"):
            break
        time.sleep(1)
    else:
        raise Fail("Check deleted the ConfigMap busroute-7, and the operator did not make it again within 30 s.", expected="busroute-7 back")
    new = {"apiVersion": "busboard.io/v1", "kind": "BusRoute", "metadata": {"name": "labbox-check-route", "namespace": "busboard"},
           "spec": {"number": "99", "name": "Check Route", "everyMinutes": 30, "stops": ["Depot", "Depot again"]}}
    kubectl("apply", "-f", "-", stdin=json.dumps(new), check=True)
    try:
        for _ in range(30):
            if get("configmap", "busroute-99"):
                return "The operator keeps one ConfigMap per route, put busroute-7 back by itself, and made one for a new route."
            time.sleep(1)
        raise Fail("Check added a BusRoute numbered 99, and no ConfigMap busroute-99 appeared within 30 s.", expected="busroute-99")
    finally:
        kubectl("delete", "busroute", "labbox-check-route", "-n", "busboard", "--ignore-not-found")
