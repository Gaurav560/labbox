"""Chapter 12: healthchecks, and start-up order that waits for health."""
import json
import re
import time

from common import Fail, compose_config, docker, need_build, need_container, need_project, tail

UP = "docker compose up -d --build --wait"
SECOND = 1_000_000_000


def _health(name: str) -> str:
    r = docker("inspect", "-f", "{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}", name)
    return r.stdout.strip() if r.returncode == 0 else "missing"


def _wait(name: str, want: str, seconds: float, failures: int = 0) -> str:
    """Wait for this state. With failures: not longer than that many more failed checks of a container that is unhealthy already."""
    deadline = time.time() + seconds
    status, before = _health(name), _failed(name)
    while time.time() < deadline and status not in (want, "missing", "none"):
        if failures and status == "unhealthy" and _failed(name) >= before + failures:
            break
        time.sleep(1)
        status = _health(name)
    return status


def _failed(name: str) -> int:
    """How many checks in a row have failed until now."""
    return int(docker("inspect", "-f", "{{if .State.Health}}{{.State.Health.FailingStreak}}{{else}}0{{end}}", name).stdout.strip() or 0)


def _last_answer(name: str) -> str:
    """What the container's last healthcheck printed."""
    log = json.loads(docker("inspect", "-f", "{{json .State.Health.Log}}", name).stdout or "null") or []
    if not log:
        return "(no check has run yet)"
    said = (log[-1].get("Output") or "").rstrip()
    if "Traceback (most recent call last)" in said and not said.splitlines()[-1].startswith(" "):
        said = said.splitlines()[-1]  # the error itself; the way to it through Python's own files says nothing here
    return tail(said, 300)


def _need_healthy(name: str, seconds: float) -> None:
    need_container(name, f"Start the project: {UP}")
    status = _wait(name, "healthy", seconds, failures=3)
    if status == "healthy":
        return
    if status == "none":
        raise Fail(f"{name} runs without a healthcheck: it was started before you wrote one. Apply the change: {UP}",
                   expected="healthy", actual="no healthcheck in the running container")
    asked = re.search(r"(?:127\.0\.0\.1|localhost|0\.0\.0\.0)[^\d]{1,4}(\d+)", docker("inspect", "-f", "{{json .Config.Healthcheck.Test}}", name).stdout)
    port = f" The check asks port {asked[1]}, and the API listens on port 8080." if name == "busboard-api-1" and asked and asked[1] != "8080" else ""
    raise Fail(f"{name} is not healthy. Its last check said: {_last_answer(name).rstrip('.')}.{port}", expected="healthy", actual=status)


def _timings(who: str, has: dict, want: dict) -> None:
    for key, value in want.items():
        if has.get(key) not in value:
            raise Fail(f"{who}: the healthcheck's {key} is not what the task asks for.", expected=f"{key} {value[0]}",
                       actual=f"{key} {has.get(key) or 'not set'}")


