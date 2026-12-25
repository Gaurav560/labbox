"""Helpers for the Docker course's checks: the learner's own docker CLI, HTTP without the package proxy, kind failures."""
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime


HERE = ""  # the chapter's folder; check.py sets it before the chapter's tasks


class Fail(Exception):
    def __init__(self, message: str, expected=None, actual=None):
        super().__init__(message)
        self.message, self.expected, self.actual = message, expected, actual


def docker(*args: str, timeout: int = 120, check: bool = False) -> subprocess.CompletedProcess:
    r = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise Fail(f"`docker {' '.join(args)}` failed: {tail(r.stderr or r.stdout)}")
    return r


def inspect(name: str) -> dict | None:
    """docker inspect of a container (or None when there is no container of that name)."""
    r = docker("inspect", "--type", "container", name)
    if r.returncode != 0:
        return None
    return json.loads(r.stdout)[0]


def last_words(name: str, lines: int = 6, chars: int = 300) -> str:
    """The end of the container's log, as `docker logs` shows it: whole lines, a repeated line only once. When the program
    explained itself with a paragraph that starts with "Error: " (the postgres image does), the start of that paragraph."""
    r = subprocess.run(["docker", "logs", "--tail", str(max(lines, 25)), name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, errors="replace", timeout=60)
    text = [x.rstrip() for x in r.stdout.splitlines() if x.strip()]
    told = [i for i, x in enumerate(text) if x.startswith("Error: ")]
    if told:
        said = " ".join(x.strip() for x in text[told[-1]:])
        return said.rstrip(".") if len(said) <= chars else said[:chars].rsplit(" ", 1)[0].rstrip(" .,") + " .."
    kept: list[str] = []
    for line in reversed(text[-lines:]):
        if line in kept:
            continue
        if kept and sum(map(len, kept)) + len(line) > chars:
            break
        kept.insert(0, line)
    return "\n".join(kept)[-chars - 100:].rstrip(".") or "(none)"


def _keeps_dying(c: dict) -> bool:
    """True when the container's program ends again and again and its restart policy starts it each time. Between two
    tries such a container looks alive for a moment, so look a few times."""
    if c["State"].get("Restarting"):
        return True
    if not c.get("RestartCount"):
        return False
    for _ in range(4):
        time.sleep(0.5)
        again = inspect(c["Id"])
        if again is None:
            return False
        if again["State"].get("Restarting") or again["RestartCount"] > c["RestartCount"]:
            return True
    return False


def _slept(c: dict) -> bool:
    """True when the container ended because this machine was stopped (a break of the learner), not by itself. Docker then
    notes exit code 255, and a time before /run/labbox-ready, which is written at the end of every start of the machine."""
    try:
        awake = os.path.getmtime("/run/labbox-ready")
        ended = datetime.fromisoformat(re.sub(r"(\.\d{6})\d*", r"\1", c["State"]["FinishedAt"]).replace("Z", "+00:00"))
    except (OSError, KeyError, ValueError):
        return False
    return c["State"].get("ExitCode") == 255 and ended.timestamp() < awake


def busboard() -> list[tuple[str, str, str]]:
    """Every container of the project busboard, also the stopped ones: its service, the folder of the compose.yaml that
    made it, and all the Compose files of that start."""
    label = "|".join('{{.Label "com.docker.compose.%s"}}' % x for x in ("service", "project.working_dir", "project.config_files"))
    r = docker("ps", "-a", "--filter", "label=com.docker.compose.project=busboard", "--format", label)
    return [(x[0], x[1].rstrip("/"), x[2]) for x in (line.split("|", 2) for line in r.stdout.splitlines()) if len(x) == 3]


def start_again(*stopped: dict) -> str:
    """The command that brings stopped containers back: docker start, or for Busboard's own Compose in this chapter's
    folder (with both files, if they were started from both). A container's own label may name an earlier chapter's
    folder: Compose keeps a container that did not change."""
    labels = stopped[0]["Config"].get("Labels") or {}
    if "com.docker.compose.project" not in labels:
        return "docker start " + " ".join(c["Name"].lstrip("/") for c in stopped)
    folder = (HERE if labels["com.docker.compose.project"] == "busboard" else "") or labels.get("com.docker.compose.project.working_dir")
    production = any(f"{folder}/compose.prod.yaml" in files for _, _, files in busboard())
    return f"cd {folder} && docker compose {'-f compose.yaml -f compose.prod.yaml ' if production else ''}up -d --wait"


def need_awake(*names: str) -> None:
    """The machine stops some minutes after the learner has closed the page, and its containers stop with it. A kind
    failure that says so, with the one command that starts all of these again."""
    slept = [c for c in map(inspect, names) if c and not c["State"].get("Running") and _slept(c)]
    if slept:
        said = [c["Name"].lstrip("/") for c in slept]
        raise Fail(f"{', '.join(said[:-1])}{' and ' if said[1:] else ''}{said[-1]} {'are' if said[1:] else 'is'} stopped: this machine "
                   f"went to sleep during your break, and its containers stopped with it. Start {'them' if said[1:] else 'it'} again, "
                   f"then press Check: {start_again(*slept)}", expected="running", actual="stopped by the break")


def _cut_off(name: str) -> None:
    """A docker compose up that ends in the middle (an error in one service, Ctrl + C) while it replaces containers can leave
    the new one as 4cdf25f937d2_NAME. Compose never gives that one its name back, so the learner would run up for ever."""
    named = docker("ps", "-a", "--filter", "label=com.docker.compose.project", "--format", "{{.Names}}").stdout.split()
    half = next((x for x in named if re.fullmatch(r"[0-9a-f]{12}_" + re.escape(name), x)), None)
    if half:
        again = start_again(inspect(half)).replace(" && docker compose", " && docker compose down && docker compose", 1)
        raise Fail(f"The container {name} is there, but under another name: {half}. An earlier docker compose up ended while it was replacing "
                   f"the container, and Compose does not repair the name by itself. Take the project down and start it again (what the "
                   f"volumes hold stays): {again}", expected=name, actual=half)


def need_container(name: str, how: str) -> dict:
    """The container's inspect data; a kind failure when it is missing, never started, stopped or restarting forever."""
    c = inspect(name)
    if c is None:
        _cut_off(name)
        raise Fail(f"There is no container named {name} yet. {how}", expected=f"a container named {name}", actual="none")
    st = c["State"]
    if st.get("Status") == "created" and "com.docker.compose.project" in (c["Config"].get("Labels") or {}) and (
            not st.get("Error") or "context canceled" in st["Error"]):  # canceled: Compose gave up because of another service
        raise Fail(f"{name} was created, but never started: docker compose up gave up before that, perhaps because of another service. Run "
                   f"it once more and read its last lines: {start_again(c)}", expected="running", actual="created, never started")
    if st.get("Status") == "created":
        raise Fail(f"{name} was created, but its program never started. Docker's reason: {st.get('Error') or '(none given)'}. "
                   "Fix the command and run it again.", expected="running", actual="created")
    if _keeps_dying(c):
        raise Fail(f"{name} does not stay up: its program ends, the restart policy starts it again, and it ends again. Its "
                   f"last log lines: {last_words(name)}. Fix that cause, then run it again.",
                   expected="running", actual="restarting again and again")
    need_awake(name)
    if not st.get("Running"):
        next_step = f"Start it again: {start_again(c)}" if st.get("ExitCode") == 0 else "Fix that cause, then run it again."
        raise Fail(f"{name} exists but is not running: it stopped with exit code {st.get('ExitCode')}. Its last log "
                   f"lines: {last_words(name)}. {next_step}", expected="running", actual=st.get("Status"))
    return c


def commands_of(path) -> str:
    """A script or config file without its comment lines ('' when the file is missing)."""
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def answer_lines(path, what: str) -> list[str]:
    """The lines of an answer file that are not comments ([] when there is none yet)."""
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        raise Fail(f"{path} is missing. Make the file again and write {what} in it.", expected=str(path), actual="no such file")
    return [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def answer_line(path, what: str) -> str:
    """The first of these lines ('' when there is none yet)."""
    return next(iter(answer_lines(path, what)), "")


def run_again(here: str, script: str, name: str, timeout: int = 60) -> dict:
    """Run the learner's own script once more, while its container is still there, and return the new container: a script
    worth keeping works every time."""
    before = inspect(name)
    try:
        r = subprocess.run(["bash", script], cwd=here, capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise Fail(f"Check ran your {script}, and it did not come back within {timeout} seconds. Is -d missing, so that it "
                   "waits for the container to end?", expected="a container in the background", actual="still waiting")
    out = (r.stderr.strip() or r.stdout.strip())[-300:]
    if "is already in use by container" in r.stderr:
        raise Fail(f"Check ran your {script} again, and Docker answered Conflict: the name {name} is still taken by the "
                   f"container that was there. Begin {script} with a line that removes the old one: docker rm -f {name}.",
                   expected=f"a new {name}", actual="Conflict, the name is already in use")
    if r.returncode != 0:
        raise Fail(f"Check ran your {script} again, and it failed: {out}", expected="exit code 0", actual=r.returncode)
    after = inspect(name)
    if after is None or (before and after["Id"] == before["Id"]):
        raise Fail(f"A container named {name} runs, but {script} did not start it: running {script} made no new one. Write "
                   f"the command in {script}, so that anybody can start {name} the same way.",
                   expected=f"{script} starts {name}", actual="the container from before" if after else "no container")
    return need_container(name, f"Write the docker run command in {script}.")


def tail(text: str, chars: int = 300) -> str:
    """The end of a longer output, in whole lines."""
    kept: list[str] = []
    for line in reversed([x.rstrip() for x in text.splitlines() if x.strip()]):
        if kept and sum(map(len, kept)) + len(line) > chars:
            break
        kept.insert(0, line)
    return "\n".join(kept)[-2 * chars:] or "(nothing)"


def build_error(r: subprocess.CompletedProcess, chars: int = 300) -> str:
    """Why a build failed: the last lines the failing step printed, then BuildKit's own reason. Without a step (the
    Dockerfile itself is wrong) the end of the output, without BuildKit's lines about its progress."""
    out = (r.stdout + r.stderr).splitlines()
    step = [i for i, x in enumerate(out) if x.startswith(" > [")]
    if step:
        end = next((i for i in range(step[-1] + 1, len(out)) if out[i].startswith("------")), len(out))
        said = [re.sub(r"^\d+\.\d+ ", "", x) for x in out[step[-1] + 1:end]]
        why = [x for x in out[end:] if x.startswith("ERROR")]
        return tail("\n".join(said), chars) + ("\n" + why[-1] if why else "")
    return tail("\n".join(x for x in out if not re.match(r"#\d+ (\[|DONE|CACHED|sha256|transferring|building|\.\.\.)", x)), chars)


def reason(r: subprocess.CompletedProcess) -> str:
    """Why docker refused, short: without the help line and without the long chain of the runtime's inner errors."""
    text = " ".join(x.strip() for x in (r.stderr.strip() or r.stdout.strip()).splitlines() if x.strip() and not x.startswith("Run 'docker"))
    for mark in ("error during container init: ", "Error response from daemon: "):
        if mark in text:
            text = text.split(mark)[-1]
            break
    return text[-300:] or "(no message)"


def compose_config(here: str, *files: str) -> dict:
    """What Compose understands in the chapter's folder (all files merged); a kind failure when it cannot read them."""
    args = ["docker", "compose", *[x for f in files for x in ("-f", f)], "config", "--format", "json"]
    r = subprocess.run(args, cwd=here, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        why = tail(r.stderr)
        if "false schema" in why:
            why += ". (Compose knows no such key at this place: it is misspelled, or it belongs under another key.)"
        raise Fail(f"Compose cannot use {' with '.join(files) or 'compose.yaml'}: {why}",
                   expected="a valid Compose file", actual="an error")
    return json.loads(r.stdout)


def need_project(here: str, how: str = "docker compose up -d --build --wait") -> None:
    """Busboard runs, and from this chapter's folder: every chapter uses the project name busboard, so an earlier chapter's
    containers would answer to the same names. One container from this folder is enough: Compose keeps a container whose
    description is still the same, with the folder that made it (from chapter 12 to 13 the api; web always changes, because
    its files come from the chapter's folder). A compose.yaml that Compose cannot read is said first: then nothing that
    runs comes from it."""
    compose_config(here)
    made = busboard()
    folders = sorted({folder for _, folder, _ in made})
    if not any(service == "api" for service, _, _ in made):
        raise Fail(f"Busboard's api is not running. Start the project: cd {here} && {how}", expected="the project busboard, running",
                   actual="no container of its api service")
    if here.rstrip("/") not in folders:
        raise Fail(f"The Busboard that runs now was started from {folders[-1]}, an earlier chapter's folder. Start this chapter's: "
                   f"cd {here} && {how}", expected=here, actual=folders[-1])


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


def need_registry(how: str) -> dict:
    """The learner's own registry: its container runs, is published as port 5000, and answers there."""
    c = need_container("registry", how)
    ports = sorted({p["HostPort"] for p in (c["NetworkSettings"].get("Ports") or {}).get("5000/tcp") or []})
    if "5000" not in ports:
        raise Fail("The container registry runs, but its port 5000 is not published as port 5000 of this machine.",
                   expected="port 5000 of this machine", actual=f"port {', '.join(ports)}" if ports else "not published at all")
    try:
        http_get("http://127.0.0.1:5000/v2/", wait=20)
    except Fail:
        raise Fail(f"The container registry runs, but nothing answers on port 5000. Its last log lines: {last_words('registry')}",
                   expected="an answer on port 5000", actual="no answer")
    return c


def registry_digest(repo: str, tag: str, wait: float = 5) -> str | None:
    """The digest under which the learner's registry (port 5000) has repo:tag; None when it has none, or does not answer."""
    kinds = ("application/vnd.docker.distribution.manifest.v2+json", "application/vnd.oci.image.manifest.v1+json",
             "application/vnd.oci.image.index.v1+json", "application/vnd.docker.distribution.manifest.list.v2+json")
    ask = urllib.request.Request(f"http://127.0.0.1:5000/v2/{repo}/manifests/{tag}", method="HEAD", headers={"Accept": ", ".join(kinds)})
    until = time.time() + wait
    while True:
        try:
            with _NO_PROXY.open(ask, timeout=5) as r:
                return r.headers.get("Docker-Content-Digest")
        except urllib.error.HTTPError:
            return None
        except OSError:
            if time.time() >= until:
                return None
            time.sleep(0.5)


def get_json(url: str, wait: float = 0):
    code, body = http_get(url, wait=wait)
    if code != 200:
        raise Fail(f"{url} answered {code}, not 200.", expected=200, actual=code)
    try:
        return json.loads(body)
    except ValueError:
        raise Fail(f"{url} did not answer JSON: {body[:120]!r}")
