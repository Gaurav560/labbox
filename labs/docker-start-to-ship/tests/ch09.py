"""Chapter 9: multi-stage builds, a small runtime image and tests inside the build."""
import json
import re
import shutil
import tempfile
import uuid
from pathlib import Path

from common import Fail, build_error, docker, get_json, http_get, instructions, last_words, reason

IMAGE = "busboard-api:0.5"
BUDGET_MB = 200
LABEL = "org.opencontainers.image.version"


def _old_image(message: str, expected=None, actual=None) -> Fail:
    """A fault of the image, not of the Dockerfile: the learner may have repaired the file and not built since."""
    return Fail(f"{message} Repaired already? Then build it again: docker build --build-arg VERSION=0.5.0 -t {IMAGE} .", expected, actual)


def _stages(here: str) -> dict[str, tuple[str, list[tuple[str, str]]]]:
    """name -> (the image or stage it stands on, its instructions); a stage without a name gets its number."""
    out: dict[str, tuple[str, list[tuple[str, str]]]] = {}
    for word, rest in instructions(f"{here}/Dockerfile"):
        if word == "FROM":
            words = [w for w in rest.split() if not w.startswith("--")]
            name = words[2] if len(words) > 2 and words[1].upper() == "AS" else str(len(out))
            out[name.lower()] = (words[0], [])
        elif out:
            out[list(out)[-1]][1].append((word, rest))
    return out


def _keeps_the_cache(stage: list[tuple[str, str]], name: str) -> None:
    """Every pip install of the stage has the cache mount of chapter 6."""
    bare = next((rest for word, rest in stage if word == "RUN" and re.search(r"pip3?(?:\s+-\S+)*\s+install", rest) and "type=cache" not in rest), None)
    if bare:
        raise Fail(f"The stage {name} installs its packages without the cache mount of chapter 6, so pip downloads all of them again after every change "
                   "of the list.", expected="RUN --mount=type=cache,target=/root/.cache/pip pip install ...", actual=f"RUN {bare}"[:160])


def small_image(here: str) -> str:
    r0 = docker("image", "inspect", IMAGE)
    if r0.returncode != 0:
        raise Fail(f"There is no image {IMAGE} yet. Build it: docker build --build-arg VERSION=0.5.0 -t {IMAGE} .",
                   expected=f"an image {IMAGE}", actual="none")
    size_mb = json.loads(r0.stdout)[0]["Size"] / 1e6
    if size_mb > BUDGET_MB:
        raise _old_image(f"{IMAGE} is {size_mb:.0f} MB. Its last stage must start from python:3.15-slim and copy in only the "
                   "virtual environment and the app.", expected=f"under {BUDGET_MB} MB", actual=f"{size_mb:.0f} MB")
    gcc = docker("run", "--rm", "--entrypoint", "sh", IMAGE, "-c", "command -v gcc")
    if gcc.returncode == 0:
        raise _old_image(f"{IMAGE} still contains a C compiler ({gcc.stdout.strip()}): the final stage is not the slim one.",
                   expected="no compiler", actual=gcc.stdout.strip())
    if docker("run", "--rm", "--entrypoint", "python", IMAGE, "-c", "import pytest").returncode == 0:
        raise _old_image(f"{IMAGE} still contains pytest: the test tools belong in the test stage only.", expected="no pytest",
                   actual="pytest is installed")
    builder = docker("build", "--progress=plain", "--target", "builder", "-t", "labbox-check-09-builder", here, timeout=400)
    try:
        if "target stage" in builder.stderr and "could not be found" in builder.stderr:
            raise Fail("The Dockerfile has no stage named builder. The task asks for two stages: builder, on the full python:3.15, "
                       "and runtime, on the slim image.", expected="a stage named builder", actual="none")
        if builder.returncode != 0:
            raise Fail(f"docker build --target builder fails on your folder as it is: {build_error(builder)}",
                       expected="the builder stage builds", actual="the build stops")
        tools = docker("run", "--rm", "--entrypoint", "sh", "labbox-check-09-builder", "-c", "command -v gcc; ls /opt/venv/bin").stdout
        if "gcc" not in tools or "uvicorn" not in tools:
            raise Fail("The stage builder is there, but it " + ("has no compiler: it must start from the full python:3.15."
                       if "gcc" not in tools else "has no uvicorn in /opt/venv/bin: make the virtual environment there and "
                       "install requirements.txt with its own pip."), expected="gcc, and uvicorn in /opt/venv/bin",
                       actual=" ".join(tools.split())[:120] or "neither")
    finally:
        docker("rmi", "-f", "labbox-check-09-builder")
    prefix = docker("run", "--rm", "--entrypoint", "python", IMAGE, "-c", "import sys; print(sys.prefix)").stdout.strip()
    if prefix != "/opt/venv":
        raise _old_image(f"In {IMAGE}, `python` is not the one of the virtual environment. The runtime stage copies /opt/venv from the "
                   "builder and puts /opt/venv/bin first on its own PATH.", expected="python from /opt/venv", actual=f"python from {prefix or '(none)'}")
    held = docker("run", "--rm", "--entrypoint", "ls", IMAGE, "-A", "/app")
    extra = [f for f in held.stdout.split() if f not in ("app", "__pycache__")]
    if held.returncode != 0 or "app" not in held.stdout.split():
        raise _old_image(f"{IMAGE} has no folder /app/app: the program itself is missing. Your folder's app/ belongs in /app.",
                   expected="/app/app in the image", actual=(held.stdout + held.stderr).strip()[-120:] or "an empty /app")
    if extra:
        raise _old_image(f"/app in {IMAGE} holds more than the program: {', '.join(extra)}. The runtime stage needs only app/ from "
                   "your folder.", expected="only app/", actual=", ".join(["app"] + extra))
    name = "labbox-check-09"
    docker("rm", "-f", name)
    r = docker("run", "-d", "--name", name, "--label", "labbox.check=1", "-p", "18089:8080", IMAGE)
    try:
        if r.returncode != 0:
            raise Fail(f"{IMAGE} is small, but a container of it does not start: {reason(r)}",
                       expected="the API starts", actual="it does not")
        try:
            code, _ = http_get("http://127.0.0.1:18089/health", wait=45)
        except Fail:
            raise Fail(f"{IMAGE} is small, but the API in it does not answer. Its last log lines: {last_words(name)}",
                       expected="an answer at /health", actual="none")
        version = get_json("http://127.0.0.1:18089/version").get("version")
        config = get_json("http://127.0.0.1:18089/api/config")
    finally:
        docker("rm", "-f", name)
    if code != 200:
        raise Fail(f"{IMAGE} is small, but the API in it does not answer /health.", expected=200, actual=code)
    if config != {"city": "Varunpur", "refresh_s": 5}:
        raise _old_image("The runtime stage does not have the defaults of chapter 8 any more.",
                   expected={"city": "Varunpur", "refresh_s": 5}, actual=config)
    if version != "0.5.0" or (json.loads(r0.stdout)[0]["Config"].get("Labels") or {}).get(LABEL) != "0.5.0":
        raise _old_image(f"{IMAGE} does not know that it is version 0.5.0. The argument, the label and the variable of chapter 8 belong in "
                   "the runtime stage.",
                   expected="0.5.0 in the label and at /version", actual=f"/version says {version}")
    stages = _stages(here)
    if "runtime" not in stages:
        raise Fail("The image is right, but the last stage has no name. The task calls it runtime: a name is how people, --target and COPY --from find a "
                   "stage.", expected="FROM python:3.15-slim AS runtime", actual=f"FROM {list(stages.values())[-1][0]}" if stages else "no stage")
    _keeps_the_cache(stages["builder"][1], "builder")
    plain = docker("build", "-q", "-t", "labbox-check-09-plain", here, timeout=300)  # no argument: every step is in the cache
    default = json.loads(docker("image", "inspect", "labbox-check-09-plain").stdout or "[{}]")[0].get("Config") or {}
    docker("rmi", "-f", "labbox-check-09-plain")
    if plain.returncode == 0 and (default.get("Labels") or {}).get(LABEL) != "dev":
        raise Fail("The image knows its version, but the number does not come from the argument: built without --build-arg, it should say dev, as in "
                   "chapter 8.", expected="dev when nothing is passed", actual=(default.get("Labels") or {}).get(LABEL) or "no label")
    return (f"{IMAGE} is {size_mb:.0f} MB, with no compiler and no test tools, and it still runs the API: the build "
            "stages did their work, and only their result was shipped.")


