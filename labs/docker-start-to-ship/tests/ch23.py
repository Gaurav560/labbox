"""Chapter 23: ship Busboard 1.0. The release checklist, item by item (release_check.py in the learner's folder
prints the same items; this copy is the grader's own)."""
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

from common import Fail, as_learner, compose_config, docker, instructions, need_awake, need_project

IMAGE = "busboard-api:1.0.0"
PROD_REPO = "localhost:5000/busboard-api"
BUDGET_MB = 250
SERVICES = ["db", "cache", "api", "feed", "web"]
LABELS = {"version": "1.0.0", "source": "https://git.varunpur-citybus.example/busboard", "revision": "1.0.0-release"}


def _run(cmd: list[str], here: str, timeout: int = 200, **who) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=here, capture_output=True, text=True, errors="replace", timeout=timeout, **who)


def image_items(here: str, say=lambda text: None):
    """(item, passed, detail) for every image item, one after the other; say(text) tells what takes a while."""
    r = docker("image", "inspect", IMAGE)
    if r.returncode != 0:
        yield f"{IMAGE} exists", False, "build it: docker compose build api"
        return
    img = json.loads(r.stdout)[0]
    cfg = img["Config"]
    size = img["Size"] / 1e6
    yield f"under {BUDGET_MB} MB", size < BUDGET_MB, f"{size:.0f} MB"
    user = cfg.get("User") or ""
    yield "runs as a non-root user", user.split(":")[0] not in ("", "0", "root"), user or "root"
    test = (cfg.get("Healthcheck") or {}).get("Test")
    yield "has a HEALTHCHECK", bool(test) and test != ["NONE"], "HEALTHCHECK in the Dockerfile" if test else "missing"
    labels = cfg.get("Labels") or {}
    for key, wanted in LABELS.items():
        value = labels.get(f"org.opencontainers.image.{key}", "")
        yield f"label org.opencontainers.image.{key}", value == wanted, (value if value == wanted else f"{value}, not {wanted}") if value else "missing"
    token_file = Path(here) / "secrets" / "feed_token.txt"
    token = token_file.read_text().strip().encode() if token_file.exists() else b""
    saved = subprocess.run(["docker", "save", IMAGE], capture_output=True, timeout=200).stdout
    yield "no secret in any layer", bool(token) and bool(saved) and token not in saved, "the feed token is " + ("absent" if token not in saved else "inside")
    say("scanning the image")
    scan = subprocess.run(["trivy", "image", "--scanners", "vuln", "--severity", "CRITICAL,HIGH", "--ignore-unfixed", "--quiet", "--format", "json", IMAGE],
                          capture_output=True, text=True, timeout=200)
    found = [v for t in (json.loads(scan.stdout or "{}").get("Results") or []) for v in (t.get("Vulnerabilities") or [])]
    yield "no fixable HIGH or CRITICAL finding", scan.returncode == 0 and not found, f"{len(found)} found" if scan.returncode == 0 else "the scan failed"
    lines = [x.split() for x in (Path(here) / "api" / "Dockerfile").read_text().splitlines() if x.strip().upper().startswith("FROM ")]
    stages = {x[-1] for x in lines if len(x) > 3 and x[-2].upper() == "AS"}
    bases = [next((w for w in x[1:] if not w.startswith("--")), "") for x in lines]
    unpinned = [b for b in bases if b not in stages and "@sha256:" not in b]
    yield "base images pinned by digest", bool(bases) and not unpinned, ", ".join(unpinned) or "all pinned"
    check = _run(["docker", "build", "--check", "api"], here)
    warned = "WARNING" in (check.stdout + check.stderr) or check.returncode != 0
    yield "docker build --check clean", not warned, "warnings: docker build --check api" if warned else "clean"


def _registry_digest(tag: str) -> str | None:
    r = subprocess.run(["curl", "-sI", "-H", "Accept: application/vnd.docker.distribution.manifest.v2+json",
                        f"http://127.0.0.1:5000/v2/busboard-api/manifests/{tag}"], capture_output=True, text=True, timeout=20)
    for line in r.stdout.splitlines():
        if line.lower().startswith("docker-content-digest:"):
            return line.split(":", 1)[1].strip()
    return None


def _containers() -> dict[str, list[dict]]:
    ids = docker("ps", "-q", "--filter", "label=com.docker.compose.project=busboard", "--filter", "label=com.docker.compose.oneoff=False").stdout.split()
    out: dict[str, list[dict]] = {}
    if ids:
        for c in json.loads(docker("inspect", *ids).stdout):
            out.setdefault(c["Config"]["Labels"].get("com.docker.compose.service", "?"), []).append(c)
    return out


