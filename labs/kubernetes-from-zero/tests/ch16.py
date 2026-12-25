"""Chapter 16: the deployer robot's Role, the read-only dispatcher with its own kubeconfig, and pods without tokens."""
import os
import re
import time

from common import Fail, get, items, kubectl, need

DEPLOYER = "system:serviceaccount:busboard:deployer"
NOBODY = "system:serviceaccount:busboard:labbox-nobody"      # an account that nobody has made: what it may do, every account may
WORK = {"deployments": ("get list watch patch", "apps"), "pods": ("get list", "")}      # what the deployer's work needs: verbs, group


def _can(verb_resource: str, who: str, ns: str = "busboard") -> bool:
    args = ["auth", "can-i", *verb_resource.split(), f"--as={who}"]
    args += ["-n", ns] if ns else []
    return kubectl(*args).stdout.strip() == "yes"


def _verbs(who: str, resource: str, verbs: str, ns: str = "busboard") -> list[str]:
    """Those of the verbs that this identity may do."""
    return [v for v in verbs.split() if _can(f"{v} {resource}", who, ns)]


def _rights(who: str) -> set[str]:
    """Everything this identity may do in busboard, as `verb resource`, from the table that `kubectl auth can-i --list` prints."""
    out = set()
    for line in kubectl("auth", "can-i", "--list", "--no-headers", "-n", "busboard", f"--as={who}").stdout.splitlines():
        m = re.match(r"(\S*)\s+\[(.*?)\]\s+\[(.*?)\]\s+\[(.*?)\]\s*$", line)
        if m:
            what, urls, names, verbs = m.groups()
            out |= {f"{v} {what or urls}{' ' + names if names else ''}" for v in verbs.split()}
    return out


def _is(subject: dict, account: str) -> bool:
    """Does this subject of a binding mean the ServiceAccount of busboard? Its user name, system:serviceaccount:busboard:..., says the same."""
    if subject.get("kind") == "User":
        return subject.get("name") == f"system:serviceaccount:busboard:{account}"
    return (subject.get("kind"), subject.get("name"), subject.get("namespace", "busboard")) == ("ServiceAccount", account, "busboard")


def _binding(name: str, account: str, how: str) -> dict:
    """The RoleBinding of this name in busboard, which has to name this account and nobody else."""
    if get("rolebinding", name) is None and get("clusterrolebinding", name, ns=None) is not None:
        raise Fail(f"There is a ClusterRoleBinding {name}, and no RoleBinding of this name. A ClusterRoleBinding gives its rights in every namespace, and this task is about busboard "
                   f"only. Delete it (`kubectl delete clusterrolebinding {name}`), make it a RoleBinding in the namespace busboard, and apply the file.",
                   expected=f"RoleBinding busboard/{name}", actual=f"ClusterRoleBinding {name}")
    rb = need("rolebinding", name, how=how)
    subjects = rb.get("subjects") or []
    seen = [f"{s.get('kind')} {s.get('namespace', '') + '/' if s.get('namespace') else ''}{s.get('name')}" for s in subjects]
    if not any(_is(s, account) for s in subjects):
        raise Fail(f"The RoleBinding {name} does not name the ServiceAccount {account} of busboard among its subjects.",
                   expected=f"ServiceAccount busboard/{account}", actual=seen or "no subjects")
    if not all(_is(s, account) for s in subjects):
        raise Fail(f"The RoleBinding {name} gives the same rights to somebody else, too. The task is about the ServiceAccount {account} alone.",
                   expected=f"one subject, busboard/{account}", actual=seen)
    return rb


def _second_binding(account: str, name: str) -> str:
    """The other bindings that name this account, as a sentence with the commands that take them away, or nothing. An older one often outlives a corrected file."""
    more = [f"rolebinding {b['metadata']['name']} -n busboard" for b in items("rolebindings") if b["metadata"]["name"] != name and any(_is(s, account) for s in b.get("subjects") or [])]
    more += [f"clusterrolebinding {b['metadata']['name']}" for b in items("clusterrolebindings", ns=None) if any(_is(s, account) for s in b.get("subjects") or [])]
    if not more:
        return ""
    return (f" {'Another binding gives' if len(more) == 1 else f'{len(more)} other bindings give'} rights to the {account}, too, perhaps from an earlier version of your file: a corrected "
            f"file does not take {'it' if len(more) == 1 else 'them'} away. Delete {'it' if len(more) == 1 else 'them'}: " + ", ".join(f"`kubectl delete {x}`" for x in more[:3]) + ".")


