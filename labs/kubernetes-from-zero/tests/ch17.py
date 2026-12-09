"""Chapter 17: every Busboard workload meets the restricted Pod Security level, enforced on the namespace; and
Busboard's own ValidatingAdmissionPolicy refuses unpinned images and missing memory limits."""
import json
import time

from common import Fail, get, items, kubectl, need

LABEL = "pod-security.kubernetes.io/enforce"


def restricted_namespace(here: str) -> str:
    ns = need("namespace", "busboard", ns=None)
    if ns["metadata"].get("labels", {}).get(LABEL) != "restricted":
        raise Fail("The namespace busboard does not enforce the restricted level yet.", expected=f"{LABEL}=restricted",
                   actual=ns["metadata"].get("labels", {}).get(LABEL))
    r = kubectl("label", "--dry-run=server", "--overwrite", "ns", "busboard", f"{LABEL}=restricted")
    if "Warning" in r.stderr:
        raise Fail("Some pods in busboard would not be allowed under restricted (finished Jobs count too: re-run migrate "
                   "and restore from this chapter's files).", expected="no warnings", actual=r.stderr.strip()[-300:])
    for kind in ("deployment", "statefulset"):
        for obj in items(kind):
            want, ready = obj["spec"].get("replicas", 1), obj.get("status", {}).get("readyReplicas", 0)
            if ready < want:
                raise Fail(f"{kind} {obj['metadata']['name']} has {ready} of {want} pods ready under restricted. "
                           "`kubectl describe` its newest pod or ReplicaSet: a Pod Security refusal names the field.",
                           expected=f"{want} ready", actual=ready)
    return "Every Busboard pod runs as a non-root user with no extra rights, and the namespace refuses any pod that does not."


def _deployment(image: str) -> dict:
    return {"apiVersion": "apps/v1", "kind": "Deployment",
            "metadata": {"name": "labbox-check-guardrail", "namespace": "busboard"},
            "spec": {"replicas": 1, "selector": {"matchLabels": {"labbox.check": "1"}}, "template": {
                "metadata": {"labels": {"labbox.check": "1"}},
                "spec": {"securityContext": {"runAsNonRoot": True, "runAsUser": 65534, "seccompProfile": {"type": "RuntimeDefault"}},
                         "containers": [{"name": "c", "image": image,
                                         "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
                                         "resources": {"requests": {"cpu": "10m", "memory": "16Mi"}, "limits": {"memory": "32Mi"}}}]}}}}


def guardrails(here: str) -> str:
    pol = get("validatingadmissionpolicy", "busboard-guardrails", ns=None)
    binding = get("validatingadmissionpolicybinding", "busboard-guardrails", ns=None)
    if pol is None or binding is None:
        raise Fail("The policy busboard-guardrails or its binding is missing. Fill guardrails.yaml and apply it.",
                   expected="policy and binding", actual=f"policy {'ok' if pol else 'missing'}, binding {'ok' if binding else 'missing'}")
    if binding["spec"].get("validationActions") != ["Deny"]:
        raise Fail("The binding should deny violations, not only warn or audit.", expected=["Deny"], actual=binding["spec"].get("validationActions"))
    for _ in range(10):  # a new policy takes a few seconds to reach the API server's admission chain
        bad = kubectl("apply", "--dry-run=server", "-f", "-", stdin=json.dumps(_deployment("busybox:latest")))
        if bad.returncode != 0 and "busboard-guardrails" in bad.stderr:
            break
        time.sleep(2)
    if bad.returncode == 0 or "busboard-guardrails" not in bad.stderr:
        raise Fail("A Deployment with the image busybox:latest was not refused by busboard-guardrails.",
                   expected="denied by busboard-guardrails", actual=(bad.stderr or bad.stdout).strip()[-200:])
    nolimit = _deployment("busybox:1.37")
    del nolimit["spec"]["template"]["spec"]["containers"][0]["resources"]["limits"]
    bad2 = kubectl("apply", "--dry-run=server", "-f", "-", stdin=json.dumps(nolimit))
    if bad2.returncode == 0 or "busboard-guardrails" not in bad2.stderr:
        raise Fail("A Deployment with no memory limit was not refused by busboard-guardrails.",
                   expected="denied by busboard-guardrails", actual=(bad2.stderr or bad2.stdout).strip()[-200:])
    good = kubectl("apply", "--dry-run=server", "-f", "-", stdin=json.dumps(_deployment("busybox:1.37")))
    if good.returncode != 0:
        raise Fail("A Deployment that follows every rule was refused: the policy is too strict.", actual=good.stderr.strip()[-200:])
    return "busboard-guardrails refuses :latest and missing memory limits before anything runs, and lets good manifests through."
