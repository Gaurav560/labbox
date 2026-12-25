"""Chapter 3: the API as a Deployment (selector, history, the ownership chain), scaled in the file with its reason."""
import calendar
import difflib
import os
import time

from common import Fail, from_file, get, is_ready, items, kubectl, need, pod_problem, pods_of, wait_rollout

SEL = "app.kubernetes.io/part-of=busboard,app.kubernetes.io/component=api"


def _deploy() -> dict:
    return need("deployment", "api", how="Apply k8s/api.yaml from 03-deployments.")


def _bare_pod_gone() -> None:
    """Chapter 1's pod carries the same labels, so it must be gone. One that is just ending is gone."""
    solo = get("pod", "api-solo")
    if solo is not None and not solo["metadata"].get("deletionTimestamp"):
        raise Fail("The bare pod api-solo still runs in busboard. Delete it: the Deployment's pods replace it, and a "
                   "Service in chapter 4 would send it traffic too.", expected="no api-solo", actual="busboard/api-solo")


def _falls_over() -> dict | None:
    """A pod of the API whose program does not stay up, or None. Nothing asks the API yet (chapter 9 does), so a pod counts as ready even in the second between two crashes."""
    for _ in range(15):
        now, young = time.time(), False
        for p in pods_of(SEL):
            if not is_ready(p):
                return p
            for c in p["status"].get("containerStatuses", []):
                began = c.get("state", {}).get("running", {}).get("startedAt", "")
                age = now - calendar.timegm(time.strptime(began, "%Y-%m-%dT%H:%M:%SZ")) if began else 0
                young = young or age < (12 if c.get("restartCount") else 3)
        if not young:
            break
        time.sleep(1)
    return None


def api_deployment(here: str) -> str:
    d = _deploy()
    want = {"app.kubernetes.io/part-of": "busboard", "app.kubernetes.io/component": "api"}
    sel = d["spec"]["selector"]
    got = {**(sel.get("matchLabels") or {}), **{e["key"]: e["values"][0] if e["operator"] == "In" and len(e.get("values") or []) == 1  # the same thing, written as an expression
                                                else f"{e['operator']} {e.get('values') or ''}".strip() for e in sel.get("matchExpressions") or []}}
    if got != want:
        raise Fail("api's selector should pick its pods by Busboard's two labels, and nothing else.", expected=want, actual=got)
    copies = d["spec"].get("replicas", 1)
    if copies not in (3, 2) and not items("hpa"):      # 2: the second task is done. An autoscaler (chapter 13) decides about the number itself.
        raise Fail(f"The Deployment api asks for {copies} {'copy' if copies == 1 else 'copies'}, and the task for three (the second task then makes it two)."
                   + (" A Deployment whose file says nothing about the number gets one." if copies == 1 else ""), expected="replicas: 3", actual=f"replicas: {copies}")
    if d["spec"].get("revisionHistoryLimit") != 5:
        raise Fail("api should keep the last five versions for rollbacks (revisionHistoryLimit).", expected=5,
                   actual=d["spec"].get("revisionHistoryLimit"))
    _bare_pod_gone()
    wait_rollout("deployment", "api")
    late, pods = _falls_over(), pods_of(SEL)
    if late or not pods:
        raise Fail("The API's pods do not stay up" + (f": {pod_problem(late)}" if late else "") + ". `kubectl get pods -n busboard` shows them, and `kubectl logs` what the program says.",
                   expected=f"{copies} ready", actual=f"{sum(is_ready(p) for p in pods)} of {len(pods)}")
    for p in pods:
        refs = p["metadata"].get("ownerReferences", [])
        rs = get("replicaset", refs[0]["name"]) if refs and refs[0]["kind"] == "ReplicaSet" else None
        owner = (rs or {}).get("metadata", {}).get("ownerReferences", [{}])[0]
        if owner.get("kind") != "Deployment" or owner.get("name") != "api":
            raise Fail(f"{p['metadata']['name']} has the api labels but is not one of the Deployment's pods. Delete it.",
                       expected="Deployment api -> ReplicaSet -> Pod", actual=refs)
    return "Deployment, then ReplicaSet, then pods: the chain that keeps Busboard's API alive."


def _in_its_place(obj: dict) -> str:
    """What stands there in place of the reason, as one more sentence, or nothing."""
    key, meta = "kubernetes.io/change-cause", obj["metadata"]
    notes = meta.get("annotations") or {}
    if key in notes:
        return " The line is there, and it is empty."
    if key in (meta.get("labels") or {}):
        return " What it has is a label of this name. Labels are for selecting, and hold no sentences; a note for people is an annotation."
    near = difflib.get_close_matches(key, notes, n=1, cutoff=0.7)
    return f" It has one named {near[0]}, and the rollout history reads only {key}, letter by letter." if near else ""


def scale_declarative(here: str) -> str:
    d = _deploy()
    file = next((o for o in from_file(os.path.join(here, "k8s/api.yaml")) if o["kind"] == "Deployment"), None)
    if file is None:
        raise Fail("k8s/api.yaml no longer describes a Deployment.", expected="kind: Deployment", actual="none")
    asked, runs = file["spec"].get("replicas"), d["spec"].get("replicas")
    if asked != 2:
        extra = " The cluster has two now, but the next apply would put the file's number back." if runs == 2 else ""
        raise Fail(f"k8s/api.yaml should ask for two copies.{extra}", expected="replicas: 2", actual="no line replicas (that means one)" if asked is None else f"replicas: {asked}")
    if runs != 2:
        raise Fail("k8s/api.yaml asks for two copies, but the cluster does not have it yet. Apply the file.",
                   expected="2 in the cluster", actual=runs)
    for where, obj in (("k8s/api.yaml", file), ("The Deployment in the cluster", d)):
        if not obj["metadata"].get("annotations", {}).get("kubernetes.io/change-cause", "").strip():
            if "kubernetes.io/change-cause" in (obj["spec"]["template"].get("metadata") or {}).get("annotations", {}):
                raise Fail(f"{where} carries the reason in its pod template, so it lands on the pods. The rollout history reads it from the Deployment itself: move "
                           "annotations up, into the metadata at the top of the file, next to name.", expected="metadata.annotations",
                           actual="spec.template.metadata.annotations")
            raise Fail(f"{where} has no kubernetes.io/change-cause annotation saying why the copies changed.{_in_its_place(obj)} It goes under "
                       "metadata.annotations; apply the file after you add it.", expected="an annotation with a reason",
                       actual="none")
    _bare_pod_gone()
    wait_rollout("deployment", "api")
    pods = [p for p in pods_of(SEL) if is_ready(p)]
    if len(pods) != 2:
        raise Fail("api does not have two ready pods yet.", expected=2, actual=len(pods))
    victim = pods[0]["metadata"]["name"]
    kubectl("delete", "pod", victim, "-n", "busboard", "--wait=false", check=True)
    start = time.time()
    while time.time() - start < 90:
        now = [p for p in pods_of(SEL) if is_ready(p)]
        if len(now) == 2 and victim not in {p["metadata"]["name"] for p in now}:
            return f"Check deleted {victim}; the ReplicaSet had a new ready pod in its place within seconds."
        time.sleep(1)
    raise Fail(f"Check deleted {victim}, and api did not get back to two ready pods within a minute and a half.", expected=2, actual=len(now))
