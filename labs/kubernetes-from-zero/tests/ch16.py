"""Chapter 16: the deployer robot's Role, the read-only dispatcher with its own kubeconfig, and pods without tokens."""
import os

from common import Fail, get, items, kubectl, need

DEPLOYER = "system:serviceaccount:busboard:deployer"


def _can(verb_resource: str, who: str, ns: str = "busboard") -> bool:
    args = ["auth", "can-i", *verb_resource.split(), f"--as={who}"]
    args += ["-n", ns] if ns else []
    return kubectl(*args).stdout.strip() == "yes"


def deployer_role(here: str) -> str:
    need("serviceaccount", "deployer", how="Apply k8s/deployer.yaml.")
    need("rolebinding", "deployer", how="Add the RoleBinding to k8s/deployer.yaml.")
    want_yes = ["patch deployments", "get pods"]
    want_no = ["get secrets", "delete deployments", "create pods"]
    missing = [v for v in want_yes if not _can(v, DEPLOYER)]
    if missing:
        raise Fail("The deployer cannot do what it needs.", expected=f"yes for: {want_yes}", actual=f"no for: {missing}")
    extra = [v for v in want_no if _can(v, DEPLOYER)]
    if _can("delete namespaces", DEPLOYER, ns=""):
        extra.append("delete namespaces")
    if extra:
        raise Fail("The deployer may do more than it needs. Least privilege: patch Deployments, read pods, nothing else.",
                   expected="no", actual=f"yes for: {extra}")
    return "The deployer can roll out Deployments and read pods, and nothing else: no Secrets, no deleting."


def dispatcher_no_tokens(here: str) -> str:
    sa = need("serviceaccount", "default", how="")
    if sa.get("automountServiceAccountToken") is not False:
        raise Fail("The default ServiceAccount in busboard still mounts an API token into every pod.",
                   expected="automountServiceAccountToken: false", actual=sa.get("automountServiceAccountToken"))
    with_token = []
    for p in items("pods"):
        if p["status"].get("phase") != "Running" or p["metadata"].get("labels", {}).get("labbox.check") == "1":
            continue
        if p["metadata"].get("deletionTimestamp"):  # on its way out after a restart
            continue
        if any(v.get("name", "").startswith("kube-api-access") for v in p["spec"].get("volumes", [])):
            with_token.append(p["metadata"]["name"])
    if with_token:
        raise Fail("These running pods still carry an API token: they were started before the change. Restart them "
                   "(kubectl rollout restart).", expected="no tokens", actual=with_token)
    path = os.path.join(here, "dispatcher.kubeconfig")
    if not os.path.isfile(path):
        raise Fail("16-rbac/dispatcher.kubeconfig does not exist yet. Run make-kubeconfig.sh.")
    who = kubectl("--kubeconfig", path, "auth", "whoami", "-o", "jsonpath={.status.userInfo.username}")
    if who.stdout.strip() != "system:serviceaccount:busboard:dispatcher":
        raise Fail("dispatcher.kubeconfig does not sign in as the dispatcher (an expired token? Tokens last 24 hours: run "
                   "make-kubeconfig.sh again).", expected="system:serviceaccount:busboard:dispatcher", actual=(who.stdout or who.stderr).strip()[:150])
    pods = kubectl("--kubeconfig", path, "get", "pods", "-n", "busboard")
    if pods.returncode != 0:
        raise Fail("The dispatcher cannot list pods in busboard. Is the RoleBinding dispatcher-view applied?", actual=pods.stderr.strip()[:200])
    secrets = kubectl("--kubeconfig", path, "get", "secrets", "-n", "busboard")
    if secrets.returncode == 0 or "Forbidden" not in secrets.stderr:
        raise Fail("The dispatcher can read Secrets. It should see everything except Secrets: the built-in view role.",
                   expected="Forbidden", actual=(secrets.stderr or secrets.stdout).strip()[:150])
    return "The dispatcher sees Busboard and changes nothing; Busboard's pods no longer carry an API token at all."
