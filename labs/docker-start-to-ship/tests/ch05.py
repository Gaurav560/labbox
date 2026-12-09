"""Chapter 5: the first Dockerfile, and a .dockerignore."""
import tempfile
from pathlib import Path

from common import Fail, docker, get_json, http_get

IMAGE = "busboard-api:0.1"


def _image() -> dict:
    r = docker("image", "inspect", IMAGE)
    if r.returncode != 0:
        raise Fail(f"There is no image {IMAGE} yet. In this chapter's folder: docker build -t {IMAGE} .",
                   expected=f"an image {IMAGE}", actual="none")
    return r


def build_api(here: str) -> str:
    _image()
    name = "labbox-check-05"
    docker("rm", "-f", name)
    r = docker("run", "-d", "--name", name, "--label", "labbox.check=1", "-p", "18085:8080", IMAGE)
    if r.returncode != 0:
        raise Fail(f"{IMAGE} could not start a container: {r.stderr.strip()[-300:]}")
    try:
        try:
            code, body = http_get("http://127.0.0.1:18085/health", wait=20)
        except Fail:
            logs = docker("logs", "--tail", "8", name)
            raise Fail("A container from your image started but never answered on port 8080. Its last log lines: "
                       f"{(logs.stdout + logs.stderr).strip()[-400:] or '(none)'}. Is the CMD the uvicorn line, with "
                       "--host 0.0.0.0 and --port 8080?")
        if code != 200 or "ok" not in body:
            raise Fail("/health did not answer as expected.", expected='200 {"status":"ok"}', actual=f"{code} {body[:80]}")
        data = get_json("http://127.0.0.1:18085/api/arrivals")
    finally:
        docker("rm", "-f", name)
    return (f"{IMAGE} runs Busboard's API on any machine with Docker: /health answers and /api/arrivals has "
            f"{len(data.get('routes', []))} routes. Everything it needs is inside the image.")


PROBE = """FROM busybox:1.37
COPY . /ctx
CMD ["sh", "-c", "du -sk /ctx | cut -f1; ls -a /ctx"]
"""


def _what_the_build_receives(here: str) -> tuple[int, list[str]]:
    """Build a tiny probe image from the learner's folder (their .dockerignore applies) and report what arrived: its
    size in kB and its top-level names. Measured this way because BuildKit sends only changes after the first build,
    so the size it prints for a second build says little."""
    with tempfile.TemporaryDirectory() as tmp:
        df = Path(tmp) / "Dockerfile"
        df.write_text(PROBE)
        r = docker("build", "-q", "-t", "labbox-check-05-context", "-f", str(df), here, timeout=300)
        if r.returncode != 0:
            raise Fail(f"The checks could not send this folder to a build: {(r.stderr or r.stdout).strip()[-300:]}")
    out = docker("run", "--rm", "labbox-check-05-context").stdout.split()
    docker("rmi", "-f", "labbox-check-05-context")
    return int(out[0]), [n for n in out[1:] if n not in (".", "..")]


def dockerignore(here: str) -> str:
    _image()
    ignore = Path(here) / ".dockerignore"
    rules = [l.strip() for l in ignore.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")] if ignore.exists() else []
    if not rules:
        raise Fail(".dockerignore has no rules yet: every file in the folder, the 120 MB recording and .env included, "
                   "is sent to every build.", expected="rules for recordings/, .env and __pycache__/", actual="none")
    kb, names = _what_the_build_receives(here)
    leaked = [n for n in (".env", "recordings") if n in names]
    if leaked or kb > 1024:
        raise Fail(f"The build still receives {kb / 1024:.1f} MB{', including ' + ' and '.join(leaked) if leaked else ''}. "
                   "Something big or secret is not ignored: compare ls -a with your rules.",
                   expected="under 1 MB, no .env, no recordings", actual=f"{kb} kB: {' '.join(names)}")
    for path in (".env", "recordings"):
        if docker("run", "--rm", IMAGE, "test", "-e", f"/app/{path}").returncode == 0:
            raise Fail(f"Your .dockerignore works, but {IMAGE} was built before it: it still contains /app/{path}. "
                       f"Build it again: docker build -t {IMAGE} .", expected=f"no /app/{path}", actual=f"/app/{path} is in the image")
    return (f"The build context is down to {kb} kB, and {IMAGE} carries neither the GPS recording nor the "
            "feed token. What is not sent to the build cannot leak into the image.")