def _why_not(role: dict, resource: str, group: str) -> str:
    """What the rules of this Role say about a resource that the identity may not use as it should."""
    where = f"in the group {group}" if group else "in the core group, whose name is an empty text"
    rules = role.get("rules") or []
    if not rules:
        return "The Role deployer in the cluster has no rules at all."
    if only := next((rule["resourceNames"] for rule in rules if resource in (rule.get("resources") or []) and rule.get("resourceNames")), None):
        return (f"Your rule counts only for the objects named {', '.join(only)} (resourceNames), and the deployer works with every one of the {resource}. A list names no object, so "
                "such a rule never allows it.")
    named = {r for rule in rules for r in rule.get("resources") or []}
    other = next((r for r in named if r != resource and r.lower().split(".")[0].rstrip("s") == resource.rstrip("s")), None)
    if resource not in named and other:
        return (f"One of your rules names {other}. A rule names its resources in the plural and in small letters, as the first column of "
                f"`kubectl api-resources` does: {resource}.")
    if resource not in named:
        return f"None of the rules names {resource}. They are {where}."
    if not any(resource in (rule.get("resources") or []) and group in (rule.get("apiGroups") or []) for rule in rules):
        return f"The rule looks for {resource} in another group. They are {where}."
    return "The rule names the resource and the group; compare its verbs with the list in the task."


def deployer_role(here: str) -> str:
    need("serviceaccount", "deployer", how="Apply k8s/deployer.yaml.")
    ref = _binding("deployer", "deployer", how="Add the RoleBinding to k8s/deployer.yaml, below the Role, and apply the file.").get("roleRef", {})
    if (ref.get("kind"), ref.get("name")) != ("Role", "deployer"):
        raise Fail("The RoleBinding deployer gives another role than the Role deployer. (A binding's roleRef cannot be changed: delete the "
                   "binding, then apply again.)", expected="Role deployer", actual=f"{ref.get('kind')} {ref.get('name')}")
    role = need("role", "deployer", how="Apply k8s/deployer.yaml.")
    for resource, (verbs, group) in WORK.items():
        lacks = [v for v in verbs.split() if v not in _verbs(DEPLOYER, resource, verbs)]
        if lacks:
            raise Fail(f"The deployer may not do everything it needs with {resource}: the answer is no for {', '.join(lacks)}. " + _why_not(role, resource, group),
                       expected=f"{verbs.replace(' ', ', ')} for {resource}", actual="no for: " + ", ".join(lacks))
    needed = {f"{v} {r}{'.' + group if group else ''}" for r, (verbs, group) in WORK.items() for v in verbs.split()}
    extra = sorted(_rights(DEPLOYER) - _rights(NOBODY) - needed)
    if _can("delete namespaces", DEPLOYER, ns=""):
        extra.append("delete namespaces")
    if extra:
        raise Fail("The deployer may do more than its work needs: " + ", ".join(extra[:5]) + ". The task allows six things and no more."
                   + (_second_binding("deployer", "deployer") or " Is there a verb or a resource too many in the rules, or a star?"),
                   expected="no", actual="yes for: " + ", ".join(extra[:12]) + (f" and {len(extra) - 12} more" if len(extra) > 12 else ""))
    return "The deployer can roll out Deployments and read pods, and nothing else: no Secrets, no deleting."


def _with_token() -> list[str]:
    """The running pods of busboard that carry an API token, without Check's own and without those on their way out."""
    return [p["metadata"]["name"] for p in items("pods") if p["status"].get("phase") == "Running" and not p["metadata"].get("deletionTimestamp")
            and p["metadata"].get("labels", {}).get("labbox.check") != "1" and any(v.get("name", "").startswith("kube-api-access") for v in p["spec"].get("volumes", []))]


def _still_rolling() -> bool:
    """Is a Deployment or a StatefulSet of busboard being replaced at this moment?"""
    for d in items("deployments,statefulsets"):
        st, want = d.get("status", {}), d["spec"].get("replicas", 1)
        if st.get("observedGeneration", 0) < d["metadata"].get("generation", 0) or st.get("updatedReplicas", 0) < want or st.get("replicas", 0) > want or st.get("readyReplicas", 0) < want:
            return True
    return False


