"""Chapter 20: a registry of your own, tags that point at one digest, and production by digest."""
import json
import re
import subprocess
from pathlib import Path

from common import (Fail, commands_of, compose_config, docker, http_get, need_container, need_project, need_registry, reason,
                    registry_digest)

FILES = ("compose.yaml", "compose.prod.yaml")
UP = "docker compose -f compose.yaml -f compose.prod.yaml up -d --wait"
REPO = "localhost:5000/busboard-api"


def _registry() -> dict:
    return need_registry("Write push.sh, and run it: bash push.sh")


def _tags() -> list[str]:
    code, body = http_get("http://127.0.0.1:5000/v2/busboard-api/tags/list", wait=5)
    return json.loads(body).get("tags") or [] if code == 200 else []


def push_tags(here: str) -> str:
    c = _registry()
    if c["Config"]["Image"].removeprefix("docker.io/").removeprefix("library/").split("@")[0] != "registry:3":
        raise Fail("The container registry does not run the image registry:3.", expected="registry:3", actual=c["Config"]["Image"])
    kept = [m for m in c.get("Mounts") or [] if m.get("Type") == "volume" and m.get("Name") == "registry-data"]
    if not kept or kept[0].get("Destination", "").rstrip("/") != "/var/lib/registry":
        raise Fail("The registry does not keep its images in the named volume registry-data, so they are lost with the container.",
                   expected="registry-data at /var/lib/registry",
                   actual=", ".join(f"{(m.get('Name') or m.get('Source'))[:30]} at {m['Destination']}" for m in c.get("Mounts") or []) or "no volume")
    policy = c["HostConfig"]["RestartPolicy"]["Name"] or "no"
    if policy not in ("unless-stopped", "always"):
        raise Fail("After a restart of the machine, the registry stays down: it has no restart policy that brings it back (chapter 15).",
                   expected="a policy that starts it again", actual=policy)
    missing = [t for t in ("1.0.0", "1.0") if t not in _tags()]
    if missing:
        raise Fail(f"The registry does not have busboard-api under the tag {' and '.join(missing)} yet. Give busboard-api:1.0 that name, "
                   "with the registry in front, and push the name.", expected="the tags 1.0 and 1.0.0", actual=", ".join(_tags()) or "no tags")
    a, b = registry_digest("busboard-api", "1.0.0"), registry_digest("busboard-api", "1.0")
    if not a or a != b:
        raise Fail("1.0.0 and 1.0 should be two names for the same image right now, and they are not. Run push.sh again.",
                   expected="one digest for both", actual=f"{str(a)[:19]}... and {str(b)[:19]}...")
    r = docker("image", "inspect", "-f", "{{json .RepoDigests}}", "busboard-api:1.0")
    if r.returncode != 0 or f"{REPO}@{a}" not in json.loads(r.stdout):
        raise Fail("What the registry has is not your busboard-api:1.0 of now. Build it and push it again: docker compose build api, then "
                   "bash push.sh", expected="the same image here and in the registry", actual="another one in the registry" if r.returncode == 0 else "no busboard-api:1.0 here")
    code = commands_of(f"{here}/push.sh")
    lacks = [what for what, there in (("starts no registry", "registry:3" in code), ("pushes nothing", re.search(r"\bpush\b", code))) if not there]
    if lacks:
        raise Fail(f"The registry has the image, but not from your push.sh: the script {' and '.join(lacks)}. Write the commands in the file, so "
                   "that the next release needs one command.", expected="push.sh starts the registry and pushes both names",
                   actual="only comments" if not code.strip() else f"a script that {' and '.join(lacks)}")
    again = subprocess.run(["bash", "push.sh"], cwd=here, capture_output=True, text=True, errors="replace", timeout=200)
    if "is already in use by container" in again.stderr:
        raise Fail("Check ran your push.sh again, and Docker answered Conflict: the name registry is still taken by the container that was "
                   "there. The script has to work every time: remove the old one first, its images are in the volume.",
                   expected="a script that works again", actual="Conflict, the name is already in use")
    if again.returncode != 0 or registry_digest("busboard-api", "1.0.0", wait=20) != a:
        raise Fail(f"Check ran your push.sh again, and after that the registry did not have 1.0.0 as before. It said: {reason(again)}",
                   expected="the same image as before", actual=f"exit code {again.returncode}")
    return (f"busboard-api is in your registry as 1.0.0 and 1.0, both {a[:19]}...: two tags, one set of bytes. The 1.0 "
            "tag will move to 1.0.1 one day; 1.0.0, by convention, never should; the digest never can.")


def prod_digests(here: str) -> str:
    if not (Path(here) / "compose.prod.yaml").exists():
        raise Fail("There is no compose.prod.yaml in 20-registries.", expected="compose.prod.yaml", actual="no such file")
    api = compose_config(here, *FILES)["services"]["api"]
    image = api.get("image", "")
    name, _, digest = image.partition("@")
    if not digest.startswith("sha256:"):
        raise Fail("With compose.prod.yaml on top, api's image is not named by a digest yet.", expected=f"{REPO}@sha256:...", actual=image)
    if re.sub(r":[\w.-]+$", "", name) != REPO:
        raise Fail("The digest is there, but not behind your registry's name for the API.", expected=f"{REPO}@sha256:...", actual=image[:80])
    _registry()
    want = registry_digest("busboard-api", "1.0.0")
    if not want:
        raise Fail("Your registry has no busboard-api:1.0.0 to compare with. Run bash push.sh again.", expected="1.0.0 in the registry",
                   actual=", ".join(_tags()) or "no tags")
    if digest != want:
        ident = docker("image", "inspect", "-f", "{{.Id}}", "busboard-api:1.0").stdout.strip()
        raise Fail("That is the image's ID on this machine. The registry names the image by another hash, the digest: push.sh prints it at "
                   "the end." if digest == ident else "That digest is not the one the registry has for busboard-api:1.0.0. Copy it from the "
                   "end of what push.sh prints.", expected="the registry's digest for 1.0.0", actual=digest[:23] + "...")
    if api.get("build"):
        raise Fail("With both files, Compose would still build api on the server: the build of compose.yaml is still there after the merge.",
                   expected="no build", actual=f"built from {Path(api['build'].get('context', '?')).name}/")
    need_project(here, UP)
    runs = need_container("busboard-api-1", f"Start it: {UP}")["Config"]["Image"]
    if runs != image:
        raise Fail(f"compose.prod.yaml is right, but the api that runs now was started from another name. Start production with both files: {UP}",
                   expected="the image by its digest", actual=runs[:80])
    return ("Production names the API by its digest, and that is what runs: exactly the bytes that were tested and pushed, whatever "
            "anyone does to the tags. The server fetches this image, it does not build it.")
