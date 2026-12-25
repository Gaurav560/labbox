"""Chapter 21: Busboard from one Kustomize base, production pinned and applied, a setting rolled out by its hash."""
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import time

from common import Fail, get, http_get, need, wait_rollout

HASHED = r"busboard-config-[a-z0-9]{10}"
PINNED = {"api": "busboard-api:1.3.0", "feed": "busboard-feed:2.2", "web": "busboard-web:1.1.0"}
ERRORS = {"cannot merge or replace": " The base does not generate the ConfigMap that this overlay wants to change.",      # what kustomize prints -> what to do
          "evalsymlink failure": " It looks for a file beside the kustomization.yaml that names it, and there is none. (default.conf lies in base/, and the generators belong there, too.)",
          "is not in or below": " Kustomize reads only files that lie beside the kustomization.yaml that names them, or below it. default.conf lies in base/, so its generator belongs there.",
          "KvPairSources.literals": " `literals` is a list: every setting has a dash in front and an equals sign inside, and no colon.",
          "invalid literal source": " Every setting under `literals` has an equals sign inside, and no colon.",
          "behavior must be merge or replace": " One ConfigMap is generated twice in the same place. Write all of its settings under one entry.",
          "does not match a config with the following GVK": " Under `replicas` stands the name of the Deployment, and not the name of the image.",
          "tab character": " There is a tab in the file. YAML wants spaces.",
          "unknown field": " There is no field of that name in this place. Compare the spelling and the indent with the library's two files."}


def _tip(said: str) -> str:
    """What to do about an error of kustomize, as one more sentence, or nothing."""
    if known := next((w for sign, w in ERRORS.items() if sign in said), ""):
        return known
    m = re.search(r"cannot unmarshal (\w+) into Go struct field (\S+) of type (\S+)", said)
    if not m:
        return ""
    got, field, wanted = m.group(1), m.group(2).split(".")[-1], m.group(3)
    if wanted.startswith("[]"):
        return (f" `{field}` is a list in this file: " + ("each entry begins with a dash." if wanted == "[]string" else "each entry begins with a dash and has a name, and its value stands on a line of its own below that.")
                + (" (In a Deployment, `replicas` is a number. Here it says which Deployment gets how many.)" if field == "replicas" else ""))
    if wanted == "string":
        return f" `{field}`: a text is wanted here, and what looks like a number needs quotes." if got in ("number", "bool") else ""
    return f" `{field}`: a number is wanted here, without quotes." if got == "string" else ""


def _build(path: str) -> list[dict]:
    where = f"21-kustomize/{os.path.basename(os.path.dirname(path))}/{os.path.basename(path)}"
    r = subprocess.run(["kubectl", "kustomize", path], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        said = re.sub(r"^.*must resolve to a file': ", "", r.stderr.strip(), flags=re.S)
        raise Fail(f"`kubectl kustomize {where}` stops with an error.{_tip(said)}", expected="the finished manifests", actual=said if len(said) <= 300 else "... " + said[-296:])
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


def _config(objs: list[dict], name: str = "busboard-config") -> tuple[str, dict]:
    """The generated ConfigMap of this name: its real name, with the hash, and its data."""
    return next(((o["metadata"]["name"], o.get("data", {})) for o in objs if o["kind"] == "ConfigMap" and re.fullmatch(name + r"-[a-z0-9]{10}", o["metadata"]["name"])), ("", {}))


def _with_another_base(here: str, overlay: str) -> dict[str, dict]:
    """The workloads of an overlay when the base says other versions and another number of copies: what stays the same is decided by the overlay itself. (Works on a copy, with
    one more folder between the overlay and the base.)"""
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "21-kustomize")
        shutil.copytree(here, copy)
        os.mkdir(os.path.join(copy, "labbox-base"))
        with open(os.path.join(copy, "labbox-base", "kustomization.yaml"), "w", encoding="utf-8") as out:
            out.write("apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\nresources:\n  - ../base\nreplicas:\n  - {name: api, count: 7}\nimages:\n"
                      + "".join(f"  - {{name: {image.split(':')[0]}, newTag: labbox}}\n" for image in PINNED.values()))
        for f in glob.glob(os.path.join(copy, "overlays", overlay, "[kK]ustomization*")):
            text = re.sub(r"\.\./\.\./base\b", "../../labbox-base", open(f, encoding="utf-8").read())
            with open(f, "w", encoding="utf-8") as out:
                out.write(text)
        return _workloads(_build(os.path.join(copy, "overlays", overlay)))


