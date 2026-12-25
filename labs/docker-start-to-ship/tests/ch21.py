"""Chapter 21: Bake builds all three images; the web image for two kinds of CPU."""
import json
import os
import subprocess
import urllib.error
import urllib.request

from common import _NO_PROXY, Fail, build_error, commands_of, docker, need_registry, tail

REGISTRY = ("docker run -d --name registry --restart unless-stopped -p 5000:5000 -v registry-data:/var/lib/registry registry:3")
INDEX = "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json"


def _plan(here: str, **env: str) -> dict:
    """What docker-bake.hcl says on its own. (Without -f, Bake reads compose.yaml too, and takes from there what this file lacks.)"""
    r = subprocess.run(["docker", "buildx", "bake", "-f", "docker-bake.hcl", "--print", "--progress=quiet"], cwd=here, capture_output=True,
                       text=True, timeout=60, env=os.environ | env)
    if "failed to find target default" in r.stderr:
        raise Fail("docker-bake.hcl does not say yet what docker buildx bake builds when you name nothing: it needs the group default, with "
                   "the targets api, feed and web.", expected="the group default: api, feed, web", actual="no group default")
    if r.returncode != 0:
        said = r.stderr.splitlines()
        why = [x for x in said if x.startswith("ERROR")]
        line = [x.split(">>>", 1)[1].strip() for x in said if ">>>" in x]
        raise Fail(f"Bake cannot use docker-bake.hcl on its own (without compose.yaml). {why[-1][:300] if why else tail(r.stderr)}" + (f". The line: {line[0]}" if line else ""),
                   expected="a valid plan", actual="an error")
    return json.loads(r.stdout)


def bake_targets(here: str) -> str:
    plan = _plan(here)
    group = (plan.get("group") or {}).get("default", {}).get("targets", [])
    targets = plan.get("target") or {}
    missing = [t for t in ("api", "feed", "web") if t not in targets]
    if missing:
        raise Fail(f"docker buildx bake would not build {' and '.join(missing)}: the group default does not lead to it.",
                   expected="api, feed and web", actual=", ".join(group) or "no group default")
    for name in ("api", "feed", "web"):
        context = os.path.normpath(targets[name].get("context") or ".")
        if context != name:
            raise Fail(f"Target {name} is not built from the folder {name}/.", expected=f"the folder {name}", actual=context)
        want = f"localhost:5000/busboard-{name}:1.0.0"
        if want not in (targets[name].get("tags") or []):
            raise Fail(f"Target {name} does not get its tag, with TAG's default 1.0.0.", expected=want,
                       actual=", ".join(targets[name].get("tags") or []) or "no tags")
    later = _plan(here, TAG="9.9.9")["target"]
    fixed = [n for n in ("api", "feed", "web") if f"localhost:5000/busboard-{n}:9.9.9" not in (later[n].get("tags") or [])]
    if fixed:
        raise Fail(f"With TAG=9.9.9 the tag of {' and '.join(fixed)} does not change. The tag should use the variable TAG.",
                   expected="busboard-NAME:9.9.9", actual=", ".join(later[fixed[0]].get("tags") or []))
    now, then = [(p["target"]["api"].get("args") or {}).get("VERSION") for p in (plan, {"target": later})]
    if now != "1.0.0":
        word = " In quotes, TAG is only a word of three letters. A variable stands alone, without quotes." if now == "TAG" else ""
        raise Fail("The API's image does not learn its version: its build argument VERSION should have the value of the variable TAG." + word,
                   expected="VERSION is 1.0.0, the value of TAG", actual=f'VERSION is the word "{now}"' if now else "no VERSION")
    if then != "9.9.9":
        raise Fail("With TAG=9.9.9 the API's build argument VERSION does not change. It should take the value of the variable TAG.",
                   expected="VERSION is 9.9.9", actual=f"VERSION is {then}")
    if "feed_token" not in json.dumps(targets["feed"].get("secret") or ""):
        raise Fail("In docker-bake.hcl, target feed has no secret with the id feed_token, and its Dockerfile needs one. (Your own build may "
                   "work all the same: Bake then takes the secret from compose.yaml. This file should be complete without it.)",
                   expected="feed_token, from secrets/feed_token.txt", actual=json.dumps(targets["feed"]["secret"]) if targets["feed"].get("secret") else "no secret")
    try:
        build = subprocess.run(["docker", "buildx", "bake", "--progress=plain"], cwd=here, capture_output=True, text=True, errors="replace", timeout=250)
    except subprocess.TimeoutExpired:
        raise Fail("The plan is right, but building did not finish within four minutes. Run docker buildx bake yourself until it is done "
                   "(it keeps what is ready), then press Check again.", expected="three images", actual="still building")
    if build.returncode != 0:
        raise Fail(f"The plan is right, but docker buildx bake fails: {build_error(build)}", expected="exit code 0", actual=build.returncode)
    for name in ("api", "feed", "web"):
        if docker("image", "inspect", f"localhost:5000/busboard-{name}:1.0.0").returncode != 0:
            raise Fail(f"After the build there is no image busboard-{name}:1.0.0 on this machine.",
                       expected=f"localhost:5000/busboard-{name}:1.0.0", actual="no such image")
    return ("One command builds Busboard's three images, at the same time, from one file, with one variable for the tag: "
            "the same command on a laptop and in CI.")