def dispatcher_no_tokens(here: str) -> str:
    sa = need("serviceaccount", "default", how="")
    if sa.get("automountServiceAccountToken") is not False:
        raise Fail("The default ServiceAccount in busboard still gives an API token to every new pod. Its field automountServiceAccountToken decides "
                   "about that (k8s/default-sa.yaml).", expected="no tokens for new pods", actual=sa.get("automountServiceAccountToken", "the field is not set, which means yes"))
    patience = time.time() + 150
    while (with_token := _with_token()) and _still_rolling() and time.time() < patience:      # a restart that is under way replaces them
        time.sleep(3)
    if with_token:
        raise Fail(f"These running pods still carry an API token: {', '.join(sorted(with_token))}. They were started before the change. "
                   "Restart what they belong to (kubectl rollout restart).", expected="no tokens", actual=f"{len(with_token)} pods with a token")
    path = os.path.join(here, "dispatcher.kubeconfig")
    if not os.path.isfile(path):
        raise Fail("16-rbac/dispatcher.kubeconfig does not exist yet. The script make-kubeconfig.sh in the same folder makes it.",
                   expected="dispatcher.kubeconfig", actual="no such file")
    who = kubectl("--kubeconfig", path, "auth", "whoami", "-o", "jsonpath={.status.userInfo.username}")
    if who.stdout.strip() != "system:serviceaccount:busboard:dispatcher":
        raise Fail((f"dispatcher.kubeconfig signs in as somebody else, {who.stdout.strip()}. The script make-kubeconfig.sh writes this file for the dispatcher: run it again."
                    if who.returncode == 0 and who.stdout.strip() else
                    "dispatcher.kubeconfig does not sign in as the dispatcher (an expired token? Tokens last 24 hours: run make-kubeconfig.sh again)."),
                   expected="system:serviceaccount:busboard:dispatcher", actual=(who.stdout or who.stderr).strip()[:150])
    ref = _binding("dispatcher-view", "dispatcher", how="Add it to k8s/dispatcher.yaml and apply the file.").get("roleRef", {})
    if ref.get("kind") == "Role" and get("role", ref.get("name", "")) is None:
        raise Fail(f"The RoleBinding dispatcher-view names a Role {ref.get('name')}, and there is no such Role in busboard. The built-in ones are ClusterRoles. (A binding's roleRef cannot be "
                   "changed: delete the binding, then apply again.)", expected="kind: ClusterRole", actual=f"kind: Role, name: {ref.get('name')}")
    who = "system:serviceaccount:busboard:dispatcher"
    lacks = [r for r in ("pods", "deployments", "services", "configmaps") if not _can(f"list {r}", who)]
    if lacks:
        raise Fail("The dispatcher cannot see everything that Busboard runs: it may not list " + ", ".join(lacks) + ". Which ClusterRole does the "
                   "RoleBinding dispatcher-view name?", expected="may list pods, deployments, services, configmaps", actual="no for: " + ", ".join(lacks))
    if _can("get secrets", who):
        raise Fail("The dispatcher can read Secrets. The control room should see what runs, and no passwords: one of the built-in ClusterRoles is "
                   "exactly that." + _second_binding("dispatcher", "dispatcher-view"), expected="no", actual="yes for: get secrets")
    extra = [v for v in ("patch deployments", "delete pods", "create pods") if _can(v, who)]
    if extra:
        raise Fail("The dispatcher may change things: " + ", ".join(extra) + ". The control room only looks.", expected="no", actual="yes for: " + ", ".join(extra))
    if _can("list pods", who, ns="kube-system"):
        raise Fail("The dispatcher can look into other namespaces, too. A RoleBinding in busboard gives a ClusterRole there only; a ClusterRoleBinding gives "
                   "it everywhere." + _second_binding("dispatcher", "dispatcher-view"), expected="only busboard", actual="yes for: list pods in kube-system")
    pods = kubectl("--kubeconfig", path, "get", "pods", "-n", "busboard")
    if pods.returncode != 0:
        raise Fail("With dispatcher.kubeconfig, `kubectl get pods` fails.", expected="a list of pods", actual=pods.stderr.strip()[:200])
    return "The dispatcher sees Busboard and changes nothing; Busboard's pods no longer carry an API token at all."