def overlays_build(here: str) -> str:
    prod = _build(os.path.join(here, "overlays", "prod"))
    cms = {o["metadata"]["name"]: o.get("data", {}) for o in prod if o["kind"] == "ConfigMap"}
    config = next((d for n, d in cms.items() if re.fullmatch(HASHED, n)), None)
    if config is None and "busboard-config" in cms:
        raise Fail("busboard-config is there, and its name has no hash, so a changed setting would not roll out by itself. Let a configMapGenerator in base/kustomization.yaml make it (not a file of its own, "
                   "and without disableNameSuffixHash).", expected="busboard-config-<hash>", actual=sorted(cms))
    if config is None:
        secret = any(o["kind"] == "Secret" and o["metadata"]["name"].startswith("busboard-config") for o in prod)
        raise Fail("Kustomize generates no busboard-config yet. It is a job for base/kustomization.yaml." + (" (secretGenerator makes a Secret of this name. The API reads a ConfigMap.)" if secret else ""),
                   expected="busboard-config-<hash>", actual=sorted(cms) or "no ConfigMap")
    for key, want in (("BOARD_CITY", ("Varunpur",)), ("BOARD_REFRESH_S", ("5", "3")), ("LOG_FORMAT", ("json",))):   # 3: the second task has begun
        if config.get(key) not in want:
            spaced = any(k.strip() == key for k in config if k != key)
            raise Fail(f"The generated busboard-config has {'another value for' if key in config else 'no setting'} {key}{' than the task says' if key in config else ''}."
                       + (" There is a space before the equals sign, and it counts as a part of the name." if spaced else ""), expected=f"{key}={want[0]}", actual=config.get(key, "not there"))
    web = next((d for n, d in cms.items() if re.fullmatch(r"web-config-[a-z0-9]{10}", n)), None)
    if web is None or "server" not in web.get("default.conf", ""):
        raise Fail("Kustomize does not make web-config from the file default.conf yet (base/kustomization.yaml).", expected="web-config-<hash> with default.conf in it",
                   actual=(f"web-config with {', '.join(sorted(web)) or 'nothing'} in it" if web is not None else sorted(cms)))
    workloads = _workloads(prod)
    if set(workloads) != {"api", "cache", "feed", "web", "db"}:
        raise Fail("The overlay prod should render Busboard's five workloads.", expected=["api", "cache", "db", "feed", "web"], actual=sorted(workloads))
    for name, want in PINNED.items():
        got = workloads[name]["spec"]["template"]["spec"]["containers"][0]["image"]
        if got != want:
            raise Fail(f"In production, {name} should run {want}. The overlay's list of images decides that (overlays/prod/kustomization.yaml)."
                       + (" The base names this image without a version: an entry has the image's name alone behind `name`, and the version behind `newTag`." if ":" not in got else ""), expected=want, actual=got)
    if workloads["api"]["spec"].get("replicas") != 2:
        raise Fail("The overlay prod should run two copies of api.", expected=2, actual=workloads["api"]["spec"].get("replicas", "not set"))
    other = _with_another_base(here, "prod")
    versions = [n for n in PINNED if other[n]["spec"]["template"]["spec"]["containers"][0]["image"] != PINNED[n]]
    from_base = ([f"the version{'s' if len(versions) > 1 else ''} of {', '.join(versions)}"] if versions else []) + (["the number of copies"] if other["api"]["spec"].get("replicas") != 2 else [])
    if from_base:
        raise Fail(f"Production comes out right, but it takes {' and '.join(from_base)} from the base, and staging starts from the same files. What production runs is production's decision: write it into "
                   "overlays/prod/kustomization.yaml, and leave the files of the base as they were.", expected="images and replicas in overlays/prod/kustomization.yaml", actual="decided in base/")
    staging = _build(os.path.join(here, "overlays", "staging"))
    if {o["metadata"].get("namespace") for o in staging if o["kind"] == "Deployment"} != {"busboard-staging"}:
        raise Fail("The overlay staging should put everything into the namespace busboard-staging.", expected="busboard-staging",
                   actual=sorted({str(o["metadata"].get("namespace")) for o in staging if o["kind"] == "Deployment"}))
    if not _config(staging, "web-config")[0]:
        raise Fail("Production has its web-config, and staging has none: its web front would never start. Both start from the base, so the generator belongs into base/kustomization.yaml.",
                   expected="web-config-<hash> in both environments", actual="only in production")
    return "One base, two environments: production renders five workloads with fixed versions, two API copies and settings with a hash in their name."


