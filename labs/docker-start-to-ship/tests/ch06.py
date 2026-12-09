"""Chapter 6: the layer cache. Both checks build a copy of the learner's folder twice and read BuildKit's output."""
import re
import shutil
import tempfile
import uuid
from pathlib import Path

from common import Fail, docker

TAG = "labbox-check-06"


def _ctx(here: str) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="check06-")) / "ctx"
    shutil.copytree(here, tmp, ignore=shutil.ignore_patterns("recordings", "__pycache__"))
    return tmp


def _build(ctx: Path) -> str:
    r = docker("build", "--progress=plain", "-t", TAG, str(ctx), timeout=300)
    out = r.stderr + r.stdout
    if r.returncode != 0:
        raise Fail(f"Your Dockerfile did not build: {out.strip()[-400:]}")
    return out


def _pip_step(out: str) -> str | None:
    """The build step number of the RUN line that runs pip install."""
    m = re.search(r"^#(\d+) \[[^\]]*\] RUN .*pip install", out, re.M)
    return m.group(1) if m else None


def cache_order(here: str) -> str:
    ctx = _ctx(here)
    try:
        _build(ctx)  # warm the cache
        main = ctx / "app" / "main.py"
        main.write_text(main.read_text() + f"\n# a one-line change ({uuid.uuid4().hex[:8]})\n")
        out = _build(ctx)
    finally:
        shutil.rmtree(ctx.parent, ignore_errors=True)
        docker("rmi", "-f", TAG)
    step = _pip_step(out)
    if step is None:
        raise Fail("The checks could not find the RUN line with pip install in your build. Is it still there?")
    if not re.search(rf"^#{step} CACHED", out, re.M):
        raise Fail("After a one-line change to app/main.py, the pip install step ran again. Every instruction after a "
                   "COPY whose files changed is rebuilt: copy requirements.txt alone, install, and only then COPY . .",
                   expected="the pip step CACHED", actual="pip ran again")
    return ("A change to app/main.py now rebuilds only the last COPY: the pip step stays CACHED, because its inputs "
            "(the base, requirements.txt and the command) did not change.")


def cache_mount(here: str) -> str:
    text = (Path(here) / "Dockerfile").read_text()
    run = next((l for l in text.splitlines() if l.strip().startswith("RUN") and "pip install" in l), "")
    if "--mount=type=cache" not in run or "/root/.cache/pip" not in run:
        raise Fail("The pip RUN line has no cache mount for pip's cache folder yet.",
                   expected="RUN --mount=type=cache,target=/root/.cache/pip pip install ...", actual=run.strip() or "no pip RUN line")
    if "--no-cache-dir" in run:
        raise Fail("The cache mount is there, but --no-cache-dir tells pip not to use any cache, so it stays empty. "
                   "Remove --no-cache-dir: the cache lives in the mount, never in the image.", actual=run.strip())
    ctx = _ctx(here)
    try:
        _build(ctx)
        req = ctx / "requirements.txt"
        req.write_text(req.read_text().rstrip("\n") + "\nsix==1.17.0\n")
        out = _build(ctx)
    finally:
        shutil.rmtree(ctx.parent, ignore_errors=True)
        docker("rmi", "-f", TAG)
    if "Using cached fastapi" not in out:
        raise Fail("After a change to requirements.txt, pip downloaded FastAPI again instead of taking it from the cache "
                   "mount.", expected="Using cached fastapi-...", actual="Downloading fastapi-...")
    return ("After requirements.txt changed, the pip step had to run again, but pip took every package it already had "
            "from the cache mount and downloaded only the new one. The cache never enters the image.")