def test_stage(here: str) -> str:
    tmp = Path(tempfile.mkdtemp(prefix="check09-")) / "ctx"
    shutil.copytree(here, tmp, ignore=shutil.ignore_patterns("__pycache__"))
    probe = tmp / "tests" / "test_arrivals.py"
    if probe.exists():  # a new comment: so pytest runs in this build, and does not come from the cache
        probe.write_text(probe.read_text().rstrip("\n") + f"\n# {uuid.uuid4().hex}\n")
    try:
        ok = docker("build", "--progress=plain", "--target", "test", "-t", "labbox-check-09-test", str(tmp), timeout=400)
        out = ok.stderr + ok.stdout
        if "target stage" in out and "could not be found" in out:
            raise Fail("The Dockerfile has no stage named test yet. It starts from the builder and gets its name with AS.",
                       expected="a stage named test", actual="none")
        if ok.returncode != 0:
            raise Fail(f"docker build --target test fails on your folder as it is: {build_error(ok)}",
                       expected="the tests pass", actual="the build stops")
        base, steps = _stages(here).get("test", ("?", []))
        if base.lower() != "builder":
            raise Fail("The stage test does not start from the stage builder, so it has to install everything a second time, and it tests other packages than "
                       "the ones that are shipped.", expected="FROM builder AS test", actual=f"FROM {base} AS test")
        _keeps_the_cache(steps, "test")
        if not re.search(r"\b\d+ passed", out):
            raise Fail("The stage test builds, but no test ran in it: pytest never said how many passed.", expected="3 passed",
                       actual=next((f"RUN {rest}" for word, rest in reversed(steps) if word == "RUN"), "no RUN line")[:160])
        routes = tmp / "app" / "routes.json"
        data = json.loads(routes.read_text())
        data["routes"] = data["routes"][:-1]  # a planted bug: a route disappears from the board
        routes.write_text(json.dumps(data))
        bad = docker("build", "--progress=plain", "--target", "test", "-t", "labbox-check-09-test", str(tmp), timeout=400)
        if bad.returncode == 0:
            raise Fail("With a route removed from app/routes.json, docker build --target test still passed: does the test "
                       "stage copy the code and run pytest?", expected="the build fails", actual="it passed")
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)
        docker("rmi", "-f", "labbox-check-09-test")
    return ("docker build --target test passes on your code and fails when a route goes missing: the tests now guard "
            "every build, and the final image never carries them.")
