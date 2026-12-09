"""Chapter 12: healthchecks, and start-up order that waits for health."""
import json
import subprocess
import time
from pathlib import Path

from common import Fail, docker


def _config(here: str) -> dict:
    r = subprocess.run(["docker", "compose", "-f", str(Path(here) / "compose.yaml"), "config", "--format", "json"],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise Fail(f"compose.yaml is not valid: {r.stderr.strip()[-300:]}")
    return json.loads(r.stdout)


def _health(name: str) -> str:
    r = docker("inspect", "-f", "{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}", name)
    return r.stdout.strip() if r.returncode == 0 else "missing"


def _wait(name: str, want: str, seconds: int) -> str:
    deadline = time.time() + seconds
    status = _health(name)
    while time.time() < deadline and status != want:
        time.sleep(1)
        status = _health(name)
    return status


def healthchecks(here: str) -> str:
    cfg = _config(here)
    for svc in ("db", "cache"):
        if not cfg["services"].get(svc, {}).get("healthcheck", {}).get("test"):
            raise Fail(f"{svc} has no healthcheck in compose.yaml yet.", expected=f"a healthcheck for {svc}", actual="none")
    img = docker("image", "inspect", "-f", "{{json .Config.Healthcheck}}", "busboard-api:0.8")
    if img.returncode != 0:
        raise Fail("There is no image busboard-api:0.8 yet: docker compose up -d --build --wait")
    hc = json.loads(img.stdout) or {}
    if "/health/ready" not in " ".join(hc.get("Test") or []):
        raise Fail("busboard-api:0.8 has no HEALTHCHECK that asks /health/ready. Add it to api/Dockerfile and rebuild.",
                   expected="HEALTHCHECK ... /health/ready", actual=" ".join(hc.get("Test") or []) or "none")
    for name in ("busboard-db-1", "busboard-cache-1", "busboard-api-1"):
        status = _wait(name, "healthy", 60)
        if status != "healthy":
            raise Fail(f"{name} is not healthy. Start the project with docker compose up -d --build --wait, and look at "
                       f"docker inspect -f '{{{{json .State.Health}}}}' {name}.", expected="healthy", actual=status)
    return ("db, cache and api all report healthy: Docker now knows not just that each one runs, but that each one "
            "works, by asking it every few seconds.")


def startup_order(here: str) -> str:
    cfg = _config(here)
    wanted = {"api": {"db", "cache"}, "feed": {"cache"}, "web": {"api"}}
    for svc, deps in wanted.items():
        got = cfg["services"].get(svc, {}).get("depends_on") or {}
        for dep in deps:
            cond = (got.get(dep) or {}).get("condition")
            if cond != "service_healthy":
                raise Fail(f"{svc} does not wait for {dep} to be healthy: under {svc}'s depends_on, give {dep} the "
                           "condition service_healthy.", expected=f"{dep}: service_healthy", actual=cond or "no condition")
    if _health("busboard-api-1") != "healthy":
        raise Fail("busboard-api-1 is not healthy, so the checks cannot try the next part. docker compose up -d --wait")
    docker("compose", "-p", "busboard", "stop", "db", timeout=60)
    try:
        sick = _wait("busboard-api-1", "unhealthy", 45)
    finally:
        docker("compose", "-p", "busboard", "start", "db", timeout=60)
    if sick != "unhealthy":
        raise Fail("With db stopped, api never became unhealthy: does its HEALTHCHECK ask /health/ready (which checks "
                   "the database), not /health?", expected="unhealthy within 45 s", actual=sick)
    back = _wait("busboard-api-1", "healthy", 60)
    if back != "healthy":
        raise Fail("db came back, but api did not become healthy again within a minute.", expected="healthy", actual=back)
    return ("Every service now starts only when what it needs is healthy, and the checks proved the healthcheck is real: "
            "with the database stopped, api turned unhealthy; with it back, healthy again.")
