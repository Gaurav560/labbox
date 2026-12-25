"""Chapter 5: the first Dockerfile, and a .dockerignore."""
import json
import re
import shutil
import tempfile
from pathlib import Path

from common import Fail, build_error, docker, get_json, http_get, reason, tail

IMAGE = "busboard-api:0.1"
AGAIN = f"Is it in your Dockerfile by now? Then build the image again: docker build -t {IMAGE} ."


def _image() -> dict:
    r = docker("image", "inspect", IMAGE)
    if r.returncode != 0:
        raise Fail(f"There is no image {IMAGE} yet. In this chapter's folder: docker build -t {IMAGE} .",
                   expected=f"an image {IMAGE}", actual="none")
    return json.loads(r.stdout)[0]["Config"]


def build_api(here: str) -> str:
    cfg = _image()
    if (cfg.get("WorkingDir") or "/").rstrip("/") != "/app":
        raise Fail(f"{IMAGE} does not work in /app: the instruction for the working folder is missing or names another folder. {AGAIN}",
                   expected="/app", actual=cfg.get("WorkingDir") or "/")
    name = "labbox-check-05"
    docker("rm", "-f", name)
    r = docker("run", "-d", "--name", name, "--label", "labbox.check=1", "-p", "18085:8080", IMAGE)
    if r.returncode != 0:
        raise Fail(f"{IMAGE} could not start a container: {reason(r)}")
    try:
        try:
            code, body = http_get("http://127.0.0.1:18085/health", wait=20)
        except Fail:
            logs = docker("logs", "--tail", "8", name)
            raise Fail("A container from your image started but never answered on port 8080. Its last log lines: "
                       f"{tail(logs.stdout + logs.stderr)}. Is the CMD the uvicorn line, with "
                       "--host 0.0.0.0 and --port 8080?")
        if code != 200 or "ok" not in body:
            raise Fail("/health did not answer as expected.", expected='200 {"status":"ok"}', actual=f"{code} {body[:80]}")
        data = get_json("http://127.0.0.1:18085/api/arrivals")
        cache = docker("exec", name, "du", "-sm", "/root/.cache/pip").stdout.split()
        gcc = docker("exec", name, "sh", "-c", "command -v gcc").stdout.strip()
        alpine = docker("exec", name, "test", "-f", "/etc/alpine-release").returncode == 0
    finally:
        docker("rm", "-f", name)
    python = next((x.partition("=")[2] for x in cfg.get("Env") or [] if x.startswith("PYTHON_VERSION=")), "none")
    if gcc or alpine or not python.startswith("3.15"):
        raise Fail(f"{IMAGE} works, but it does not start from python:3.15-slim. " + ("It brings a C compiler (gcc), so it is the full Python "
                   "image, 1 GB bigger for nothing." if gcc else "It stands on Alpine, another small Linux (chapter 9 comes to it)." if alpine else
                   f"Its base has Python {python}.") + " Look at your FROM line, then build again.",
                   expected="python:3.15-slim", actual="the full image, with gcc" if gcc else "an Alpine image" if alpine else f"Python {python}")
    steps = docker("history", "--no-trunc", "--format", "{{.CreatedBy}}", IMAGE).stdout
    if not re.search(r"(?m)^(?:COPY|ADD) (?:--\S+ )*\.?/? \S|/bin/sh -c #\(nop\) (?:COPY|ADD) dir:", steps):
        copied = [x.split(" # buildkit")[0] for x in steps.splitlines() if x.startswith(("COPY", "ADD"))]
        raise Fail(f"{IMAGE} works, but its Dockerfile picks single files. The task asks for the whole build context in one COPY: the next steps look at "
                   f"what comes along with it. {AGAIN}", expected="one COPY of the whole folder", actual="; ".join(reversed(copied)) or "no COPY")
    if "8080/tcp" not in (cfg.get("ExposedPorts") or {}):
        raise Fail(f"{IMAGE} works, but it does not note the port it listens on. One instruction records it for people and "
                   f"tools. {AGAIN}", expected="8080/tcp", actual=", ".join(cfg.get("ExposedPorts") or {}) or "no port noted")
    if cache:
        raise Fail(f"{IMAGE} works, but pip left its download cache in the image: {cache[0]} MB that nobody will use. pip has an "
                   f"option for that. {AGAIN}", expected="no pip cache", actual=f"/root/.cache/pip, {cache[0]} MB")
    return (f"{IMAGE} runs Busboard's API on any machine with Docker: /health answers and /api/arrivals has "
            f"{len(data.get('routes', []))} routes. Everything it needs is inside the image.")


PROBE = """FROM busybox:1.38
COPY . /ctx
CMD ["sh", "-c", "du -sk /ctx | cut -f1; cd /ctx; for x in .[!.]* *; do find ./$x -type f 2>/dev/null | head -1 | grep -q . && echo $x; done; true"]
"""


