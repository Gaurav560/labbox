"""Chapter 21: Bake builds all three images; the web image for two kinds of CPU."""
import json
import subprocess

from common import Fail, docker

INDEX = "application/vnd.oci.image.index.v1+json"


def bake_targets(here: str) -> str:
    r = subprocess.run(["docker", "buildx", "bake", "--print"], cwd=here, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise Fail(f"docker buildx bake --print fails: {r.stderr.strip()[-300:]}")
    plan = json.loads(r.stdout)
    group = (plan.get("group") or {}).get("default", {}).get("targets", [])
    targets = plan.get("target") or {}
    missing = [t for t in ("api", "feed", "web") if t not in group or t not in targets]
    if missing:
        raise Fail(f"The default group lacks {', '.join(missing)}.", expected="api, feed, web", actual=", ".join(group) or "no group")
    for name in ("api", "feed", "web"):
        want = f"localhost:5000/busboard-{name}:1.0.0"
        if want not in (targets[name].get("tags") or []):
            raise Fail(f"Target {name} is not tagged {want} (with TAG's default 1.0.0).", expected=want,
                       actual=", ".join(targets[name].get("tags") or []) or "no tags")
    if not targets["feed"].get("secret"):
        raise Fail("Target feed has no secret: its Dockerfile needs feed_token (secret = [\"id=feed_token,src=...\"]).")
    build = subprocess.run(["docker", "buildx", "bake"], cwd=here, capture_output=True, text=True, timeout=600)
    if build.returncode != 0:
        raise Fail(f"docker buildx bake fails: {build.stderr.strip()[-300:]}")
    for name in ("api", "feed", "web"):
        if docker("image", "inspect", f"localhost:5000/busboard-{name}:1.0.0").returncode != 0:
            raise Fail(f"After bake, there is no image localhost:5000/busboard-{name}:1.0.0.")
    return ("One command builds Busboard's three images, in parallel, from one file, with one variable for the tag: "
            "the same command on a laptop and in CI.")


def two_platforms(here: str) -> str:
    r = subprocess.run(["curl", "-s", "-H", f"Accept: {INDEX}", "http://127.0.0.1:5000/v2/busboard-web/manifests/1.0"],
                       capture_output=True, text=True, timeout=20)
    try:
        doc = json.loads(r.stdout or "{}")
    except ValueError:
        doc = {}
    if doc.get("errors") or not doc:
        raise Fail("The registry has no busboard-web:1.0 yet: build ./web with the multi builder for two platforms and "
                   "--push.", expected="localhost:5000/busboard-web:1.0", actual="not found")
    plats = sorted({f"{m['platform']['os']}/{m['platform']['architecture']}" for m in doc.get("manifests", [])
                    if m.get("platform", {}).get("os") != "unknown"})
    if "linux/amd64" not in plats or "linux/arm64" not in plats:
        raise Fail("busboard-web:1.0 is not an index for both kinds of CPU.", expected="linux/amd64 and linux/arm64",
                   actual=", ".join(plats) or doc.get("mediaType", "a single image"))
    return ("busboard-web:1.0 is one name for two images, amd64 and arm64: a station screen with an ARM board and the "
            "depot's server each pull the one that fits, from the same tag.")
