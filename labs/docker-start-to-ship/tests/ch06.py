"""Chapter 6: the layer cache. Both checks build a copy of the learner's folder twice and read BuildKit's output."""
import re
import shutil
import tempfile
import uuid
from pathlib import Path

from common import Fail, build_error, docker, instructions

TAG = "labbox-check-06"
PIP = r"pip3?(?:\s+-\S+)*\s+install"  # also pip --no-cache-dir install, python -m pip install
BUILD_FILES = {"Dockerfile", ".dockerignore"}  # chapter 5: in the image or not, both are fine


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
    m = re.search(r"^#(\d+) \[[^\]]*\] RUN .*" + PIP, out, re.M)
    return m.group(1) if m else None


def _pip_line(here: str) -> str:
    """The RUN instruction that runs pip install ('' when there is none)."""
    if not (Path(here) / "Dockerfile").exists():
        raise Fail("There is no Dockerfile in this chapter's folder.", expected="06-layer-cache/Dockerfile", actual="no such file")
    return next((f"RUN {rest}" for word, rest in instructions(f"{here}/Dockerfile") if word == "RUN" and re.search(PIP, rest)), "")


def _sent_and_held(ctx: Path) -> tuple[set[str], set[str]]:
    """The files that the build receives (.dockerignore applies), and those that the finished image holds in its working folder."""
    probe = ctx.parent / "Probe"
    probe.write_text('FROM busybox:1.38\nCOPY . /ctx\nCMD ["sh", "-c", "cd /ctx && find . -type f"]\n')
    docker("build", "-q", "-t", TAG + "-files", "-f", str(probe), str(ctx), timeout=120, check=True)
    sent = {x.removeprefix("./") for x in docker("run", "--rm", TAG + "-files").stdout.split()}
    docker("rmi", "-f", TAG + "-files")
    held = {x.removeprefix("./") for x in docker("run", "--rm", "--entrypoint", "find", TAG, ".", "-type", "f").stdout.split()}
    return sent, held


def cache_order(here: str) -> str:
    ctx, mark = _ctx(here), f"a one-line change {uuid.uuid4().hex[:8]}"
    try:
        _build(ctx)  # warm the cache
        main = ctx / "app" / "main.py"
        main.write_text(main.read_text() + f"\n# {mark}\n")
        out = _build(ctx)
        arrived = docker("run", "--rm", "--entrypoint", "sh", TAG, "-c", f"grep -rqs '{mark}' .").returncode == 0
        sent, held = _sent_and_held(ctx)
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
    if not arrived and "app/main.py" not in sent:
        raise Fail("The pip step stays cached, but the code is not in the image: .dockerignore keeps app/main.py out of the build, so no COPY can bring it.",
                   expected="app/main.py reaches the build", actual=", ".join(sorted(sent)) or "nothing reaches it")
    if not arrived:
        raise Fail("The pip step stays cached, but the changed app/main.py never reached the image: nothing copies the code "
                   "after the pip step.", expected="the changed app/main.py in the image", actual="not there")
    missing = sorted(sent - held - BUILD_FILES)
    if missing:
        raise Fail(f"The pip step stays cached, but the image no longer holds the same files as before: {', '.join(missing[:4])} "
                   f"{'is' if len(missing) == 1 else 'are'} not in it. Everything that is not needed before pip comes after it, in one COPY of the whole folder.",
                   expected="the same files as before", actual=f"missing: {', '.join(missing[:4])}")
    if "requirements.txt" not in _pip_line(here):
        raise Fail("The pip step no longer reads requirements.txt: a package that somebody adds there would never be installed. Let pip read the file, and "
                   "copy that file alone before it.", expected="pip install -r requirements.txt", actual=_pip_line(here)[:160])
    return ("A change to app/main.py now rebuilds only the last COPY: the pip step stays CACHED, because its inputs "
            "(the base, requirements.txt and the command) did not change.")


def cache_mount(here: str) -> str:
    run = _pip_line(here)
    if "type=cache" not in run:
        raise Fail("The pip step has no cache mount yet, so pip starts with an empty folder in every build.",
                   expected="a RUN line for pip with a cache mount", actual=run or "no RUN line with pip install")
    mount = run.index("type=cache")
    if re.search(PIP, run[:mount]):
        raise Fail("The cache mount stands behind pip install, so it goes to pip, which knows no such option. It is a part of the RUN instruction: it belongs "
                   "between RUN and the command.", expected="RUN --mount=type=cache,target=... pip install ...", actual=run)
    if not re.search(r"\b(?:target|dst|destination)=", run):
        raise Fail("The cache mount does not say where in the container it goes. Without target= BuildKit lays it over the working folder, and "
                   "requirements.txt disappears behind it. The target is the folder where pip keeps its downloads.",
                   expected="--mount=type=cache,target=FOLDER", actual=run)
    off = next((f"{word} {rest}" for word, rest in instructions(f"{here}/Dockerfile") if "PIP_NO_CACHE_DIR" in rest), "")
    if "--no-cache-dir" in run or off:
        raise Fail("The cache mount is there, but pip is told not to use any cache, so it stays empty. " + ("The variable PIP_NO_CACHE_DIR says so. Take it out: "
                   if off else "Take that option away: ") + "the cache lives in the mount, never in the image.", expected="pip may use its cache", actual=off or run)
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