def _what_the_build_receives(here: str) -> tuple[int, list[str]]:
    """Build a tiny probe image from the learner's folder (their .dockerignore applies) and report what arrived: its
    size in kB and its top-level names (a folder only when a file is in it). Measured this way because BuildKit sends only changes after the first build,
    so the size it prints for a second build says little."""
    with tempfile.TemporaryDirectory() as tmp:
        df = Path(tmp) / "Dockerfile"
        df.write_text(PROBE)
        r = docker("build", "--progress=plain", "-t", "labbox-check-05-context", "-f", str(df), here, timeout=300)
        if r.returncode != 0:
            raise Fail(f"The checks could not send this folder to a build: {build_error(r)}")
    out = docker("run", "--rm", "labbox-check-05-context").stdout.split()
    docker("rmi", "-f", "labbox-check-05-context")
    return int(out[0]), [n for n in out[1:] if n not in (".", "..")]


CODE = ("requirements.txt", "app/main.py", "app/routes.json")
KEPT_OUT = (".env", "recordings/gps-2026-11.ndjson", "recordings/gps-2026-12.ndjson")
CACHES = ("app/__pycache__/main.cpython-315.pyc", "app/old.pyc", "__pycache__/x.cpython-315.pyc")


def _what_arrives(ignore: Path) -> list[str]:
    """The learner's rules on a small folder of the checks' own, with the code, next month's recording too, and Python's
    leftovers: which of these files reach a build?"""
    with tempfile.TemporaryDirectory() as tmp:
        ctx = Path(tmp) / "ctx"
        for rel in CODE + KEPT_OUT + CACHES:
            (ctx / rel).parent.mkdir(parents=True, exist_ok=True)
            (ctx / rel).write_text("x")
        shutil.copyfile(ignore, ctx / ".dockerignore")
        df = Path(tmp) / "Dockerfile"
        df.write_text('FROM busybox:1.38\nCOPY . /ctx\nCMD ["find", "/ctx", "-type", "f"]\n')
        r = docker("build", "--progress=plain", "-t", "labbox-check-05-caches", "-f", str(df), str(ctx), timeout=120)
        if r.returncode != 0:
            raise Fail(f"The checks could not build with your .dockerignore: {build_error(r)}")
    out = docker("run", "--rm", "labbox-check-05-caches").stdout.split()
    docker("rmi", "-f", "labbox-check-05-caches")
    return [n.removeprefix("/ctx/") for n in out]


def dockerignore(here: str) -> str:
    cfg = _image()
    ignore = Path(here) / ".dockerignore"
    rules = [l.strip() for l in ignore.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")] if ignore.exists() else []
    if not rules:
        raise Fail(".dockerignore has no rules yet: every file in the folder, the 120 MB recording and .env included, "
                   "is sent to every build.", expected="rules for the recordings, .env and Python's cache", actual="no rules")
    kb, names = _what_the_build_receives(here)
    leaked = [n for n in (".env", "recordings") if n in names]
    if leaked or kb > 1024:
        what = " and ".join(leaked) if leaked else f"{kb / 1024:.0f} MB"
        slip = (" A # behind a pattern begins no comment here, it is a part of the pattern: put your words on a line of their own." if any(re.search(r"\s#", x) for x in rules)
                else " Each line holds one pattern, without commas." if any("," in x for x in rules) else "")
        raise Fail(f"The build still receives {what}. Something big or secret is not ignored: compare ls -a with your rules.{slip}",
                   expected="under 1 MB, no .env, no recordings", actual=f"{kb} kB: {' '.join(names)}")
    arrive = _what_arrives(ignore)
    lost = [n for n in CODE if n not in arrive]
    if lost:
        raise Fail(f"Your rules keep too much out: {' and '.join(lost)} no longer reach{'es' if len(lost) == 1 else ''} the build, so the next image would "
                   "be without it. Which of your patterns matches the program's own files?", expected="the code reaches the build",
                   actual=f"left out: {', '.join(lost)}")
    through = [n for n in KEPT_OUT if n in arrive]
    if through:
        raise Fail(f"No rule keeps {' and '.join(through)} out. Check tried your rules on a folder that has all three things, and next month's "
                   "recording too: the rules have to hold for every build, not for the files of today.",
                   expected="no .env and no recording reaches the build", actual=", ".join(through))
    caches = sorted(n for n in CACHES if n in arrive)
    if caches:
        raise Fail("Python's cache still gets through. Check tried your rules on a folder that has some: a name without a path "
                   "matches only at the top of the folder, and Python's cache appears next to the code, in app/ too.",
                   expected="no .pyc file reaches the build", actual=", ".join(caches))
    work = (cfg.get("WorkingDir") or "/").rstrip("/")
    for path in (".env", "recordings"):
        if docker("run", "--rm", "--entrypoint", "find", IMAGE, f"{work}/{path}", "-type", "f").stdout.strip():
            raise Fail(f"Your .dockerignore works, but {IMAGE} was built before it: it still contains {work}/{path}. "
                       f"Build it again: docker build -t {IMAGE} .", expected=f"no {work}/{path}", actual=f"{work}/{path} is in the image")
    return (f"The build context is down to {kb} kB, and {IMAGE} carries neither the GPS recording nor the "
            "feed token. What is not sent to the build cannot leak into the image.")
