#!/usr/bin/env python3
"""Busboard 1.0's release checklist: the same items as the course's grader. Run: python3 release_check.py
It builds nothing and changes almost nothing: it does stop and start api once, and kills db once, to prove they recover."""
import json
import subprocess
import time
import urllib.error
import urllib.request


class Fail(Exception):
    def __init__(self, message: str, expected=None, actual=None):
        super().__init__(message)
        self.message, self.expected, self.actual = message, expected, actual


def docker(*args: str, timeout: int = 120, check: bool = False) -> subprocess.CompletedProcess:
    r = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise Fail(f"`docker {' '.join(args)}` failed: {(r.stderr or r.stdout).strip()[-300:]}")
    return r


def inspect(name: str) -> dict | None:
    """docker inspect of a container (or None when there is no container of that name)."""
    r = docker("inspect", "--type", "container", name)
    if r.returncode != 0:
        return None
    return json.loads(r.stdout)[0]


def need_container(name: str, how: str) -> dict:
    """The container's inspect data; a kind failure when it is missing or not running."""
    c = inspect(name)
    if c is None:
        raise Fail(f"There is no container named {name} yet. {how}", expected=f"a container named {name}", actual="none")
    st = c["State"]
    if not st.get("Running"):
        tail = docker("logs", "--tail", "5", name).stdout.strip() + docker("logs", "--tail", "5", name).stderr.strip()
        raise Fail(f"{name} exists but is not running: it stopped with exit code {st.get('ExitCode')}. Its last log "
                   f"lines: {tail[-300:] or '(none)'}. Look at `docker logs {name}`, fix the cause and start it again.",
                   expected="running", actual=st.get("Status"))
    return c


_NO_PROXY = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_get(url: str, timeout: float = 5, wait: float = 0) -> tuple[int, str]:
    """GET url straight (never through the package proxy). With wait, retries until it answers or wait seconds pass."""
    deadline = time.time() + wait
    while True:
        try:
            with _NO_PROXY.open(url, timeout=timeout) as r:
                return r.status, r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", errors="replace")
        except OSError as e:
            if time.time() >= deadline:
                raise Fail(f"Nothing answered at {url} ({getattr(e, 'reason', e)}).", expected="an answer", actual="no answer")
            time.sleep(0.5)


def get_json(url: str, wait: float = 0):
    code, body = http_get(url, wait=wait)
    if code != 200:
        raise Fail(f"{url} answered {code}, not 200.", expected=200, actual=code)
    try:
        return json.loads(body)
    except ValueError:
        raise Fail(f"{url} did not answer JSON: {body[:120]!r}")

import json
import re
import subprocess
import time
from pathlib import Path


IMAGE = "busboard-api:1.0.0"
BUDGET_MB = 250
SERVICES = ["db", "cache", "api", "feed", "web"]


def _run(cmd: list[str], here: str, timeout: int = 300) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=here, capture_output=True, text=True, timeout=timeout)


def image_items(here: str) -> list[tuple[str, bool, str]]:
    """(item, passed, detail) for every image item."""
    items = []
    r = docker("image", "inspect", IMAGE)
    if r.returncode != 0:
        return [(f"{IMAGE} exists", False, "build it: docker compose build api")]
    img = json.loads(r.stdout)[0]
    cfg = img["Config"]
    size = img["Size"] / 1e6
    items.append((f"under {BUDGET_MB} MB", size < BUDGET_MB, f"{size:.0f} MB"))
    user = cfg.get("User") or ""
    items.append(("runs as a non-root user", user not in ("", "0", "root"), user or "root"))
    items.append(("has a HEALTHCHECK", bool((cfg.get("Healthcheck") or {}).get("Test")), "HEALTHCHECK in the Dockerfile"))
    labels = cfg.get("Labels") or {}
    for key, want in (("version", "1.0.0"), ("source", None), ("revision", None)):
        value = labels.get(f"org.opencontainers.image.{key}", "")
        ok = value == want if want else bool(value)
        items.append((f"label org.opencontainers.image.{key}", ok, value or "missing"))
    token_file = Path(here) / "secrets" / "feed_token.txt"
    token = token_file.read_text().strip().encode() if token_file.exists() else b""
    saved = subprocess.run(["docker", "save", IMAGE], capture_output=True, timeout=300).stdout
    items.append(("no secret in any layer", bool(token) and token not in saved, "the feed token is " + ("absent" if token not in saved else "inside")))
    scan = subprocess.run(["trivy", "image", "--severity", "CRITICAL,HIGH", "--ignore-unfixed", "--quiet", "--format", "json", IMAGE],
                          capture_output=True, text=True, timeout=300)
    found = [v for t in (json.loads(scan.stdout or "{}").get("Results") or []) for v in (t.get("Vulnerabilities") or [])]
    items.append(("no fixable HIGH or CRITICAL finding", scan.returncode == 0 and not found, f"{len(found)} found"))
    froms = [l.split()[1] for l in (Path(here) / "api" / "Dockerfile").read_text().splitlines()
             if l.strip().upper().startswith("FROM ") and len(l.split()) > 1]
    unpinned = [f for f in froms if "@sha256:" not in f and f not in ("builder",)]
    items.append(("base images pinned by digest", not unpinned, ", ".join(unpinned) or "all pinned"))
    check = _run(["docker", "build", "--check", "api"], here)
    warned = "WARNING" in (check.stdout + check.stderr) or check.returncode != 0
    items.append(("docker build --check clean", not warned, "warnings" if warned else "clean"))
    return items


