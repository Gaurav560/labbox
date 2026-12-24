"""Chapter 3: the API as a Deployment (selector, history, the ownership chain), scaled in the file with its reason."""
import os
import time

from common import Fail, from_file, get, is_ready, kubectl, need, pods_of

SEL = "app.kubernetes.io/part-of=busboard,app.kubernetes.io/component=api"


def _deploy() -> dict:
    return need("deployment", "api", how="Apply k8s/api.yaml from 03-deployments.")


def api_deployment(here: str) -> str:
    d = _deploy()
    want = {"app.kubernetes.io/part-of": "busboard", "app.kubernetes.io/component": "api"}
    got = d["spec"]["selector"].get("matchLabels", {})
    if got != want:
        raise Fail("api's selector should pick its pods by Busboard's two labels, and nothing else.", expected=want, actual=got)
    if d["spec"].get("revisionHistoryLimit") != 5:
        raise Fail("api should keep the last five versions for rollbacks (revisionHistoryLimit).", expected=5,
                   actual=d["spec"].get("revisionHistoryLimit"))
    if get("pod", "api-solo") is not None:
        raise Fail("The bare pod api-solo still runs in busboard. Delete it: the Deployment's pods replace it, and a "
                   "Service in chapter 4 would send it traffic too.", expected="no api-solo", actual="busboard/api-solo")
    pods = pods_of(SEL)
    if not pods or not all(is_ready(p) for p in pods):
        raise Fail("api's pods are not all ready yet. `kubectl rollout status deployment/api -n busboard` waits for them.",
                   expected=f"{d['spec'].get('replicas')} ready", actual=f"{sum(is_ready(p) for p in pods)} of {len(pods)}")
    for p in pods:
        refs = p["metadata"].get("ownerReferences", [])
        rs = get("replicaset", refs[0]["name"]) if refs and refs[0]["kind"] == "ReplicaSet" else None
        owner = (rs or {}).get("metadata", {}).get("ownerReferences", [{}])[0]
        if owner.get("kind") != "Deployment" or owner.get("name") != "api":
            raise Fail(f"{p['metadata']['name']} has the api labels but is not one of the Deployment's pods. Delete it.",
                       expected="Deployment api -> ReplicaSet -> Pod", actual=refs)
    return "Deployment, then ReplicaSet, then pods: the chain that keeps Busboard's API alive."


def scale_declarative(here: str) -> str:
    d = _deploy()
    file = next((o for o in from_file(os.path.join(here, "k8s/api.yaml")) if o["kind"] == "Deployment"), None)
    if file is None:
        raise Fail("k8s/api.yaml no longer describes a Deployment.", expected="kind: Deployment", actual="none")
    asked, runs = file["spec"].get("replicas"), d["spec"].get("replicas")
    if asked != 2:
        extra = " The cluster has two now, but the next apply would put the file's number back." if runs == 2 else ""
        raise Fail(f"k8s/api.yaml should ask for two copies.{extra}", expected="replicas: 2", actual=f"replicas: {asked}")
    if runs != 2:
        raise Fail("k8s/api.yaml asks for two copies, but the cluster does not have it yet. Apply the file.",
                   expected="2 in the cluster", actual=runs)
    for where, obj in (("k8s/api.yaml", file), ("The Deployment in the cluster", d)):
        if not obj["metadata"].get("annotations", {}).get("kubernetes.io/change-cause", "").strip():
            if "kubernetes.io/change-cause" in (obj["spec"]["template"].get("metadata") or {}).get("annotations", {}):
                raise Fail(f"{where} carries the reason in its pod template, so it lands on the pods. The rollout history reads it from the Deployment itself: move "
                           "annotations up, into the metadata at the top of the file, next to name.", expected="metadata.annotations",
                           actual="spec.template.metadata.annotations")
            raise Fail(f"{where} has no kubernetes.io/change-cause annotation saying why the copies changed. It goes under "
                       "metadata.annotations; apply the file after you add it.", expected="an annotation with a reason",
                       actual="none")
    pods = [p for p in pods_of(SEL) if is_ready(p)]
    if len(pods) != 2:
        raise Fail("api does not have two ready pods yet.", expected=2, actual=len(pods))
    victim = pods[0]["metadata"]["name"]
    kubectl("delete", "pod", victim, "-n", "busboard", "--wait=false", check=True)
    for _ in range(45):
        now = [p for p in pods_of(SEL) if is_ready(p)]
        if len(now) == 2 and victim not in {p["metadata"]["name"] for p in now}:
            return f"Check deleted {victim}; the ReplicaSet had a new ready pod in its place within seconds."
        time.sleep(1)
    raise Fail(f"Check deleted {victim}, and api did not get back to two ready pods within 45 s.", expected=2, actual=len(now))