def _production(here: str, api: list[dict]) -> tuple[bool, str]:
    """Do both files together name the api by the digest of the image that was tested, and does exactly that run?"""
    if not (Path(here) / "compose.prod.yaml").exists():
        return False, "no compose.prod.yaml"
    cfg = _run(["docker", "compose", "-f", "compose.yaml", "-f", "compose.prod.yaml", "config", "--format", "json"], here)
    if cfg.returncode != 0:
        return False, "Compose cannot use compose.prod.yaml"
    service = json.loads(cfg.stdout)["services"]["api"]
    image = service.get("image", "")
    if "@sha256:" not in image:
        return False, f"{image or 'no image'}, not a digest"
    if service.get("build"):
        return False, "compose.prod.yaml still lets the server build it"
    want = _registry_digest("1.0.0")
    if not want:
        return False, "the registry has no busboard-api:1.0.0, or does not run"
    if image.split("@")[1] != want:
        return False, "not the digest that the registry has for 1.0.0"
    tested = docker("image", "inspect", "-f", "{{json .RepoDigests}}", IMAGE)
    if tested.returncode != 0 or f"{PROD_REPO}@{want}" not in json.loads(tested.stdout or "[]"):
        return False, f"the registry's 1.0.0 is not the {IMAGE} you built last: push it"
    other = sorted({c["Config"]["Image"] for c in api} - {image})
    if other or not api:
        return False, f"the file is right, but what runs is {', '.join(other) or 'nothing'}: start it with both files"
    return True, image


def stack_items(here: str, say=lambda text: None):
    """(item, passed, detail) for every stack item, one after the other; say(text) tells what takes a while."""
    running = _containers()
    api = running.get("api", [])
    yield "production runs api 1.0.0 by digest", *_production(here, api)
    for svc in SERVICES:
        cs = running.get(svc, [])
        healthy = cs and all((c["State"].get("Health") or {}).get("Status", "healthy") == "healthy" and c["State"]["Running"] for c in cs)
        yield f"{svc} running and healthy", bool(healthy), f"{len(cs)} container(s)"
    published = sorted({svc for svc, cs in running.items() for c in cs if (c["HostConfig"].get("PortBindings") or {})})
    yield "only web is published", published == ["web"], ", ".join(published) or "nothing"
    for svc in SERVICES:
        hcs = [c["HostConfig"] for c in running.get(svc, [])]
        lacks = [what for what, there in (("memory limit", lambda h: h.get("Memory", 0) > 0), ("CPU limit", lambda h: h.get("NanoCpus", 0) > 0),
                                          ("log rotation", lambda h: (h.get("LogConfig") or {}).get("Type") == "local")) if not all(map(there, hcs))]
        yield f"{svc}: limits and log rotation", bool(hcs) and not lacks, "it does not run" if not hcs else "no " + ", no ".join(lacks) if lacks else "set"
        pols = {(h.get("RestartPolicy") or {}).get("Name") or "no" for h in hcs}
        yield f"{svc}: restart policy", bool(pols) and pols <= {"unless-stopped", "always"}, ", ".join(sorted(pols)) or "it does not run"
    if api:
        name = api[0]["Name"].lstrip("/")
        asked = time.time()
        docker("stop", name, timeout=60)
        ended = re.sub(r"(\.\d{6})\d*", r"\1", docker("inspect", "-f", "{{.State.FinishedAt}}", name).stdout.strip()).replace("Z", "+00:00")
        docker("start", name)
        took = max(0.0, datetime.fromisoformat(ended).timestamp() - asked)  # the program's own time, without Docker's tidying up
        yield "api stops in under 3 s", took < 3, f"{took:.1f} s"
        for _ in range(40):  # let it be healthy again before the next item takes its database away
            if docker("inspect", "-f", "{{.State.Health.Status}}", name).stdout.strip() == "healthy":
                break
            time.sleep(1)
    else:
        yield "api stops in under 3 s", False, "no api runs"
    db = running.get("db", [])
    back, stops = False, ""
    if db:
        name = db[0]["Name"].lstrip("/")
        # A real crash: the process killed from outside Docker (docker kill counts as a stop on purpose, and a restart
        # policy respects it). A container sharing the machine's process list can send the signal.
        pid = docker("inspect", "-f", "{{.State.Pid}}", name).stdout.strip()
        docker("run", "--rm", "--pid=host", "busybox:1.38", "kill", "-9", pid)
        say("db is killed; does it come back?")
        for second in range(1, 46):
            time.sleep(1)
            if second % 15 == 0:
                say(f"db is still down after {second} s")
            if docker("exec", name, "pg_isready", "-h", "127.0.0.1", "-q").returncode == 0:
                back = True
                break
        stops = docker("exec", name, "psql", "-U", "postgres", "-tAc", "SELECT count(*) FROM stops").stdout.strip() if back else ""
    yield "db comes back by itself after kill -9", back, "back" if back else "still down after 45 s" if db else "no db runs"
    yield "its data intact", stops.isdigit() and int(stops) >= 6, f"{stops or 'no'} stops"
    if not list((Path(here) / "backups").glob("*.dump")):
        yield "restore.sh restores the newest backup", False, "backups/ has no dump yet: run the job backup (chapter 22)"
        return
    say("restoring the newest backup")
    restore = _run(["bash", "restore.sh"], here, **as_learner())
    said = [x for x in restore.stdout.splitlines() if x.lower().startswith("restored")]
    yield ("restore.sh restores the newest backup", restore.returncode == 0 and bool(said) and any(d.isdigit() and int(d) >= 6 for d in said[-1].split()),
           said[-1][:80] if said else ((restore.stderr or restore.stdout).strip().splitlines() or ["no output"])[-1][:80])


