"""Chapter 21: Busboard from one Kustomize base, production pinned and applied, a setting rolled out by its hash."""
import json
import os
import re
import subprocess
import time

from common import Fail, get, http_get, need, wait_rollout


def _build(path: str) -> list[dict]:
    r = subprocess.run(["kubectl", "kustomize", path], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise Fail(f"`kubectl kustomize {os.path.basename(os.path.dirname(path))}/{os.path.basename(path)}` fails.",
                   actual=r.stderr.strip()[-250:])
    # kustomize prints YAML; kubectl's client-side dry run turns it into JSON without touching the cluster.
    j = subprocess.run(["kubectl", "create", "--dry-run=client", "-o", "json", "-f", "-"], input=r.stdout,
                       capture_output=True, text=True, timeout=60)
    if j.returncode != 0:
        raise Fail("The overlay renders, but not as valid Kubernetes objects.", actual=j.stderr.strip()[-250:])
    objs, dec, text, i = [], json.JSONDecoder(), j.stdout, 0
    while i < len(text):  # one JSON object per resource, back to back
        while i < len(text) and text[i].isspace():
            i += 1
        if i >= len(text):
            break
        obj, i = dec.raw_decode(text, i)
        objs += obj.get("items", [obj])
    return objs


def overlays_build(here: str) -> str:
    prod = _build(os.path.join(here, "overlays", "prod"))
    workloads = {o["metadata"]["name"]: o for o in prod if o["kind"] in ("Deployment", "StatefulSet")}
    if set(workloads) != {"api", "cache", "feed", "web", "db"}:
        raise Fail("The prod overlay should render Busboard's five workloads.", expected=["api", "cache", "db", "feed", "web"], actual=sorted(workloads))
    images = [c["image"] for o in workloads.values() for c in o["spec"]["template"]["spec"]["containers"]]
    loose = [i for i in images if ":" not in i or i.endswith(":latest")]
    if loose:
        raise Fail("Some images in the prod overlay have no pinned tag.", expected="busboard-api:1.3.0, ...", actual=loose)
    if workloads["api"]["spec"].get("replicas") != 2:
        raise Fail("The prod overlay should run two API copies.", expected=2, actual=workloads["api"]["spec"].get("replicas"))
    cms = [o["metadata"]["name"] for o in prod if o["kind"] == "ConfigMap"]
    if not any(re.fullmatch(r"busboard-config-[a-z0-9]{10}", n) for n in cms):
        raise Fail("The prod overlay should generate busboard-config with a hash suffix.", expected="busboard-config-<hash>", actual=cms)
    staging = _build(os.path.join(here, "overlays", "staging"))
    if {o["metadata"].get("namespace") for o in staging if o["kind"] == "Deployment"} != {"busboard-staging"}:
        raise Fail("The staging overlay should put everything in the namespace busboard-staging.")
    return "One base, two environments: production renders five workloads, pinned images, two API copies and a hashed ConfigMap."


def apply_prod(here: str) -> str:
    d = need("deployment", "api")
    refs = [e.get("configMapRef", {}).get("name", "") for e in d["spec"]["template"]["spec"]["containers"][0].get("envFrom", [])]
    gen = [r for r in refs if re.fullmatch(r"busboard-config-[a-z0-9]{10}", r)]
    if not gen:
        raise Fail("The running API does not use a generated busboard-config-<hash>: apply the prod overlay with kubectl apply -k.",
                   expected="busboard-config-<hash>", actual=refs)
    cm = get("configmap", gen[0]) or {}
    if cm.get("data", {}).get("BOARD_REFRESH_S") != "3":
        raise Fail("The API's ConfigMap does not have the new refresh time yet. Change BOARD_REFRESH_S to 3 in the base and apply "
                   "the prod overlay again.", expected="3", actual=cm.get("data", {}).get("BOARD_REFRESH_S"))
    wait_rollout("deployment", "api", timeout=180)
    for _ in range(10):
        code, body = http_get("http://127.0.0.1/api/config", headers={"Host": "board.varunpur.local"}, wait=10)
        if '"refresh_s":3' in body.replace(" ", ""):
            return f"Changing one setting made a new {gen[0]}, and the API rolled out by itself to use it."
        time.sleep(2)
    raise Fail("The API still answers with the old refresh time.", expected='"refresh_s": 3', actual=body[:80])
