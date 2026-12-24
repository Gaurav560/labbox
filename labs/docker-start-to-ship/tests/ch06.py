"""Chapter 6: the layer cache. Both checks build a copy of the learner's folder twice and read BuildKit's output."""
import re
import shutil
import tempfile
import uuid
from pathlib import Path

from common import Fail, build_error, docker

TAG = "labbox-check-06"


def _ctx(here: str) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="check06-")) / "ctx"
    shutil.copytree(here, tmp, ignore=shutil.ignore_patterns("recordings", "__pycache__"))
    return tmp


def _build(ctx: Path) -> str:
    r = docker("build", "--progress=plain", "-t", TAG, str(ctx), timeout=300)
    out = r.stderr + r.stdout
    if r.returncode != 0:
        raise Fail(f"Your Dockerfile did not build: {build_error(r)}", expected="a build without errors", actual="it stopped")
    return out


def _pip_step(out: str) -> str | None:
    """The build step number of the RUN line that runs pip install."""
    m = re.search(r"^#(\d+) \[[^\]]*\] RUN .*pip3? install", out, re.M)
    return m.group(1) if m else None


def cache_order(here: str) -> str:
    ctx, mark = _ctx(here), f"a one-line change {uuid.uuid4().hex[:8]}"
    try:
        _build(ctx)  # warm the cache
        main = ctx / "app" / "main.py"
        main.write_text(main.read_text() + f"\n# {mark}\n")
        out = _build(ctx)
        arrived = docker("run", "--rm", "--entrypoint", "sh", TAG, "-c", f"grep -rqs '{mark}' .").returncode == 0
    finally:
        shutil.rmtree(ctx.parent, ignore_errors=True)
        docker("rmi", "-f", TAG)
    step = _pip_step(out)
    if step is None:
        raise Fail("The checks could not find a RUN line with pip install in your build. Is it still there?",
                   expected="a RUN line with pip install", actual="none")
    if not re.search(rf"^#{step} CACHED", out, re.M):
        raise Fail("After a one-line change to app/main.py, the pip step ran again. Every instruction after a COPY whose files "
                   "changed is rebuilt: which files are copied before pip, and does pip need them all?",
                   expected="the pip step CACHED", actual="pip ran again")
    if not arrived:
        raise Fail("The pip step stays cached, but the changed app/main.py never reached the image: nothing copies the code "
                   "after the pip step.", expected="the changed app/main.py in the image", actual="not there")
    return ("A change to app/main.py now rebuilds only the last COPY: the pip step stays CACHED, because its inputs "
            "(the base, requirements.txt and the command) did not change.")


def cache_mount(here: str) -> str:
    try:
        text = (Path(here) / "Dockerfile").read_text()
    except OSError:
        raise Fail("There is no Dockerfile in this chapter's folder.", expected="06-layer-cache/Dockerfile", actual="no such file")
    lines = re.sub(r"\\\s*\n", " ", "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("#"))).splitlines()
    run = " ".join(next((l for l in lines if l.strip().upper().startswith("RUN") and re.search(r"pip3? install", l)), "").split())
    if "type=cache" not in run:
        raise Fail("The pip step has no cache mount yet, so pip starts with an empty folder in every build.",
                   expected="a RUN line for pip with a cache mount", actual=run or "no RUN line with pip install")
    if "--no-cache-dir" in run or "PIP_NO_CACHE_DIR" in "\n".join(lines):
        raise Fail("The cache mount is there, but pip is told not to use any cache, so it stays empty. Take that option away: "
                   "the cache lives in the mount, never in the image.", expected="pip without --no-cache-dir", actual=run)
    ctx = _ctx(here)
    try:
        _build(ctx)
        req = ctx / "requirements.txt"
        # The comment makes this build new: the learner has just built with six as well, and a cached step prints nothing.
        req.write_text(req.read_text().rstrip("\n") + f"\nsix==1.17.0\n# {uuid.uuid4().hex[:8]}\n")
        out = _build(ctx)
        left = docker("run", "--rm", "--entrypoint", "sh", TAG, "-c", "du -sm /root/.cache 2>/dev/null").stdout.split()
    finally:
        shutil.rmtree(ctx.parent, ignore_errors=True)
        docker("rmi", "-f", TAG)
    if "Using cached fastapi" not in out:
        target = re.search(r"(?:target|dst|destination)=([^,\s]+)", run)
        raise Fail("After a change to requirements.txt, pip downloaded FastAPI again instead of taking it from the cache mount. "
                   "pip, run by root, keeps its downloads in /root/.cache/pip: is the mount there?",
                   expected="Using cached fastapi-...", actual=f"Downloading fastapi-..., the mount is at {target.group(1) if target else '?'}")
    if left and int(left[0]) > 1:
        raise Fail("pip uses the cache mount, but the image also carries a copy of its downloads.", expected="no pip cache in the image",
                   actual=f"/root/.cache, {left[0]} MB")
    return ("After requirements.txt changed, the pip step had to run again, but pip took every package it already had "
            "from the cache mount and downloaded only the new one. The cache never enters the image.")