def _verdict(items: list[tuple[str, bool, str]], command: str, done: str) -> str:
    failed = [(i, d) for i, ok, d in items if not ok]
    if failed:
        raise Fail(f"{len(items) - len(failed)} of {len(items)} release items pass. Failing: "
                   + "; ".join(f"{i} ({d})" for i, d in failed[:4]) + ("; ..." if len(failed) > 4 else "")
                   + f". The whole list: {command}",
                   expected=f"{len(items)} of {len(items)}", actual=f"{len(items) - len(failed)} of {len(items)}")
    return done


def _arguments(here: str) -> None:
    """The two new labels come in as build arguments, from compose.yaml, and say unknown when nobody gives a value."""
    build = compose_config(here)["services"]["api"].get("build") or {}
    for name in ("source", "revision"):
        given = (build.get("args") or {}).get(name.upper())
        if given != LABELS[name]:
            raise Fail(f"All items pass, but compose.yaml does not give api's build the argument {name.upper()} with the value of the task. A label that is "
                       "written into the Dockerfile stays the same for every release.", expected=f"{name.upper()}: {LABELS[name]}", actual=given or "no such argument")
    plain = docker("build", "-q", "-t", "labbox-check-23", f"{here}/api", timeout=200)  # without arguments: every slow step is in the cache
    labels = json.loads(docker("image", "inspect", "-f", "{{json .Config.Labels}}", "labbox-check-23").stdout or "null") or {}
    docker("rmi", "-f", "labbox-check-23")
    for name in ("source", "revision"):
        value = labels.get(f"org.opencontainers.image.{name}", "")
        if plain.returncode == 0 and value != "unknown":
            raise Fail(f"All items pass, but an image that somebody builds without arguments does not say unknown for its {name}. Give ARG {name.upper()} "
                       "that default in api/Dockerfile.", expected="unknown when nobody gives a value", actual=value or "an empty label")


def _bases(here: str) -> None:
    """Every pinned FROM keeps its tag, and the digest behind it belongs to that image, not to the other one."""
    ours = {name: json.loads(docker("image", "inspect", "-f", "{{json .RepoDigests}}", name).stdout or "null") or [] for name in ("python:3.15", "python:3.15-slim")}
    for image in (next(w for w in rest.split() if not w.startswith("--")) for word, rest in instructions(f"{here}/api/Dockerfile") if word == "FROM"):
        name, _, digest = image.partition("@")
        if not digest:
            continue  # a stage of this file
        name = name.removeprefix("docker.io/").removeprefix("library/")
        if ":" not in name:
            raise Fail("All items pass, but a pinned base has lost its tag. The digest is for Docker, the tag for people: nobody can see any more which Python "
                       "this is. The digest goes behind the tag.", expected="FROM python:3.15@sha256:...", actual=f"FROM {image[:40]}...")
        owner = next((n for n, digests in ours.items() if n != name and any(d.endswith(digest) for d in digests)), None)
        if owner:
            raise Fail(f"All items pass, but the digest behind {name} is the one of {owner}. Docker takes the digest and ignores the tag, so this stage does "
                       "not stand on the image its name promises.", expected=f"the digest of {name}", actual=f"the digest of {owner}")


def release_image(here: str) -> str:
    items = list(image_items(here))
    if all(ok for _, ok, _ in items):
        _bases(here)
        _arguments(here)
    return _verdict(items, "python3 release_check.py image (after a change in the files, build first: docker compose build api)", f"All {len(items)} image items pass: busboard-api:1.0.0 is small, runs as "
                    "nobody, says what it is and where it came from, carries no secret and no fixable known vulnerability, and is built "
                    "from pinned bases.")


def release_stack(here: str) -> str:
    need_project(here, "docker compose -f compose.yaml -f compose.prod.yaml up -d --wait")
    need_awake(*(f"busboard-{name}" for name in ("db-1", "cache-1", "api-1", "api-2", "feed-1", "web-1")))
    items = list(stack_items(here))
    return _verdict(items, "python3 release_check.py", f"All {len(items)} stack items pass: Busboard 1.0 runs by digest, healthy, limited "
                    "and rotated, published through one door, stops cleanly, survives a killed database with its data, "
                    "and its backup restores. Ship it.")