def healthchecks(here: str) -> str:
    services = compose_config(here).get("services") or {}
    for svc, tools in (("db", ("pg_isready", "psql")), ("cache", ("redis-cli",))):
        hc = (services.get(svc) or {}).get("healthcheck") or {}
        test = " ".join(hc.get("test") or [])
        if not test:
            raise Fail(f"{svc} has no healthcheck in compose.yaml yet.", expected=f"a healthcheck for {svc}", actual="none")
        if not any(tool in test for tool in tools):
            raise Fail(f"The healthcheck of {svc} does not ask {'Postgres' if svc == 'db' else 'Redis'} anything. The image has a small "
                       f"program for that: {tools[0]}.", expected=f"a check with {tools[0]}", actual=test[:120])
        _timings(f"{svc} in compose.yaml", hc, {"interval": ("2s",), "retries": (15,)})
    if docker("image", "inspect", "busboard-api:0.8").returncode == 0:
        need_build(here, "api")
    img = docker("image", "inspect", "-f", "{{json .Config.Healthcheck}}", "busboard-api:0.8")
    if img.returncode != 0:
        raise Fail(f"There is no image busboard-api:0.8 yet: {UP}", expected="busboard-api:0.8", actual="no such image")
    hc = json.loads(img.stdout) or {}
    test = " ".join(hc.get("Test") or [])
    if "/health/ready" not in test:
        raise Fail("busboard-api:0.8 has no HEALTHCHECK that asks /health/ready. It belongs in api/Dockerfile, and the image must be "
                   f"built again: {UP}", expected="a HEALTHCHECK that asks /health/ready", actual=test[:160] or "none")
    late = re.search(r"--(?:interval|timeout|start-period|retries)\b", test)
    if late:
        raise Fail(f"api/Dockerfile: {late[0]} stands behind CMD, so Docker took it for a part of the command, not for an option of its own. The options go "
                   "between the words HEALTHCHECK and CMD.", expected="the options before CMD", actual=f"{late[0]} in the command")
    seconds = {k: f"{hc[v] / SECOND:g}s" if hc.get(v) else None for k, v in
               (("interval", "Interval"), ("timeout", "Timeout"), ("start-period", "StartPeriod"))}
    seconds["retries"] = hc.get("Retries") or 3
    _timings("api/Dockerfile", seconds, {"interval": ("5s",), "timeout": ("3s",), "start-period": ("10s",), "retries": (3,)})
    need_project(here, UP)
    until = time.time() + 90
    for name in ("busboard-db-1", "busboard-cache-1", "busboard-api-1"):
        _need_healthy(name, max(2, until - time.time()))
    unknown = re.search(r"ERR unknown command '([^']*)'", _last_answer("busboard-cache-1"))
    if unknown:  # redis-cli ends with exit code 0 all the same
        raise Fail(f"Docker calls cache healthy, but only by luck: its check asks Redis for {unknown[1]}, and Redis answers that it knows no such command. "
                   "redis-cli ends with exit code 0 on such an answer too. The question that Redis answers with PONG is ping.",
                   expected="redis-cli ping", actual=f"unknown command '{unknown[1]}'")
    asks = " ".join(services["db"]["healthcheck"]["test"])
    early = "" if re.search(r"-h\b|--host|127\.0\.0\.1|localhost", asks) else (
        " (One thing about db: without -h 127.0.0.1 its check asks through the socket file, and that says yes too early while a new "
        "volume is still being set up.)")
    return ("db, cache and api all report healthy: Docker now knows not just that each one runs, but that each one "
            "works, by asking it every few seconds." + early)


def startup_order(here: str) -> str:
    services = compose_config(here).get("services") or {}
    wanted = {"api": ("db", "cache"), "feed": ("cache",), "web": ("api",)}
    for svc, deps in wanted.items():
        got = (services.get(svc) or {}).get("depends_on") or {}
        for dep in deps:
            cond = (got.get(dep) or {}).get("condition")
            if cond != "service_healthy":
                raise Fail(f"{svc} does not wait until {dep} is healthy.", expected=f"{svc} waits for {dep}: healthy",
                           actual={None: f"{svc} does not depend on {dep}", "service_started": f"{svc} waits only until {dep} has started"}
                           .get(cond, cond))
    need_project(here, UP)
    _need_healthy("busboard-api-1", 45)
    docker("compose", "-p", "busboard", "stop", "db", timeout=60)
    try:
        sick = _wait("busboard-api-1", "unhealthy", 75)
    finally:
        docker("compose", "-p", "busboard", "start", "db", timeout=60)
    if sick != "unhealthy":
        hc = json.loads(docker("inspect", "-f", "{{json .Config.Healthcheck}}", "busboard-api-1").stdout or "null") or {}
        if "/health/ready" in " ".join(hc.get("Test") or []):
            every, times = (hc.get("Interval") or 30 * SECOND) / SECOND, hc.get("Retries") or 3
            if every * times <= 40:
                raise Fail("Check stopped db, and api still called itself healthy 75 seconds later. Its healthcheck did ask /health/ready, and the answer was no, "
                           "but the command ended with exit code 0 all the same, and Docker looks at nothing else. What hides the error? || exit 0 or || true "
                           "behind the command does, and so does a try in Python.", expected="exit code 1 while the database is down", actual="exit code 0")
            raise Fail(f"Check stopped db, and api still called itself healthy 75 seconds later: its healthcheck runs every {every:g} seconds "
                       f"and must fail {times} times in a row. The first task asks for a quicker one.", expected="unhealthy", actual=sick)
        raise Fail("Check stopped db, and api still called itself healthy 75 seconds later. Its healthcheck must ask /health/ready, "
                   "which looks at the database, and not /health.", expected="unhealthy", actual=sick)
    back = _wait("busboard-api-1", "healthy", 75)
    if back != "healthy":
        raise Fail("Check started db again, but api did not become healthy within 75 seconds. Its last check said: "
                   + _last_answer("busboard-api-1"), expected="healthy", actual=back)
    return ("Every service now starts only when what it needs is healthy, and the checks proved the healthcheck is real: "
            "with the database stopped, api turned unhealthy; with it back, healthy again.")
