"""Chapter 17: every Busboard workload meets the restricted Pod Security level, enforced on the namespace; and
Busboard's own ValidatingAdmissionPolicy refuses unpinned images and missing memory limits."""
import json
import re
import time

from common import Fail, get, is_ready, items, kubectl, need, pod_problem, pods_of

LABEL = "pod-security.kubernetes.io/enforce"
POLICY = "busboard-guardrails"


def _hardened(name: str) -> None:
    """The settings that the task asks for in api and feed, one message per missing one."""
    dep = need("deployment", name, how=f"Apply the folder k8s/ of this chapter: it holds {name}.yaml.")
    spec = dep["spec"]["template"]["spec"]
    pod, c = spec.get("securityContext") or {}, spec["containers"][0]
    own = c.get("securityContext") or {}
    file = f"17-pod-security/k8s/{name}.yaml"
    end = f"Fill it in {file} and apply the folder."
    for field, want in (("allowPrivilegeEscalation", False), ("readOnlyRootFilesystem", True)):
        if own.get(field) is not want:
            raise Fail(f"The container of {name} does not say `{field}: {str(want).lower()}` in the cluster. {end}",
                       expected=f"{field}: {str(want).lower()}", actual=own.get(field, "not set"))
    drop = (own.get("capabilities") or {}).get("drop") or []
    if "ALL" not in drop:
        raise Fail(f"The container of {name} keeps capabilities that it does not need: its securityContext drops {drop or 'none of them'}. {end}",
                   expected="capabilities: drop: [ALL]", actual=drop or "nothing dropped")
    if own.get("runAsNonRoot", pod.get("runAsNonRoot")) is not True:
        raise Fail(f"Nothing in {name} forbids it to run as root yet (`runAsNonRoot`). {end}", expected="runAsNonRoot: true", actual="not set")
    for field, value in (("runAsUser", own.get("runAsUser", pod.get("runAsUser"))), ("runAsGroup", own.get("runAsGroup", pod.get("runAsGroup"))),
                         ("fsGroup", pod.get("fsGroup"))):
        if value != 10001:
            raise Fail(f"{name} should run as the user and the group 10001, and its files should belong to that group: `{field}` is "
                       f"{'not set' if value is None else value}. {end}", expected=f"{field}: 10001", actual="not set" if value is None else value)
    seccomp = (own.get("seccompProfile") or pod.get("seccompProfile") or {}).get("type")
    if seccomp not in ("RuntimeDefault", "Localhost"):
        raise Fail(f"{name} runs without a seccomp profile, the list of system calls that a program may make. {end}",
                   expected="seccompProfile: type: RuntimeDefault", actual=seccomp or "not set")


def restricted_namespace(here: str) -> str:
    _hardened("api")
    _hardened("feed")
    labels = need("namespace", "busboard", ns=None)["metadata"].get("labels", {})
    if labels.get(LABEL) != "restricted":
        others = [k.rsplit("/", 1)[1] for k in ("pod-security.kubernetes.io/warn", "pod-security.kubernetes.io/audit") if labels.get(k)]
        raise Fail("Both Deployments are hardened, and the namespace busboard does not refuse careless pods yet: "
                   + (f"its label {LABEL} says {labels[LABEL]}. " if labels.get(LABEL) else
                      f"it has a label for {' and '.join(others)}, which only reports. " if others else "it has no label that enforces a level. ")
                   + "Add it in k8s/namespace.yaml and apply the folder.", expected=f"{LABEL}=restricted", actual=labels.get(LABEL, "no such label"))
    r = kubectl("label", "--dry-run=server", "--overwrite", "ns", "busboard", f"{LABEL}=restricted")
    if "Warning" in r.stderr:
        jobs = {j["metadata"]["name"] for j in items("job")}
        named = [m for m in re.findall(r"Warning: ([a-z0-9-]+)(?: \(and \d+ other pods?\))?:", r.stderr)]
        old = [p for p in named if any(p.startswith(j + "-") for j in jobs)]
        why = (f"They belong to finished Jobs ({', '.join(old[:3])}): delete the old Jobs, then apply the folder, which runs them again." if old and len(old) == len(named)
               else "Is one of the workloads still running from an older file? Apply the whole folder k8s/ and wait for its rollouts.")
        raise Fail(f"Some pods in busboard would be refused if they were made today. {why}", expected="no warnings from the dry run", actual=r.stderr.strip()[-300:])
    for kind in ("deployment", "statefulset"):
        for obj in items(kind):
            name, want, ready = obj["metadata"]["name"], obj["spec"].get("replicas", 1), obj.get("status", {}).get("readyReplicas", 0)
            if ready >= want:
                continue
            sel = ",".join(f"{k}={v}" for k, v in obj["spec"]["selector"]["matchLabels"].items())
            stuck = [p for p in pods_of(sel) if not is_ready(p)]
            said = pod_problem(stuck[-1]) if stuck else next((c["message"] for c in obj.get("status", {}).get("conditions", []) if c.get("type") == "ReplicaFailure"), "no pod was made")
            raise Fail(f"{kind} {name} has {ready} of {want} pods ready under restricted: {said[:300]}.", expected=f"{want} ready", actual=ready)
    return "Every Busboard pod runs as a non-root user with no extra rights, and the namespace refuses any pod that does not."


