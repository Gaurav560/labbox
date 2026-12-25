"""Chapter 0: Busboard's API as a bare pod, and the pod's two Docker containers."""
import calendar
import os
import re
import subprocess
import time

from common import Fail, answers, get, image_exists, image_name, is_ready, items, kubectl, pod_problem, settled

IMAGE = "busboard-api:1.1.0"
HOW = ("Build the images with `bash /workspace/busboard/build.sh`, then `cd /workspace/00-first-pod && kubectl apply -f "
       "api-pod.yaml`.")


def _pod() -> dict:
    pod = get("pod", "api-solo", ns="default")
    if pod is None:
        other = next((p["metadata"]["namespace"] for p in items("pods", ns=None) if p["metadata"]["name"] == "api-solo"), "")
        if other:
            raise Fail(f"There is a pod api-solo, but it is in the namespace {other}. The pod of this chapter belongs in the namespace default: apply "
                       "api-pod.yaml without `-n`." + (" (Chapter 1 moves it to busboard later.)" if other == "busboard" else ""),
                       expected="api-solo in the namespace default", actual=f"api-solo in the namespace {other}")
        raise Fail(f"There is no pod named api-solo in the default namespace yet. {HOW}", expected="pod/api-solo", actual="none")
    return pod


def _not_running(pod: dict) -> str:
    """What keeps api-solo from running, and what to do about it."""
    waits = next((c["state"]["waiting"] for c in pod["status"].get("containerStatuses", []) if "waiting" in c.get("state", {})), {})
    if waits.get("reason") == "ErrImageNeverPull" and not image_exists(IMAGE):
        return (f"api-solo cannot start: this machine's Docker has no image {IMAGE} yet. Build it with `bash /workspace/busboard/build.sh`. The pod then starts by "
                "itself within a minute: `kubectl get pod api-solo` shows it.")
    last = next((c["lastState"]["terminated"] for c in pod["status"].get("containerStatuses", []) if "terminated" in c.get("lastState", {})), {})
    if waits.get("reason") == "CrashLoopBackOff" and last.get("exitCode") == 137:
        pause = re.search(r"back-off (\w+)", waits.get("message", ""))
        return ("api-solo's container was killed several times in a row, so the kubelet waits longer before each new start"
                + (f" ({pause.group(1)} now)" if pause else "") + ". Wait until `kubectl get pod api-solo` says 1/1 and Running, then press Check again.")
    return f"api-solo is not running: {pod_problem(pod)}. `kubectl describe pod api-solo` shows why."


def api_pod(here: str) -> str:
    pod = _pod()
    c = pod["spec"]["containers"][0]
    if image_name(c.get("image")) != IMAGE:
        raise Fail("api-solo's container runs the wrong image. It must be the one build.sh made: name and tag.",
                   expected=IMAGE, actual=c.get("image"))
    policy = c.get("imagePullPolicy")
    if policy != "Never":
        why = ("With IfNotPresent this pod starts too, because the image is on this machine now. But the task asks for the "
               "policy that never downloads: if the image were missing, the pod should say so at once, not go looking for "
               "it on Docker Hub." if policy == "IfNotPresent" else
               "With Always, Kubernetes asks Docker Hub for busboard-api at every start, and it is not there: the image is "
               "on this machine only. The task asks for the policy that never downloads.")
        raise Fail(f"{why} Most of a pod cannot be changed: delete it, then apply the file again.",
                   expected="imagePullPolicy: Never", actual=f"imagePullPolicy: {policy}")
    pod = settled("api-solo", "default") or pod
    if not is_ready(pod):
        raise Fail(_not_running(pod), expected="Running", actual=pod_problem(pod))
    probe = 'import urllib.request as u; print(u.urlopen("http://127.0.0.1:8080/health", timeout=3).status)'
    patience = time.time() + 60
    while time.time() < patience:
        r = kubectl("exec", "api-solo", "-n", "default", "-c", c["name"], "--", "python", "-c", probe, timeout=30)
        if r.stdout.strip() == "200":
            return "Busboard's API runs as a pod, from an image Kubernetes found on this machine's own Docker."
        time.sleep(1)
    raise Fail("api-solo runs, but nothing answers on port 8080 inside it. `kubectl logs api-solo` shows what the app did.",
               expected="/health answers 200", actual=(r.stderr or r.stdout).strip()[-160:])