def _platforms() -> tuple[list[str], str]:
    ask = urllib.request.Request("http://127.0.0.1:5000/v2/busboard-web/manifests/1.0", headers={"Accept": INDEX})
    try:
        with _NO_PROXY.open(ask, timeout=20) as r:
            doc = json.loads(r.read())
    except urllib.error.HTTPError:
        return [], "no busboard-web:1.0"
    found = sorted({f"{m['platform']['os']}/{m['platform']['architecture']}" for m in doc.get("manifests", [])
                    if m.get("platform", {}).get("os") not in (None, "unknown")})
    return found, ", ".join(found) or "one image, for one kind of CPU"


def two_platforms(here: str) -> str:
    need_registry(f"Start your registry: {REGISTRY}")
    if not commands_of(f"{here}/platforms.sh").strip():
        raise Fail("platforms.sh has no command yet. Write the two commands in it, then run it: bash platforms.sh",
                   expected="a script that builds and pushes", actual="only comments")
    found, has = _platforms()
    if not {"linux/amd64", "linux/arm64"} <= set(found):
        raise Fail("The registry does not have busboard-web:1.0 for both kinds of CPU yet. Run bash platforms.sh and read what it says.",
                   expected="linux/amd64 and linux/arm64", actual=has)
    try:
        r = subprocess.run(["bash", "platforms.sh"], cwd=here, capture_output=True, text=True, errors="replace", timeout=250)
    except subprocess.TimeoutExpired:
        raise Fail("Check ran your platforms.sh again, and it did not finish within four minutes. Run it yourself once, then press Check "
                   "again.", expected="exit code 0", actual="still building")
    if r.returncode != 0 or "busboard-web:1.0" not in r.stdout + r.stderr:
        raise Fail(f"The registry has the image, but not from your platforms.sh. Check ran it again, and it said: {tail(r.stderr or r.stdout)}",
                   expected="platforms.sh builds and pushes busboard-web:1.0", actual=f"exit code {r.returncode}")
    found, has = _platforms()
    if not {"linux/amd64", "linux/arm64"} <= set(found):
        raise Fail("Check ran your platforms.sh again, and after that busboard-web:1.0 was not there for both kinds of CPU any more.",
                   expected="linux/amd64 and linux/arm64", actual=has)
    return ("busboard-web:1.0 is one name for two images, amd64 and arm64: a station screen with an ARM board and the "
            "depot's server each pull the one that fits, from the same tag.")