def _workload(kind: str, containers: list[dict], ns: str = "busboard") -> str:
    """A hardened Deployment or StatefulSet with these containers (name, image, limit), as JSON for a server dry run."""
    cs = [{"name": f"c{i}", "image": c["image"],
           "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
           "resources": {"requests": {"cpu": "10m", "memory": "16Mi"}, **({"limits": {"memory": "32Mi"}} if c.get("limit", True) else {})}}
          for i, c in enumerate(containers)]
    spec = {"replicas": 1, "selector": {"matchLabels": {"labbox.check": "1"}}, "template": {
        "metadata": {"labels": {"labbox.check": "1"}},
        "spec": {"securityContext": {"runAsNonRoot": True, "runAsUser": 65534, "seccompProfile": {"type": "RuntimeDefault"}}, "containers": cs}}}
    if kind == "StatefulSet":
        spec["serviceName"] = "labbox-check"
    return json.dumps({"apiVersion": "apps/v1", "kind": kind, "metadata": {"name": "labbox-check-guardrail", "namespace": ns}, "spec": spec})


def _refused(manifest: str) -> tuple[bool, str]:
    r = kubectl("create", "--dry-run=server", "-f", "-", stdin=manifest)
    said = "\n".join(ln for ln in (r.stderr or r.stdout).splitlines() if not ln.startswith("Warning")).strip()
    return r.returncode != 0 and POLICY in said, said


def guardrails(here: str) -> str:
    pol = get("validatingadmissionpolicy", POLICY, ns=None)
    binding = get("validatingadmissionpolicybinding", POLICY, ns=None)
    if pol is None:
        raise Fail(f"The cluster has no ValidatingAdmissionPolicy {POLICY} yet. Write it in guardrails.yaml and apply the file.",
                   expected=f"ValidatingAdmissionPolicy {POLICY}", actual="none")
    if binding is None:
        raise Fail(f"The policy is there, and nothing puts it to work: a ValidatingAdmissionPolicyBinding {POLICY} is missing. It names the policy, "
                   "the action and the namespaces.", expected=f"ValidatingAdmissionPolicyBinding {POLICY}", actual="none")
    b = binding["spec"]
    if b.get("policyName") != POLICY:
        raise Fail("The binding names another policy.", expected=f"policyName: {POLICY}", actual=b.get("policyName"))
    if "Deny" not in (b.get("validationActions") or []):
        raise Fail("The binding should refuse what breaks a rule, not only warn or record it.", expected="validationActions: [Deny]",
                   actual=", ".join(b.get("validationActions") or []) or "none")
    ok = {"image": "busybox:1.37"}
    for _ in range(10):  # a new policy takes a few seconds to reach the API server's admission chain
        no, said = _refused(_workload("Deployment", [{"image": "busybox:latest"}]))
        if no:
            break
        time.sleep(2)
    cases = [("a Deployment with the image busybox:latest", "Deployment", [{"image": "busybox:latest"}]),
             ("a Deployment with the image busybox, without a tag", "Deployment", [{"image": "busybox"}]),
             ("a Deployment whose container has no memory limit", "Deployment", [{**ok, "limit": False}]),
             ("a Deployment whose second container has the image busybox:latest", "Deployment", [ok, {"image": "busybox:latest"}]),
             ("a Deployment whose second container has no memory limit", "Deployment", [ok, {**ok, "limit": False}]),
             ("a StatefulSet with the image busybox:latest", "StatefulSet", [{"image": "busybox:latest"}])]
    for what, kind, containers in cases:
        no, said = _refused(_workload(kind, containers))
        if not no:
            raise Fail(f"Check offered {what} in busboard, and {POLICY} let it pass.", expected="refused", actual=said[-200:] or "accepted")
        if "resulted in error" in said:
            raise Fail(f"Check offered {what}. It was refused, but only because the rule itself stopped with an error, so nobody learns what is wrong. "
                       "Ask with has(...) whether a field is there before you use it.", expected="refused, with your message", actual=said[-260:])
    r = kubectl("set", "image", "deployment/api", "*=busboard-api:latest", "-n", "busboard", "--dry-run=server")
    if r.returncode == 0 or POLICY not in r.stderr:
        raise Fail("Check asked for the image busboard-api:latest in the Deployment api, which exists already, and nothing refused the change. Which operations "
                   "does the policy look at?", expected="refused", actual=(r.stderr or r.stdout).strip()[-200:])
    no, said = _refused(_workload("Deployment", [ok, ok]))
    if no:
        raise Fail("A Deployment that follows both rules was refused: a rule is too strict.", expected="accepted", actual=said[-260:])
    r = kubectl("get", "deployment", "api", "-n", "busboard", "-o", "json")
    r = kubectl("replace", "--dry-run=server", "-f", "-", stdin=r.stdout)
    if r.returncode != 0 and POLICY in r.stderr:
        raise Fail("The API as it runs would be refused by your policy: a rule is too strict.", expected="accepted", actual=r.stderr.strip()[-260:])
    no, said = _refused(_workload("Deployment", [{"image": "busybox:latest"}], ns="default"))
    if no:
        raise Fail("The policy also counts in the namespace default. It is meant for namespaces with the label app.kubernetes.io/part-of: busboard: the "
                   "binding's matchResources chooses them.", expected="only Busboard's namespaces", actual="refused in default, too")
    return "busboard-guardrails refuses missing or latest tags and missing memory limits before anything runs, and lets good manifests through."
