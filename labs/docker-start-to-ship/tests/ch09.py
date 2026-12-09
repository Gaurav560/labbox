"""Chapter 9: multi-stage builds, a small runtime image and tests inside the build."""
import json
import shutil
import tempfile
from pathlib import Path

from common import Fail, docker, http_get

IMAGE = "busboard-api:0.5"
BUDGET_MB = 200


def small_image(here: str) -> str:
    r = docker("image", "inspect", IMAGE)
    if r.returncode != 0:
        raise Fail(f"There is no image {IMAGE} yet. Build it: docker build --build-arg VERSION=0.5.0 -t {IMAGE} .")
    size_mb = json.loads(r.stdout)[0]["Size"] / 1e6
    if size_mb > BUDGET_MB:
        raise Fail(f"{IMAGE} is {size_mb:.0f} MB. Its last stage must start from python:3.15-slim and copy in only the "
                   "virtual environment and the app.", expected=f"under {BUDGET_MB} MB", actual=f"{size_mb:.0f} MB")
    gcc = docker("run", "--rm", "--entrypoint", "sh", IMAGE, "-c", "command -v gcc")
    if gcc.returncode == 0:
        raise Fail(f"{IMAGE} still contains a C compiler ({gcc.stdout.strip()}): the final stage is not the slim one.")
    if docker("run", "--rm", "--entrypoint", "python", IMAGE, "-c", "import pytest").returncode == 0:
        raise Fail(f"{IMAGE} still contains pytest: the test tools belong in the test stage only.")
    name = "labbox-check-09"
    docker("rm", "-f", name)
    docker("run", "-d", "--name", name, "--label", "labbox.check=1", "-p", "18089:8080", IMAGE, check=True)
    try:
        code, _ = http_get("http://127.0.0.1:18089/health", wait=20)
    finally:
        docker("rm", "-f", name)
    if code != 200:
        raise Fail(f"{IMAGE} is small, but the API in it does not answer /health.", expected=200, actual=code)
    return (f"{IMAGE} is {size_mb:.0f} MB, with no compiler and no test tools, and it still runs the API: the build "
            "stages did their work, and only their result was shipped.")


def test_stage(here: str) -> str:
    tmp = Path(tempfile.mkdtemp(prefix="check09-")) / "ctx"
    shutil.copytree(here, tmp, ignore=shutil.ignore_patterns("__pycache__"))
    try:
        ok = docker("build", "-q", "--target", "test", "-t", "labbox-check-09-test", str(tmp), timeout=400)
        out = ok.stderr + ok.stdout
        if "target stage" in out and "could not be found" in out:
            raise Fail("The Dockerfile has no stage named test yet: add FROM builder AS test.")
        if ok.returncode != 0:
            raise Fail(f"docker build --target test fails on your folder as it is: {out.strip()[-400:]}")
        routes = tmp / "app" / "routes.json"
        data = json.loads(routes.read_text())
        data["routes"] = data["routes"][:-1]  # a planted bug: a route disappears from the board
        routes.write_text(json.dumps(data))
        bad = docker("build", "-q", "--no-cache-filter", "test", "--target", "test", "-t", "labbox-check-09-test",
                     str(tmp), timeout=400)
        if bad.returncode == 0:
            raise Fail("With a route removed from app/routes.json, docker build --target test still passed: does the test "
                       "stage copy the code and run pytest?", expected="the build fails", actual="it passed")
    finally:
        shutil.rmtree(tmp.parent, ignore_errors=True)
        docker("rmi", "-f", "labbox-check-09-test")
    return ("docker build --target test passes on your code and fails when a route goes missing: the tests now guard "
            "every build, and the final image never carries them.")