def apply_prod(here: str) -> str:
    d = need("deployment", "api")
    refs = [e.get("configMapRef", {}).get("name", "") for e in d["spec"]["template"]["spec"]["containers"][0].get("envFrom", [])]
    gen = [r for r in refs if re.fullmatch(HASHED, r)]
    if not gen:
        raise Fail("The running API still reads the ConfigMap that you made by hand in chapter 5. Apply the overlay prod with `kubectl apply -k`.",
                   expected="busboard-config-<hash>", actual=refs or "no ConfigMap")
    image = d["spec"]["template"]["spec"]["containers"][0].get("image", "")
    if ":" not in image.rsplit("/", 1)[-1]:
        raise Fail("The API's image has no version now. That is the base alone, and no image of this machine has such a name: the versions stand in the overlay. Apply production, and it is right again: "
                   "`kubectl apply -k overlays/prod`.", expected=PINNED["api"], actual=image)
    own = next((e.get("value") for e in d["spec"]["template"]["spec"]["containers"][0].get("env", []) if e.get("name") == "BOARD_REFRESH_S"), None)
    if own is not None:
        raise Fail("The API has a line of its own for BOARD_REFRESH_S (from `kubectl set env`, or in api.yaml), and that one wins over the ConfigMap. The setting belongs into the base's generator, so that a "
                   "new value rolls out by itself. Take the line away (`kubectl set env deployment/api -n busboard BOARD_REFRESH_S-`), change base/kustomization.yaml, and apply the overlay prod.",
                   expected="BOARD_REFRESH_S from the ConfigMap alone", actual=f"env: BOARD_REFRESH_S={own}")
    value, planned = (get("configmap", gen[0]) or {}).get("data", {}).get("BOARD_REFRESH_S"), _config(_build(os.path.join(here, "overlays", "prod")))[1].get("BOARD_REFRESH_S")
    if value != "3":
        raise Fail(("The API still runs with the old refresh time. " if value in ("5", None) else f"The board should ask every 3 seconds, and the setting says {value}. (The program wants a number alone.) ")
                   + ("Your files say 3 already: apply the overlay prod again." if planned == "3" else
                   "Change it to 3 in base/kustomization.yaml, then apply the overlay prod again."), expected="BOARD_REFRESH_S=3", actual=f"BOARD_REFRESH_S={value}")
    if planned != "3":
        raise Fail(f"The ConfigMap in the cluster says 3, and your files say {planned}, so the next apply puts the old value back. (Was it changed in the cluster, by hand? Then it also keeps its old name, "
                   "and no pod starts anew because of it.) Change the setting in base/kustomization.yaml, then apply the overlay prod.", expected="BOARD_REFRESH_S=3 in base/kustomization.yaml", actual=f"BOARD_REFRESH_S={planned}")
    base = _config(_build(os.path.join(here, "overlays", "staging")))[1].get("BOARD_REFRESH_S", "not there")
    if base != "3":
        raise Fail(f"Production asks every 3 seconds now, and staging would still ask every {base}: the change stands in the overlay prod only. The task wants it in the "
                   "base, the one place from which both start.", expected="BOARD_REFRESH_S=3 in base/kustomization.yaml", actual=f"BOARD_REFRESH_S={base} in staging")
    wait_rollout("deployment", "api", timeout=180)
    for _ in range(10):
        code, body = http_get("http://127.0.0.1/api/config", headers={"Host": "board.varunpur.local"}, wait=10)
        if '"refresh_s":3' in body.replace(" ", ""):
            return f"One changed setting made a new ConfigMap, {gen[0]}, and the API rolled out by itself to use it."
        time.sleep(2)
    raise Fail("The API's pods have the new ConfigMap, and the board still gets the old refresh time.", expected='"refresh_s": 3', actual=f"{code} {body[:80]}")
