"""Chapter 21: Bake builds all three images; the web image for two kinds of CPU."""
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request

from common import _NO_PROXY, Fail, as_learner, build_error, commands_of, docker, need_registry, tail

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
        line = [x for x in (x.split(">>>", 1)[1].strip() for x in said if ">>>" in x) if x]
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
    secrets = [x if isinstance(x, dict) else dict(p.partition("=")[::2] for p in x.split(",")) for x in targets["feed"].get("secret") or []]
    token = next((x for x in secrets if x.get("id") == "feed_token"), None)
    if not token:
        ids = " and ".join(str(x.get("id")) for x in secrets)
        raise Fail("In docker-bake.hcl, target feed has no secret with the id feed_token, and its Dockerfile asks for that id. (Your own build may work all the "
                   "same: Bake also takes the secret from compose.yaml, and a step that is in the cache does not run again.)",
                   expected="the id feed_token, from secrets/feed_token.txt", actual=f"the id {ids}" if ids else "no secret")
    file = os.path.join(here, token.get("src") or token.get("source") or "secrets/feed_token.txt")
    if not os.path.exists(file) or open(file, "rb").read() != open(f"{here}/secrets/feed_token.txt", "rb").read():
        raise Fail("The secret of target feed comes from another file than the token's.", expected="secrets/feed_token.txt", actual=token.get("src"))
    try:
        build = subprocess.run(["docker", "buildx", "bake", "-f", "docker-bake.hcl", "--progress=plain"], cwd=here, capture_output=True, text=True, errors="replace", timeout=250)
    except subprocess.TimeoutExpired:
        raise Fail("The plan is right, but building did not finish within four minutes. Run docker buildx bake yourself until it is done "
                   "(it keeps what is ready), then press Check again.", expected="three images", actual="still building")
    if build.returncode != 0:
        raise Fail(f"The plan is right, but building from docker-bake.hcl alone fails: {build_error(build)}", expected="exit code 0", actual=build.returncode)
    for name in ("api", "feed", "web"):
        if docker("image", "inspect", f"localhost:5000/busboard-{name}:1.0.0").returncode != 0:
            raise Fail(f"After the build there is no image busboard-{name}:1.0.0 on this machine.",
                       expected=f"localhost:5000/busboard-{name}:1.0.0", actual="no such image")
    return ("One command builds Busboard's three images, at the same time, from one file, with one variable for the tag: "
            "the same command on a laptop and in CI.")


def _registry(path: str, accept: str = INDEX) -> dict:
    """A manifest or a blob of busboard-web in the learner's registry ({} when it has none)."""
    try:
        with _NO_PROXY.open(urllib.request.Request(f"http://127.0.0.1:5000/v2/busboard-web/{path}", headers={"Accept": accept}), timeout=20) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError:
        return {}


def _platforms() -> tuple[list[str], str, str]:
    """The platforms behind busboard-web:1.0, the same as a text, and the steps that the first of its images was built with."""
    doc = _registry("manifests/1.0")
    if not doc:
        return [], "no busboard-web:1.0", ""
    images = [m for m in doc.get("manifests", []) if m.get("platform", {}).get("os") not in (None, "unknown")]
    found = sorted({f"{m['platform']['os']}/{m['platform']['architecture']}" for m in images})
    steps = ""
    if images:
        one = _registry(f"manifests/{images[0]['digest']}", "application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json")
        steps = " ; ".join(h.get("created_by", "") for h in _registry(f"blobs/{one['config']['digest']}").get("history") or []) if one else ""
    return found, ", ".join(found) or "one image, for one kind of CPU", steps


def two_platforms(here: str) -> str:
    need_registry(f"Start your registry: {REGISTRY}")
    code = commands_of(f"{here}/platforms.sh")
    if not code.strip():
        raise Fail("platforms.sh has no command yet. Write the two commands in it, then run it: bash platforms.sh",
                   expected="a script that builds and pushes", actual="only comments")
    create = re.search(r"buildx\s+create\b.*", re.sub(r"\\\s*\n", " ", code))
    if not create:
        raise Fail("platforms.sh does not make the builder multi, so it works only on a machine where somebody has made it by hand. The lesson's line looks "
                   "whether it exists, and creates it when it does not.", expected="docker buildx create --name multi ...", actual="no docker buildx create")
    lacks = [x for x, there in (("network=host", "network=host" in create[0]), ("buildkitd.toml", re.search(r"--(?:buildkitd-)?config", create[0]))) if not there]
    if lacks:
        raise Fail(f"The builder that platforms.sh makes on a new machine could not push to your registry: the create line has no {' and no '.join(lacks)}. "
                   "network=host makes localhost mean this machine; buildkitd.toml lets the builder speak plain HTTP with the registry.",
                   expected="the lesson's create line with all its options", actual=create[0][:160])
    began = f"{time.time():.3f}"
    try:
        r = subprocess.run(["bash", "platforms.sh"], cwd=here, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace", timeout=250, **as_learner())
    except subprocess.TimeoutExpired:
        raise Fail("Check ran your platforms.sh, and it did not finish within four minutes. Run it yourself once (what is ready is kept), then press Check "
                   "again.", expected="exit code 0", actual="still building")
    if r.returncode != 0:
        raise Fail(f"Check ran your platforms.sh, and it failed: {build_error(r)}", expected="exit code 0", actual=f"exit code {r.returncode}")
    log = docker("logs", "--since", began, "registry")
    asked = re.findall(r'"(?:PUT|HEAD) /v2/(\S+?)/manifests/([\w.-]+) ', log.stdout + log.stderr)  # a tag that is there already is only looked at
    others = sorted({f"{repo}:{tag}" for repo, tag in asked} - {"busboard-web:1.0"})
    if ("busboard-web", "1.0") not in asked:
        raise Fail("Check ran your platforms.sh, and it did not push busboard-web:1.0 to your registry. " + (
                   "It pushed another name; the task names repository and tag." if others else
                   "With --push the result goes to the registry. Without it, it stays in the builder's cache, where nobody can use it."),
                   expected="localhost:5000/busboard-web:1.0", actual=", ".join(others) or "nothing was pushed")
    found, has, steps = _platforms()
    if not {"linux/amd64", "linux/arm64"} <= set(found):
        raise Fail("Check ran your platforms.sh, and what it pushed as busboard-web:1.0 is not there for both kinds of CPU. --platform names them, with a comma "
                   "between the two.", expected="linux/amd64 and linux/arm64", actual=has)
    if steps and "/usr/share/nginx/html" not in steps:
        raise Fail("busboard-web:1.0 is there for both kinds of CPU, but it is not the web front: nothing in it copies the board page. The last word of the "
                   "build command is the folder that it builds.", expected="built from the folder web/", actual=steps.split(" ; ")[-1][:120])
    return ("busboard-web:1.0 is one name for two images, amd64 and arm64: a station screen with an ARM board and the "
            "depot's server each pull the one that fits, from the same tag.")