def _machine_restarted_since(pod: dict) -> bool:
    """Was this machine stopped and started after the pod was made? That replaces every pod's pause container too."""
    up = subprocess.run(["ps", "-o", "etimes=", "-p", "1"], capture_output=True, text=True).stdout.strip()
    made = calendar.timegm(time.strptime(pod["metadata"]["creationTimestamp"], "%Y-%m-%dT%H:%M:%SZ"))
    return up.isdigit() and made < time.time() - int(up)


def _restarts(pod: dict) -> int:
    return max((s.get("restartCount", 0) for s in pod["status"].get("containerStatuses", [])), default=0)


def _container_ended(pod: dict) -> bool:
    """Does Docker have a container of this pod that has ended (and that is not the pause container)? The kubelet starts the next one a moment later."""
    r = subprocess.run(["docker", "ps", "-a", "--filter", f"name=_{pod['metadata']['uid']}_", "--filter", "status=exited", "--format", "{{.Names}}"],
                       capture_output=True, text=True)
    return any(not n.startswith("k8s_POD_") for n in r.stdout.split())


def kill_and_pause(here: str) -> str:
    pod = _pod()
    restarts, patience = _restarts(pod), time.time() + 90
    while restarts < 1 and _container_ended(pod) and time.time() < patience:
        time.sleep(2)
        pod = _pod()
        restarts = _restarts(pod)
    if restarts < 1 and pod["status"].get("phase") != "Running":
        raise Fail("The pod api-solo does not run yet, so there is no container to kill. First comes the task before this one; its message says what is missing.",
                   expected="a running pod, and then 1 restart", actual=pod_problem(pod))
    if restarts < 1:
        raise Fail("api-solo has never restarted. Kill its app container with `docker kill` (the k8s_api_api-solo... one, "
                   "not the pause container) and watch Kubernetes start it again. A pod that you deleted and applied again "
                   "is a new pod and counts from 0.", expected="1 restart or more", actual=restarts)
    r = subprocess.run(["docker", "ps", "--filter", "name=k8s_POD_api-solo_default", "--format", "{{.Names}} {{.Image}}"],
                       capture_output=True, text=True)
    name, real = (r.stdout.split() + ["", ""])[:2]
    if not real:
        raise Fail(f"api-solo has no pause container at this moment, so its pod does not run. {_not_running(pod)}", expected="a running pod", actual="no k8s_POD_api-solo... in docker ps")
    replaced = not name.endswith("_0") and name != ""
    if replaced and not _machine_restarted_since(pod):
        raise Fail("The pause container was killed too: its name now ends in _1 or higher. Without it the pod lost its "
                   "network, so Kubernetes replaced everything in it. Delete api-solo, apply api-pod.yaml again, and kill "
                   "only the container whose name starts with k8s_api_.", expected="k8s_POD_..._0", actual=name)
    given = answers(os.path.join(here, "answers.txt")).get("pause_image", "")
    if not given:
        raise Fail("answers.txt has no value after pause_image: yet. `docker ps` shows it in the IMAGE column of the "
                   "k8s_POD_api-solo... container.", expected="an image with its tag", actual="empty")
    if image_name(given) == image_name(real).rpartition(":")[0]:
        raise Fail("The name of the image is right, and its tag is missing. Copy the whole entry from the IMAGE column of `docker ps`, with the colon and what stands behind it.",
                   expected="the name, a colon and the tag", actual=given)
    if image_name(given) != image_name(real):
        raise Fail("That is not the image of api-solo's pause container. `docker ps --filter name=_api-solo_` lists both "
                   "of the pod's containers; the IMAGE column of the k8s_POD_... one is the answer, with its tag.",
                   expected="the IMAGE column of k8s_POD_api-solo...", actual=given)
    again = f"The kubelet started the API's container again ({restarts} restart{'s' if restarts > 1 else ''})"
    if replaced:
        return f"{again}. (Your machine was restarted since, so the pause container, {real}, is a new one as well.)"
    return f"{again}, and the pause container ({real}) held the pod's network while it did."
