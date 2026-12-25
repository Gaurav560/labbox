"""Chapter 17: every Busboard workload meets the restricted Pod Security level, enforced on the namespace; and
Busboard's own ValidatingAdmissionPolicy refuses unpinned images and missing memory limits."""
import json
import re
import time

from common import Fail, chosen, get, is_ready, items, kubectl, label_slip, need, pod_problem, pods_of, wait_rollout

LABEL = "pod-security.kubernetes.io/enforce"
FOLDER = {"api", "api-canary", "web", "feed", "cache", "db", "migrate", "backup"}      # the components of this chapter's k8s/
POLICY = "busboard-guardrails"


def _hardened(name: str) -> None:
    """The settings that the task asks for in api and feed, one message per missing one."""
    dep = need("deployment", name, how=f"Apply the folder k8s/ of this chapter: it holds {name}.yaml.")
    spec = dep["spec"]["template"]["spec"]
    pod, c = spec.get("securityContext") or {}, spec["containers"][0]
    own = c.get("securityContext") or {}
    file = f"17-pod-security/k8s/{name}.yaml"
    end = f"Write it into {file}, if it is not there yet, then apply the folder."
    for field, want in (("allowPrivilegeEscalation", False), ("readOnlyRootFilesystem", True)):
        if own.get(field) is not want:
            raise Fail(f"The container of {name} does not say `{field}: {str(want).lower()}` in the cluster. {end}",
                       expected=f"{field}: {str(want).lower()}", actual=own.get(field, "not set"))
    drop = (own.get("capabilities") or {}).get("drop") or []
    if "ALL" not in drop:
        raise Fail(f"The container of {name} keeps capabilities that it does not need: its securityContext drops {', '.join(drop) or 'none of them'}. "
                   + ("The word has to be written in capital letters. " if "all" in map(str.lower, drop) else "") + end,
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


def _level_says() -> str:
    """What the level restricted has against the pods that run now, in the cluster's own words, or nothing. A dry run of the label looks at them only when the label would change: once it is
    set, the same command is silent whatever runs. So this one asks for the level in another version than the label has."""
    has = need("namespace", "busboard", ns=None)["metadata"].get("labels", {}).get(f"{LABEL}-version", "latest")
    minor = re.sub(r"\D", "", json.loads(kubectl("version", "-o", "json", check=True).stdout)["serverVersion"]["minor"])
    r = kubectl("label", "--dry-run=server", "--overwrite", "ns", "busboard", f"{LABEL}=restricted", f"{LABEL}-version={f'v1.{minor}' if has == 'latest' else 'latest'}", check=True)
    return "\n".join(line for line in r.stderr.splitlines() if "Warning" in line)


def _loose(pod: dict) -> bool:
    """Does this pod miss one of the settings that restricted asks for?"""
    whole = pod["spec"].get("securityContext") or {}
    for c in pod["spec"].get("initContainers", []) + pod["spec"]["containers"]:
        own = c.get("securityContext") or {}
        if (own.get("allowPrivilegeEscalation") is not False or "ALL" not in ((own.get("capabilities") or {}).get("drop") or [])
                or own.get("runAsNonRoot", whole.get("runAsNonRoot")) is not True or not (own.get("seccompProfile") or whole.get("seccompProfile"))):
            return True
    return False


def restricted_namespace(here: str) -> str:
    _hardened("api")
    _hardened("feed")
    labels = need("namespace", "busboard", ns=None)["metadata"].get("labels", {})
    if labels.get(LABEL) != "restricted":
        others = [k.rsplit("/", 1)[1] for k in ("pod-security.kubernetes.io/warn", "pod-security.kubernetes.io/audit") if labels.get(k)]
        raise Fail("Both Deployments are hardened, and the namespace busboard does not refuse careless pods yet: "
                   + (f"its label {LABEL} says {labels[LABEL]}. " if labels.get(LABEL) else
                      f"it has a label for {' and '.join(others)}, which only reports. " if others else f"it {label_slip(labels, {LABEL: 'restricted'})}. ")
                   + "Correct it in k8s/namespace.yaml and apply the folder.", expected=f"{LABEL}=restricted", actual=labels.get(LABEL, "no such label"))
    until = time.time() + 130                                     # pressed directly after apply: the old pods are still being replaced
    for kind in ("deployment", "statefulset"):
        for obj in items(kind):
            wait_rollout(kind, obj["metadata"]["name"], timeout=max(15, int(until - time.time())))
    until = time.time() + 40
    while (said := _level_says()) and time.time() < until and any(p["metadata"].get("deletionTimestamp") for p in items("pods")):
        time.sleep(2)                                             # a pod that is just ending still counts
    if said:
        found = [p["metadata"] | {"job": p["metadata"].get("labels", {}).get("batch.kubernetes.io/job-name")} for p in items("pods") if _loose(p)]
        jobs = sorted({m["job"] for m in found if m["job"]})
        parts = sorted({m.get("labels", {}).get("app.kubernetes.io/component") for m in found if not m["job"]} & FOLDER)
        extra = sorted(m["name"] for m in found if not m["job"] and m.get("labels", {}).get("app.kubernetes.io/component") not in FOLDER)
        why = (f" {', '.join(parts)} still run{'s' if len(parts) == 1 else ''} with Docker's ordinary rights: apply the whole folder k8s/ and wait for its rollouts." if parts else "") + (
            f" The finished Job{'s' if len(jobs) > 1 else ''} {', '.join(jobs)} left pods behind that would not pass: delete all Jobs, then apply the folder, which runs them again." if jobs else "") + (
            f" The pod {extra[0]} is none of this folder's. Was it a try of your own? Then delete it, or what made it." if extra else "")
        raise Fail(f"The label is there, and some pods of busboard would be refused if they were made today.{why}", expected="every pod passes the level restricted", actual=said[-300:])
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
    """A hardened Deployment or StatefulSet with these containers (image; limits, or limit: False for none), as JSON for a server dry run."""
    cs = [{"name": f"c{i}", "image": c["image"],
           "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
           "resources": {"requests": {"cpu": "10m", "memory": "16Mi"}, **({"limits": c.get("limits", {"memory": "32Mi"})} if c.get("limit", True) else {})}}
          for i, c in enumerate(containers)]
    spec = {"replicas": 1, "selector": {"matchLabels": {"labbox.check": "1"}}, "template": {
        "metadata": {"labels": {"labbox.check": "1"}},
        "spec": {"securityContext": {"runAsNonRoot": True, "runAsUser": 65534, "seccompProfile": {"type": "RuntimeDefault"}}, "containers": cs}}}
    if kind == "StatefulSet":
        spec["serviceName"] = "labbox-check"
    return json.dumps({"apiVersion": "apps/v1", "kind": kind, "metadata": {"name": "labbox-check-guardrail", "namespace": ns}, "spec": spec})


def _refused(manifest: str, want: bool = True, until: float = 0) -> tuple[bool, str]:
    """Is this manifest refused by the policy? What the API server says. Until a moment after an apply the old version of a policy may still answer: it asks again until then."""
    while True:
        r = kubectl("create", "--dry-run=server", "-f", "-", stdin=manifest)
        said = "\n".join(ln for ln in (r.stderr or r.stdout).splitlines() if not ln.startswith("Warning")).strip()
        no = r.returncode != 0 and POLICY in said
        if no == want or time.time() >= until:
            return no, said
        time.sleep(1)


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
    second = {"app.kubernetes.io/part-of": "busboard", "kubernetes.io/metadata.name": "busboard-staging"}
    if not all(chosen((m or {}).get("namespaceSelector"), second) for m in (b.get("matchResources"), pol["spec"].get("matchConstraints"))):
        raise Fail("Your rules should count in every namespace with the label app.kubernetes.io/part-of: busboard, also in a second one that somebody makes tomorrow, such as busboard-staging. "
                   "The namespaceSelector looks for something else.", expected="namespaceSelector: the label app.kubernetes.io/part-of: busboard",
                   actual=json.dumps((b.get("matchResources") or {}).get("namespaceSelector") or (pol["spec"].get("matchConstraints") or {}).get("namespaceSelector")))
    ok = {"image": "busybox:1.37"}
    soon = time.time() + 20      # a new policy takes a few seconds to reach the API server's admission chain
    _refused(_workload("Deployment", [{"image": "busybox:latest"}]), until=soon)
    soon = time.time() + 8       # and so does a changed one
    cases = [("a Deployment with the image busybox:latest", "Deployment", [{"image": "busybox:latest"}]),
             ("a Deployment with the image busybox, without a tag", "Deployment", [{"image": "busybox"}]),
             ("a Deployment whose container has no memory limit", "Deployment", [{**ok, "limit": False}]),
             ("a Deployment whose container has a CPU limit and no memory limit", "Deployment", [{**ok, "limits": {"cpu": "100m"}}]),
             ("a Deployment whose second container has the image busybox:latest", "Deployment", [ok, {"image": "busybox:latest"}]),
             ("a Deployment whose second container has no memory limit", "Deployment", [ok, {**ok, "limit": False}]),
             ("a StatefulSet with the image busybox:latest", "StatefulSet", [{"image": "busybox:latest"}])]
    kinds = [r for rule in (pol["spec"].get("matchConstraints") or {}).get("resourceRules") or [] for r in rule.get("resources") or []]
    for what, kind, containers in cases:
        no, said = _refused(_workload(kind, containers), until=soon)
        if not no:
            blind = f" It looks at {' and '.join(kinds)} only." if kinds and not set(kinds) & {kind.lower() + "s", "*", "*/*"} else ""
            raise Fail(f"Check offered {what} in busboard, and {POLICY} let it pass.{blind}", expected="refused", actual=said[-200:] or "accepted")
        if "resulted in error" in said:
            raise Fail(f"Check offered {what}. It was refused, but only because the rule itself stopped with an error, so nobody learns what is wrong. "
                       + ("This name has no colon, so there is no second part to look at. Ask with contains(':') first." if "index out of bounds" in said else
                          "Ask with has(...) whether a field is there before you use it."), expected="refused, with your message", actual=said[-260:])
        if "failed expression:" in said:
            raise Fail(f"Check offered {what}. It was refused, and the person who sent it reads only the rule's own code, `failed expression: ...`. Give each condition a message that says what to do.",
                       expected="denied request: your message", actual=said[-260:])
    r = kubectl("set", "image", "deployment/api", "*=busboard-api:latest", "-n", "busboard", "--dry-run=server")
    if r.returncode == 0 or POLICY not in r.stderr:
        raise Fail("Check asked for the image busboard-api:latest in the Deployment api, which exists already, and nothing refused the change. Which operations "
                   "does the policy look at?", expected="refused", actual=(r.stderr or r.stdout).strip()[-200:])
    r = kubectl("delete", "deployment", "api", "-n", "busboard", "--dry-run=server")
    if POLICY in r.stderr:
        raise Fail("With your policy nobody can delete a Deployment in busboard any more: it also judges a DELETE, and there the object that it wants to read "
                   "does not exist. The task asks for two operations: new, and changed.", expected="a delete is no business of the policy", actual=r.stderr.strip()[-200:])
    no, said = _refused(_workload("Deployment", [ok, ok]), want=False, until=soon)
    if no:
        raise Fail("Check offered a Deployment with two containers, each with the image busybox:1.37 and a memory limit. It follows both rules, and it was refused: a rule is too strict.",
                   expected="accepted", actual=said[-260:])
    r = kubectl("get", "deployment", "api", "-n", "busboard", "-o", "json")
    r = kubectl("replace", "--dry-run=server", "-f", "-", stdin=r.stdout)
    if r.returncode != 0 and POLICY in r.stderr:
        raise Fail("The API as it runs would be refused by your policy: a rule is too strict.", expected="accepted", actual=r.stderr.strip()[-260:])
    no, said = _refused(_workload("Deployment", [{"image": "busybox:latest"}], ns="default"), want=False, until=soon)
    if no:
        raise Fail("The policy also counts in the namespace default. It is meant for namespaces with the label app.kubernetes.io/part-of: busboard: the "
                   "binding's matchResources chooses them.", expected="only Busboard's namespaces", actual="refused in default, too")
    odd, _ = _refused(_workload("Deployment", [{"image": "latest-arrivals:1.0"}]), want=False)
    more = (" (One thing to know: it would refuse an image called latest-arrivals:1.0, too, because it looks for the word anywhere. endsWith(':latest') asks about the tag alone.)" if odd else "")
    return "busboard-guardrails refuses missing or latest tags and missing memory limits before anything runs, and lets good manifests through." + more
