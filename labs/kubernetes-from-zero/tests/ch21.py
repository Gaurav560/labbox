"""Chapter 21: Busboard from one Kustomize base, production pinned and applied, a setting rolled out by its hash."""
import json
import os
import re
import subprocess
import time

from common import Fail, get, http_get, need, wait_rollout

HASHED = r"busboard-config-[a-z0-9]{10}"
PINNED = {"api": "busboard-api:1.3.0", "feed": "busboard-feed:2.2", "web": "busboard-web:1.1.0"}


def _build(path: str) -> list[dict]:
    where = f"21-kustomize/{os.path.basename(os.path.dirname(path))}/{os.path.basename(path)}"
    r = subprocess.run(["kubectl", "kustomize", path], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        said = r.stderr.strip()[-300:]
        why = " The base does not generate the ConfigMap that this overlay wants to change." if "cannot merge or replace" in said else ""
        raise Fail(f"`kubectl kustomize {where}` stops with an error.{why}", expected="the finished manifests", actual=said)
    # kustomize prints YAML; kubectl's client-side dry run turns it into JSON without touching the cluster.
    j = subprocess.run(["kubectl", "create", "--dry-run=client", "-o", "json", "-f", "-"], input=r.stdout,
                       capture_output=True, text=True, timeout=60)
    if j.returncode != 0:
        raise Fail(f"{where} renders, but not as valid Kubernetes objects.", expected="valid manifests", actual=j.stderr.strip()[-250:])
    objs, dec, text, i = [], json.JSONDecoder(), j.stdout, 0
    while i < len(text):  # one JSON object per resource, back to back
        while i < len(text) and text[i].isspace():
            i += 1
        if i >= len(text):
            break
        obj, i = dec.raw_decode(text, i)
        objs += obj.get("items", [obj])
    return objs


def _workloads(objs: list[dict]) -> dict[str, dict]:
    return {o["metadata"]["name"]: o for o in objs if o["kind"] in ("Deployment", "StatefulSet")}


def overlays_build(here: str) -> str:
    prod = _build(os.path.join(here, "overlays", "prod"))
    cms = {o["metadata"]["name"]: o.get("data", {}) for o in prod if o["kind"] == "ConfigMap"}
    config = next((d for n, d in cms.items() if re.fullmatch(HASHED, n)), None)
    if config is None:
        raise Fail("Kustomize generates no busboard-config yet. It is a job for base/kustomization.yaml.", expected="busboard-config-<hash>", actual=sorted(cms) or "no ConfigMap")
    for key, want in (("BOARD_CITY", ("Varunpur",)), ("BOARD_REFRESH_S", ("5", "3")), ("LOG_FORMAT", ("json",))):   # 3: the second task has begun
        if config.get(key) not in want:
            raise Fail(f"The generated busboard-config has another value for {key} than the task says.", expected=f"{key}={want[0]}", actual=config.get(key, "not there"))
    web = next((d for n, d in cms.items() if re.fullmatch(r"web-config-[a-z0-9]{10}", n)), None)
    if web is None or "server" not in web.get("default.conf", ""):
        raise Fail("Kustomize does not make web-config from the file default.conf yet (base/kustomization.yaml).", expected="web-config-<hash> with default.conf in it",
                   actual=(f"web-config with {sorted(web)}" if web is not None else sorted(cms)))
    workloads = _workloads(prod)
    if set(workloads) != {"api", "cache", "feed", "web", "db"}:
        raise Fail("The overlay prod should render Busboard's five workloads.", expected=["api", "cache", "db", "feed", "web"], actual=sorted(workloads))
    for name, want in PINNED.items():
        got = workloads[name]["spec"]["template"]["spec"]["containers"][0]["image"]
        if got != want:
            raise Fail(f"In production, {name} should run {want}. The overlay's list of images decides that (overlays/prod/kustomization.yaml).", expected=want, actual=got)
    if workloads["api"]["spec"].get("replicas") != 2:
        raise Fail("The overlay prod should run two copies of api.", expected=2, actual=workloads["api"]["spec"].get("replicas", "not set"))
    staging = _build(os.path.join(here, "overlays", "staging"))
    if {o["metadata"].get("namespace") for o in staging if o["kind"] == "Deployment"} != {"busboard-staging"}:
        raise Fail("The overlay staging should put everything into the namespace busboard-staging.", expected="busboard-staging",
                   actual=sorted({str(o["metadata"].get("namespace")) for o in staging if o["kind"] == "Deployment"}))
    return "One base, two environments: production renders five workloads with fixed versions, two API copies and settings with a hash in their name."


def apply_prod(here: str) -> str:
    d = need("deployment", "api")
    refs = [e.get("configMapRef", {}).get("name", "") for e in d["spec"]["template"]["spec"]["containers"][0].get("envFrom", [])]
    gen = [r for r in refs if re.fullmatch(HASHED, r)]
    if not gen:
        raise Fail("The running API still reads the ConfigMap that you made by hand in chapter 5. Apply the overlay prod with `kubectl apply -k`.",
                   expected="busboard-config-<hash>", actual=refs)
    value = (get("configmap", gen[0]) or {}).get("data", {}).get("BOARD_REFRESH_S")
    if value != "3":
        planned = [o.get("data", {}).get("BOARD_REFRESH_S") for o in _build(os.path.join(here, "overlays", "prod")) if o["kind"] == "ConfigMap" and "BOARD_REFRESH_S" in o.get("data", {})]
        raise Fail("The API still runs with the old refresh time. " + ("Your files say 3 already: apply the overlay prod again." if planned == ["3"] else
                   "Change it to 3 in base/kustomization.yaml, then apply the overlay prod again."), expected="BOARD_REFRESH_S=3", actual=f"BOARD_REFRESH_S={value}")
    wait_rollout("deployment", "api", timeout=180)
    for _ in range(10):
        code, body = http_get("http://127.0.0.1/api/config", headers={"Host": "board.varunpur.local"}, wait=10)
        if '"refresh_s":3' in body.replace(" ", ""):
            return f"One changed setting made a new ConfigMap, {gen[0]}, and the API rolled out by itself to use it."
        time.sleep(2)
    raise Fail("The API's pods have the new ConfigMap, and the board still gets the old refresh time.", expected='"refresh_s": 3', actual=f"{code} {body[:80]}")