def _registry_digest(tag: str) -> str | None:
    r = subprocess.run(["curl", "-sI", "-H", "Accept: application/vnd.docker.distribution.manifest.v2+json",
                        f"http://127.0.0.1:5000/v2/busboard-api/manifests/{tag}"], capture_output=True, text=True, timeout=20)
    for line in r.stdout.splitlines():
        if line.lower().startswith("docker-content-digest:"):
            return line.split(":", 1)[1].strip()
    return None


def _containers() -> dict[str, list[dict]]:
    ids = docker("ps", "-q", "--filter", "label=com.docker.compose.project=busboard").stdout.split()
    out: dict[str, list[dict]] = {}
    if ids:
        for c in json.loads(docker("inspect", *ids).stdout):
            out.setdefault(c["Config"]["Labels"].get("com.docker.compose.service", "?"), []).append(c)
    return out


def stack_items(here: str) -> list[tuple[str, bool, str]]:
    items = []
    prod = Path(here) / "compose.prod.yaml"
    cfg = _run(["docker", "compose", "-f", "compose.yaml", "-f", "compose.prod.yaml", "config", "--format", "json"], here) if prod.exists() else None
    want = _registry_digest("1.0.0")
    api_image = json.loads(cfg.stdout)["services"]["api"].get("image", "") if cfg and cfg.returncode == 0 else ""
    items.append(("production runs api 1.0.0 by digest", bool(want) and api_image.endswith(want or "-"),
                  api_image or "no compose.prod.yaml"))
    running = _containers()
    for svc in SERVICES:
        cs = running.get(svc, [])
        healthy = cs and all((c["State"].get("Health") or {}).get("Status", "healthy") == "healthy" and c["State"]["Running"] for c in cs)
        items.append((f"{svc} running and healthy", bool(healthy), f"{len(cs)} container(s)"))
    published = sorted({svc for svc, cs in running.items() for c in cs if (c["HostConfig"].get("PortBindings") or {})})
    items.append(("only web is published", published == ["web"], ", ".join(published) or "nothing"))
    for svc in SERVICES:
        cs = running.get(svc, [])
        hc = cs[0]["HostConfig"] if cs else {}
        ok = bool(hc) and hc.get("Memory", 0) > 0 and hc.get("NanoCpus", 0) > 0 and (hc.get("LogConfig") or {}).get("Type") == "local"
        items.append((f"{svc}: limits and log rotation", ok, "set" if ok else "missing"))
        pol = (hc.get("RestartPolicy") or {}).get("Name") if hc else ""
        items.append((f"{svc}: restart policy", pol in ("unless-stopped", "always", "on-failure"), pol or "none"))
    api = running.get("api", [])
    if api:
        name = api[0]["Name"].lstrip("/")
        start = time.monotonic()
        docker("stop", name, timeout=30)
        took = time.monotonic() - start
        docker("start", name)
        items.append(("api stops in under 3 s", took < 3, f"{took:.1f} s"))
    db = running.get("db", [])
    if db:
        name = db[0]["Name"].lstrip("/")
        # A real crash: the process killed from outside Docker (docker kill counts as a stop on purpose, and a restart
        # policy respects it). A container sharing the machine's process list can send the signal.
        pid = docker("inspect", "-f", "{{.State.Pid}}", name).stdout.strip()
        docker("run", "--rm", "--pid=host", "busybox:1.37", "kill", "-9", pid)
        back = False
        for _ in range(45):
            time.sleep(1)
            if docker("exec", name, "pg_isready", "-U", "postgres", "-q").returncode == 0:
                back = True
                break
        items.append(("db comes back by itself after kill -9", back, "back" if back else "still down after 45 s"))
        stops = docker("exec", name, "psql", "-U", "postgres", "-tAc", "SELECT count(*) FROM stops").stdout.strip() if back else ""
        items.append(("its data intact", stops.isdigit() and int(stops) >= 6, f"{stops or 'no'} stops"))
    restore = _run(["bash", "restore.sh"], here, timeout=180)
    items.append(("restore.sh restores the newest backup", restore.returncode == 0 and "restored" in restore.stdout,
                  (restore.stdout.strip().splitlines() or ["no output"])[-1][:80]))
    return items


def _verdict(items: list[tuple[str, bool, str]], done: str) -> str:
    failed = [(i, d) for i, ok, d in items if not ok]
    if failed:
        raise Fail(f"{len(items) - len(failed)} of {len(items)} release items pass. Failing: "
                   + "; ".join(f"{i} ({d})" for i, d in failed[:4]) + ("; ..." if len(failed) > 4 else "")
                   + ". Run python3 release_check.py for the whole list.",
                   expected=f"{len(items)} of {len(items)}", actual=f"{len(items) - len(failed)} of {len(items)}")
    return done


def release_image(here: str) -> str:
    items = image_items(here)
    return _verdict(items, f"All {len(items)} image items pass: busboard-api:1.0.0 is small, runs as nobody, says what it "
                           "is and where it came from, carries no secret and no fixable known vulnerability, and is built "
                           "from pinned bases.")


def release_stack(here: str) -> str:
    items = stack_items(here)
    return _verdict(items, f"All {len(items)} stack items pass: Busboard 1.0 runs by digest, healthy, limited and "
                           "rotated, published through one door, stops cleanly, survives a killed database with its data, "
                           "and its backup restores. Ship it.")


if __name__ == "__main__":
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    total = bad = 0
    for title, fn in (("The image", image_items), ("The stack", stack_items)):
        print(f"== {title}")
        for item, ok, detail in fn(here):
            total += 1
            bad += not ok
            print(f"  [{'PASS' if ok else 'FAIL'}] {item}: {detail}")
    print(f"{total - bad} of {total} pass" + ("" if bad else ": ship it."))
