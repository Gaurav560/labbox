"""Chapter 20: a registry of your own, tags that point at one digest, and production by digest."""
import json
import subprocess
from pathlib import Path

from common import Fail, http_get

ACCEPT = "application/vnd.docker.distribution.manifest.v2+json"


def _digest(tag: str) -> str | None:
    r = subprocess.run(["curl", "-sI", "-H", f"Accept: {ACCEPT}", "-H", "Accept: application/vnd.oci.image.manifest.v1+json",
                        f"http://127.0.0.1:5000/v2/busboard-api/manifests/{tag}"], capture_output=True, text=True, timeout=20)
    for line in r.stdout.splitlines():
        if line.lower().startswith("docker-content-digest:"):
            return line.split(":", 1)[1].strip()
    return None


def push_tags(here: str) -> str:
    try:
        code, body = http_get("http://127.0.0.1:5000/v2/busboard-api/tags/list", wait=3)
    except Fail:
        raise Fail("Nothing answers on port 5000: start the registry (registry:3, -p 5000:5000) in push.sh.")
    tags = json.loads(body).get("tags") or [] if code == 200 else []
    missing = [t for t in ("1.0.0", "1.0") if t not in tags]
    if missing:
        raise Fail(f"The registry has no busboard-api tags {', '.join(missing)} yet: tag busboard-api:1.0 as "
                   "localhost:5000/busboard-api:1.0.0 and :1.0, and push both.", expected="1.0 and 1.0.0", actual=", ".join(tags) or "none")
    a, b = _digest("1.0.0"), _digest("1.0")
    if not a or a != b:
        raise Fail("1.0.0 and 1.0 should be two names for the same image right now.", expected=a, actual=b)
    return (f"busboard-api is in your registry as 1.0.0 and 1.0, both {a[:19]}...: two tags, one set of bytes. The 1.0 "
            "tag will move to 1.0.1 one day; 1.0.0, by convention, never should; the digest never can.")


def prod_digests(here: str) -> str:
    if not (Path(here) / "compose.prod.yaml").exists():
        raise Fail("There is no compose.prod.yaml in 20-registries.")
    r = subprocess.run(["docker", "compose", "-f", "compose.yaml", "-f", "compose.prod.yaml", "config", "--format", "json"],
                       cwd=here, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise Fail(f"compose.yaml with compose.prod.yaml is not valid: {r.stderr.strip()[-300:]}")
    api = json.loads(r.stdout)["services"]["api"]
    image = api.get("image", "")
    if "@sha256:" not in image:
        raise Fail("In compose.prod.yaml, api's image is not pinned by digest.", expected="localhost:5000/busboard-api@sha256:...",
                   actual=image)
    want = _digest("1.0.0")
    if image.split("@", 1)[1] != want:
        raise Fail("That digest is not the one the registry has for busboard-api:1.0.0. Copy it from the push output, "
                   "or from the registry's Docker-Content-Digest header.", expected=want, actual=image.split("@", 1)[1])
    if api.get("build"):
        raise Fail("With compose.prod.yaml, api would still be built on the server: add build: !reset null.")
    return ("Production now names the API by its digest: the server runs exactly the bytes that were tested and pushed, "
            "whatever anyone does to the tags, and it never builds anything itself.")
