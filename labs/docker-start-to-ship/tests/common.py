"""Helpers for the Docker course's checks: the learner's own docker CLI, HTTP without the package proxy, kind failures."""
import difflib
import json
import os
import pwd
import re
import signal
import subprocess
import tempfile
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
    text = [x.rstrip() for x in r.stdout.splitlines() if x.strip(" ~^-")]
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


def _own_name(name: str) -> None:
    """busboard-db-1 is missing, but its service has a container under another name: compose.yaml gives it one with container_name."""
    service = re.fullmatch(r"busboard-([\w-]+?)-\d+", name)
    if not service:
        return
    r = docker("ps", "-a", "--filter", "label=com.docker.compose.project=busboard", "--filter", f"label=com.docker.compose.service={service[1]}",
               "--filter", "label=com.docker.compose.oneoff=False", "--format", "{{.Names}}")
    others = [x for x in r.stdout.split() if not re.search(rf"busboard-{re.escape(service[1])}-\d+$", x)]
    if others:
        raise Fail(f"The container of {service[1]} is called {others[0]}: compose.yaml gives it that name with container_name. Take that line out and run "
                   f"docker compose up -d. The lessons, their commands and Check use the name that Compose gives by itself, {name}.",
                   expected=name, actual=others[0])


def _lost_file(c: dict, said: str) -> str:
    """Python's "can't open file" with the option of docker run that is behind it ('' for any other text)."""
    found = re.search(r"can't open file '/*(/[^']+)'", said)
    if not found:
        return ""
    folder, file = os.path.split(found[1])
    there = {m["Destination"].rstrip("/"): m["Source"] for m in c.get("Mounts") or []}
    if folder == "/":
        return f"Python looked for {file} in the folder /, because no working folder is set: -w /app is missing"
    if folder in there:
        return f"The folder {there[folder]} is mounted at {folder}, and it has no {file}: compare the name with the files in that folder"
    return f"No folder of this machine is mounted at {folder}: the option -v is missing, or it stands after the image name"


def _port_taken(name: str, said: str, again: str = "") -> None:
    """Docker's "port is already allocated", with the one who has the port and the way out."""
    name = (re.findall(r"on endpoint ([\w.-]+) \(", said) or [name])[-1]
    found = re.search(r":(\d+) failed: port is already allocated|:(\d+)(?:/tcp)?: address already in use", said)
    if not found:
        return
    port = found[1] or found[2]
    holders = [x for x in docker("ps", "--filter", f"publish={port}", "--format", "{{.Names}}").stdout.split() if x != name]
    if holders:
        who, out = f"the container {holders[0]} has it", f"Remove that one if you do not need it any more (docker rm -f {holders[0]})"
    elif found[1]:  # it was taken a moment ago, and is free now
        who, out = "another container had it", "It is free now"
    else:
        who, out = "a program of this machine, outside Docker, listens on it", f"Stop that program (ss -ltnp | grep {port} shows it)"
    raise Fail(f"{name} could not start: port {port} of this machine is taken, {who}. {out}, then " + (f"apply the file again: {again}" if again else
               f"start {name} again."),
               expected=f"port {port} free for {name}", actual=f"taken by {holders[0]}" if holders else "taken")


def need_container(name: str, how: str) -> dict:
    """The container's inspect data; a kind failure when it is missing, never started, stopped or restarting forever."""
    c = inspect(name)
    if c is None:
        _cut_off(name)
        _own_name(name)
        raise Fail(f"There is no container named {name} yet. {how}", expected=f"a container named {name}", actual="none")
    st = c["State"]
    if st.get("Status") == "created" and "com.docker.compose.project" in (c["Config"].get("Labels") or {}) and (
            not st.get("Error") or "context canceled" in st["Error"]):  # canceled: Compose gave up because of another service
        raise Fail(f"{name} was created, but never started: docker compose up gave up before that, perhaps because of another service. Run "
                   f"it once more and read its last lines: {start_again(c)}", expected="running", actual="created, never started")
    if st.get("Status") == "created":
        why = (st.get("Error") or "(none given)").split("error during container init: ")[-1]
        _port_taken(name, why, start_again(c) if "com.docker.compose.project" in (c["Config"].get("Labels") or {}) else "")
        option = re.search(r'exec: "(-[^"]+)"', why)
        if option:
            raise Fail(f"{name} was created, but its program never started: {option[1]} stands after the image name, so Docker took it for the "
                       "program. Every option of docker run goes before the image name. Move it, and run the command again.",
                       expected="running", actual=f"created, with {option[1]} as its program")
        raise Fail(f"{name} was created, but its program never started. Docker's reason: {why}. "
                   "Fix the command and run it again.", expected="running", actual="created")
    if _keeps_dying(c):
        said = last_words(name)
        raise Fail(f"{name} does not stay up: its program ends, the restart policy starts it again, and it ends again. Its "
                   f"last log lines: {said}. {_lost_file(c, said) or 'Fix that cause, then run it again'}.",
                   expected="running", actual="restarting again and again")
    need_awake(name)
    if not st.get("Running") and st.get("ExitCode") in (137, 143) and not st.get("OOMKilled"):
        raise Fail(f"{name} exists but does not run: it was stopped from outside (exit code {st['ExitCode']}: docker stop, docker kill or the "
                   f"like). Start it again: {start_again(c)}", expected="running", actual="stopped")
    if not st.get("Running"):
        said = last_words(name)
        next_step = f"Start it again: {start_again(c)}" if st.get("ExitCode") == 0 else (_lost_file(c, said) or "Fix that cause, then run it again") + "."
        raise Fail(f"{name} exists but is not running: it stopped with exit code {st.get('ExitCode')}. Its last log "
                   f"lines: {said}. {next_step}", expected="running", actual=st.get("Status"))
    return c


def commands_of(path) -> str:
    """A script or config file without its comment lines ('' when the file is missing)."""
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def instructions(path) -> list[tuple[str, str]]:
    """A Dockerfile as (INSTRUCTION, the rest), each on one line: without comments, with backslashes and heredocs joined."""
    text = re.sub(r"\\[ \t]*\n", " ", commands_of(path))
    text = re.sub(r"(?ms)^([^\n]*<<-?[\"']?(\w+)[\"']?[^\n]*)\n(.*?)^\s*\2[ \t]*$", lambda m: (m[1] + " ; " + m[3]).replace("\n", " ; "), text)
    return [(x.split(None, 1)[0].upper(), " ".join(x.split(None, 1)[1].split())) for x in text.splitlines() if len(x.split(None, 1)) == 2]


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


def behind_a_hash(path, pattern: str, name: str) -> None:
    """The answer stands in the file, but on a line that begins with #."""
    text = open(path, encoding="utf-8", errors="replace").read()
    if re.search(rf"(?mi)^[ \t]*#(?!\s*TODO).*(?:{pattern})", text):
        raise Fail(f"Your answer stands in {name}, but behind a #, so the line is a comment. Write it on a line of its own, without the #.",
                   expected="a line without #", actual="a comment")


def nearly(answer: str, secret: str) -> None:
    """A copied token or key with a letter lost, or in other capitals: say that it is nearly right, and do not send the learner searching again."""
    if any(difflib.SequenceMatcher(None, word.strip("\"'.,").lower(), secret.lower()).ratio() > 0.9 for word in answer.split()):
        raise Fail("That is nearly it, but not letter for letter: something was lost or changed on the way. Copy it once more, whole, with small and capital "
                   "letters as they are.", expected=f"{len(secret)} characters, exactly as the file has them", actual=answer[:120])


def as_learner() -> dict:
    """For subprocess: the learner's own script runs as the learner, not as root like the checks. A file that it writes stays theirs,
    $(id -u) is their number, and buildx finds their builders."""
    if os.geteuid() != 0:
        return {}
    try:
        who = pwd.getpwnam("learner")
    except KeyError:
        return {}
    return dict(user=who.pw_uid, group=who.pw_gid, extra_groups=os.getgrouplist(who.pw_name, who.pw_gid),
                env=os.environ | {"HOME": who.pw_dir, "USER": who.pw_name, "LOGNAME": who.pw_name})


def _run_script(here: str, script: str, name: str, timeout: int) -> subprocess.CompletedProcess:
    """bash SCRIPT in the chapter's folder. A docker run without -d would never come back: that is seen after a few seconds, when the
    container runs and its docker run is still there."""
    old = inspect(name)
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        p = subprocess.Popen(["bash", script], cwd=here, stdin=subprocess.DEVNULL, stdout=out, stderr=err, start_new_session=True, **as_learner())
        began = seen = time.time()
        attached = False
        while p.poll() is None and time.time() - began < timeout and not attached:
            time.sleep(0.1)
            if time.time() - seen > 3:
                seen, c = time.time(), inspect(name)
                if c and (not old or c["Id"] != old["Id"]) and c["State"].get("Running"):
                    alive = subprocess.run(["ps", "-o", "args=", "-s", str(p.pid)], capture_output=True, text=True).stdout.splitlines()
                    attached = any(re.match(r"\S*docker\s(?:.*\s)?run\s", x) and re.search(rf"--name[= ]{re.escape(name)}(?:\s|$)", x) for x in alive)
        said = [(f.seek(0), f.read().decode("utf-8", errors="replace"))[1] for f in (out, err)]
        if p.poll() is None:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            if attached:
                raise Fail(f"Check ran your {script}, and it does not come back: {name} runs in the foreground, and the script waits for its end. "
                           "Run it in the background: docker run -d.", expected="a container in the background", actual="still waiting")
            raise Fail(f"Check ran your {script}, and it did not come back within {timeout} seconds. The last thing it said: "
                       f"{tail(said[0] + said[1], 200)}", expected="a script that ends", actual="still waiting")
        return subprocess.CompletedProcess(["bash", script], p.returncode, *said)


SCRIPT_SAID: list[str] = [""]  # what the learner's script printed when Check ran it last


def script_error(*made: str) -> str:
    """The last complaint in it, as a sentence for a message ('' when there was none). That a container of these names is not there
    to be removed is no fault."""
    said = [x.strip() for x in SCRIPT_SAID[0].splitlines() if re.search(r"rror|denied|not exist|refused|no such|not found|invalid", x)
            and not any(x.rstrip().endswith(f"No such container: {name}") for name in made)]
    return f" The script said: {tail(said[-1], 200)}" if said else ""


def run_again(here: str, script: str, name: str, timeout: int = 60) -> dict:
    """Run the learner's own script once more, while its container is still there, and return the new container: a script
    worth keeping works every time."""
    before = inspect(name)
    r = _run_script(here, script, name, timeout)
    SCRIPT_SAID[0] = r.stdout + r.stderr
    after = inspect(name)
    new = after is not None and (before is None or after["Id"] != before["Id"])
    names = list(dict.fromkeys(re.findall(r"--name[ =]+[\"']?([\w.-]+)", commands_of(f"{here}/{script}"))))
    if not new and names and name not in names:
        raise Fail(f"Check ran your {script}: it makes a container named {' and '.join(names)}, and the task asks for the name {name}. The name "
                   f"stands in the docker run line: --name {name}.", expected=f"a container named {name}", actual=", ".join(names))
    if not new and not re.search(r"\b(?:run|create)\b", commands_of(f"{here}/{script}")):
        raise Fail(f"Check ran your {script}, and it started no new {name}: no docker run stands in it. The command, the ports and the folders of a container "
                   f"are fixed for its whole life. So remove the old one (docker rm -f {name}), and start a new one with docker run.",
                   expected=f"a new {name}", actual="the container from before" if after else "no container")
    taken = re.findall(r'container name "/([^"]+)" is already in use', r.stderr)
    if taken and (not new or r.returncode != 0):
        raise Fail(f"Check ran your {script} again, and Docker answered Conflict: the name {taken[0]} is still taken by the "
                   f"container that was there. Begin {script} with a line that removes the old one: docker rm -f {taken[0]}.",
                   expected=f"a new {taken[0]}", actual="Conflict, the name is already in use")
    if r.returncode != 0 and not (new and after["State"].get("Running")):  # a last line like curl may fail, and the container is there
        _port_taken(name, r.stderr)
        if new:
            need_container(name, "")  # Docker made it and could not start it: it knows why
        raise Fail(f"Check ran your {script}, and it failed: {reason(r)}", expected="exit code 0", actual=r.returncode)
    if after is None:
        if name in names and "--rm" in commands_of(f"{here}/{script}"):
            raise _gone(name)
        raise Fail(f"Check ran your {script}, and there is still no container named {name}. " + (
            f"--name {name} stands in the script: is it before the image name? What comes behind the image name goes to the program, not to Docker."
            if name in names else f"The name belongs in the docker run line: --name {name}."), expected=f"a container named {name}", actual="none")
    if not new:
        raise Fail(f"Check ran your {script}, and the {name} from before is still there: {script} made no new one, so a change in "
                   f"{script} would never reach it. Remove the old one first (docker rm -f {name}), then start it with docker run.",
                   expected=f"a new {name}", actual="the container from before")
    if inspect(name) is None:
        raise _gone(name)
    return need_container(name, f"Write the docker run command in {script}.")


def _gone(name: str) -> Fail:
    """A container that was there a moment ago: with --rm nothing stays of it when its program ends."""
    return Fail(f"{name} started, and a moment later it was gone: its program had ended, and --rm removed the container together with its log. "
                f"Take --rm out and start it again. Then docker logs {name} shows why it ends.",
                expected=f"a container named {name}, running", actual="ended, and removed by --rm")


def container_of(here: str, script: str, name: str, how: str, timeout: int = 60, twice: bool = True) -> dict:
    """The container as the learner's script makes it now. Check runs the script itself, so nobody is told about a mistake
    that is repaired in the script already, but still lives in an older container. Twice when there was no container
    yet: a script worth keeping works every time. (Not twice for a database: the second run would remove it while it is
    still setting itself up. Its check runs the script again later.)"""
    before = inspect(name)
    if not commands_of(f"{here}/{script}").strip():
        state = "has no command yet" if os.path.exists(f"{here}/{script}") else "is missing"
        if before:
            raise Fail(f"A container named {name} is there, but {script} {state}. Write the commands that start it in "
                       f"{script}, so that anybody can start {name} the same way.", expected=f"{script} starts {name}", actual=f"{script} {state}")
        raise Fail(f"There is no container named {name} yet, and {script} {state}. {how}", expected=f"a container named {name}", actual="none")
    c = run_again(here, script, name, timeout)
    return c if before or not twice else run_again(here, script, name, timeout)


def _published(c: dict) -> list[tuple[str, str]]:
    """(port of this machine, port in the container) for every published port."""
    return [(p["HostPort"], k.split("/")[0]) for k, v in (c["NetworkSettings"].get("Ports") or {}).items() for p in v or []]


def need_port(c: dict, port: int, inside: int = 8080) -> None:
    """The container is behind this port of this machine: published there, or on the machine's own network (--network host)."""
    name, out = c["Name"].lstrip("/"), _published(c)
    if c["HostConfig"].get("NetworkMode") == "host" or any(host == str(port) for host, _ in out):
        return
    if out:
        raise Fail(f"{name} is published on port {out[0][0]} of this machine, not on {port}. In -p, this machine's port is on the left and "
                   f"the container's on the right: -p {port}:{inside}.", expected=f"0.0.0.0:{port} -> {inside}", actual=f"0.0.0.0:{out[0][0]} -> {out[0][1]}")
    raise Fail(f"{name} is running, but it publishes no port, so nothing outside the container can reach it. Start it with "
               f"-p {port}:{inside}.", expected=f"0.0.0.0:{port} -> {inside}", actual="no published port")


def wrong_inside(c: dict, port: int, inside: int = 8080) -> None:
    """Nothing answers behind the port: is it because -p leads to a port in the container on which nothing listens?"""
    behind = [i for host, i in _published(c) if host == str(port)]
    if behind and str(inside) not in behind:
        raise Fail(f"Port {port} of this machine leads to port {behind[0]} of {c['Name'].lstrip('/')}, and nothing listens there: the program inside listens on "
                   f"{inside}. The container's port is on the right of the colon: -p {port}:{inside}.",
                   expected=f"0.0.0.0:{port} -> {inside}", actual=f"0.0.0.0:{port} -> {behind[0]}")


def ask(c: dict, port: int, path: str, inside: int = 8080, wait: float = 15):
    """The JSON that the container answers behind this port of this machine; when nothing answers, the reason."""
    name = c["Name"].lstrip("/")
    try:
        return get_json(f"http://127.0.0.1:{port}{path}", wait=wait)
    except Fail as f:
        if inspect(name) is None:
            raise _gone(name)
        need_container(name, "")  # its program may have ended meanwhile
        wrong_inside(c, port, inside)
        raise Fail(f"{f.message} The last log lines of {name}: {last_words(name)}", f.expected, f.actual)


def same_image(c: dict, image: str) -> bool:
    """The container was started from this name (with docker.io in front, too), or from the same image by its digest or id. Another tag is
    another name, also on a day when both mean the same bytes: tomorrow they may not."""
    ref = c["Config"]["Image"].removeprefix("docker.io/").removeprefix("library/")
    name = ref.partition("@")[0]
    if name == image:
        return True
    if "@" not in ref and not re.fullmatch(r"(?:sha256:)?[0-9a-f]{12,64}", ref):
        return False
    return docker("image", "inspect", "-f", "{{.Id}}", image).stdout.strip() == c["Image"]


def sees_folder(c: dict, folder: str) -> bool:
    """The folder of this machine is mounted in the container: itself, or a folder above it."""
    above = [m["Source"].rstrip("/") for m in c["Mounts"] if m["Type"] == "bind"]
    return any(folder == x or folder.startswith(x + "/") for x in above)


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
        said = [x for x in said if not x.startswith(("[notice]", "WARNING: Running pip as the 'root' user"))]  # pip says these after every error
        why = [x for x in out[end:] if x.startswith(("ERROR", "failed to solve"))]
        return tail("\n".join(said), chars) + ("\n" + why[-1] if why else "")
    return tail("\n".join(x for x in out if not re.match(r"#\d+ (\[|DONE|CACHED|sha256|transferring|building|\.\.\.)", x)), chars)


def need_build(here: str, service: str) -> None:
    """The service builds from the files as they are now. When it does not, an old image goes on living under the tag, and the learner would be
    told about that one. Quick: every step that did not change is in the cache."""
    try:
        r = subprocess.run(["docker", "compose", "--progress", "plain", "build", service], cwd=here, capture_output=True, text=True, errors="replace", timeout=240)
    except subprocess.TimeoutExpired:
        raise Fail(f"Check began to build {service}, and it was not done after four minutes. Build it yourself first (docker compose build {service}): what is "
                   "ready is kept. Then press Check again.", expected="a finished build", actual="still building")
    if r.returncode != 0:
        raise Fail(f"{service} does not build from your files as they are now, so the image that is here is an older one. {build_error(r)}",
                   expected=f"docker compose build {service} without an error", actual="the build stops")


def same_files(c: dict, image: str) -> bool:
    """The container was made from the image that has this name now: the same layers. (A label more or less does not count.)"""
    layers = [docker("image", "inspect", "-f", "{{json .RootFS.Layers}}", x).stdout.strip() for x in (c["Image"], image)]
    return not layers[0] or layers[0] == layers[1]


def reason(r: subprocess.CompletedProcess) -> str:
    """Why docker refused, short: without the help line and without the long chain of the runtime's inner errors."""
    lost = re.findall(r"Unable to find image '([^']+)' locally", r.stderr)
    if lost and re.search(r"pull access denied|not found|manifest unknown", r.stderr):
        return (f"there is no image {lost[-1]}: not on this machine, and the registry has none either. If it is one of your own, build it first; "
                "otherwise compare its name and tag, letter by letter")
    text = " ".join(x.strip() for x in (r.stderr.strip() or r.stdout.strip()).splitlines() if x.strip() and not x.startswith("Run 'docker"))
    for mark in ("error during container init: ", "Error response from daemon: "):
        if mark in text:
            text = text.split(mark)[-1]
            break
    text = text.split("Usage:")[0].strip()
    if text.startswith("Minimum memory limit allowed"):
        text += ". A number without a unit means bytes: write it, as in 64m"
    return text[-300:] or "(no message)"


def compose_config(here: str, *files: str) -> dict:
    """What Compose understands in the chapter's folder (all files merged); a kind failure when it cannot read them."""
    args = ["docker", "compose", *[x for f in files for x in ("-f", f)], "config", "--format", "json"]
    r = subprocess.run(args, cwd=here, capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        why = tail(r.stderr)
        if "false schema" in why:
            why += ". (Compose knows no such key at this place: it is misspelled, or it belongs under another key.)"
        if "services.include" in why:
            why += ". (include: is a key of the file itself, at the left margin, not under services:.)"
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
    rows = docker("ps", "--filter", "publish=8080", "--format", '{{.Names}}|{{.Label "com.docker.compose.project"}}').stdout.split()
    others = [x.split("|")[0] for x in rows if x.split("|")[-1] != "busboard"]
    if others:  # a container of an earlier chapter, or the depot of chapter 23
        how = f"docker rm -f {' '.join(others)} && {how}"
    port = f" ({others[0]} still has port 8080, so it goes first.)" if others else ""
    if not any(service == "api" for service, _, _ in made):
        raise Fail(f"Busboard's api is not running. Start the project: cd {here} && {how}{port}", expected="the project busboard, running",
                   actual="no container of its api service")
    if here.rstrip("/") not in folders:
        other = "an earlier chapter's folder" if re.search(r"/\d\d-[\w-]+$", folders[-1]) else "another folder"  # /workspace/busboard-1.1, say
        raise Fail(f"The Busboard that runs now was started from {folders[-1]}, {other}. Start this chapter's: "
                   f"cd {here} && {how}{port}", expected=here, actual=folders[-1])


def one_dollar(here: str, *args: str) -> str:
    """Compose fills in $f by itself, with nothing, before the container's shell sees it, and only warns. The sentence for it ('' if not)."""
    r = subprocess.run(["docker", "compose", *args, "config", "-q"], cwd=here, capture_output=True, text=True, timeout=60)
    names = list(dict.fromkeys(re.findall(r'(\w+)\\?" variable is not set', r.stderr)))
    if not names:
        return ""
    return (f" Compose warns about {' and '.join('$' + x for x in names)}: it put nothing in that place, before the shell saw it. In a Compose file, a "
            f"dollar for the shell is written twice: $${names[0]}.")


def need_applied(here: str, services, how: str = "docker compose up -d --build --wait") -> None:
    """What runs was made from compose.yaml as it is now. Compose writes a hash of a service's description on its containers, and
    prints today's hash with config --hash."""
    r = subprocess.run(["docker", "compose", "config", "--hash", "*"], cwd=here, capture_output=True, text=True, timeout=60)
    now = dict(x.split() for x in r.stdout.splitlines() if len(x.split()) == 2)
    label = "|".join('{{.Label "com.docker.compose.%s"}}' % x for x in ("service", "config-hash"))
    rows = docker("ps", "-a", "--filter", "label=com.docker.compose.project=busboard", "--filter", "label=com.docker.compose.oneoff=False", "--format", label)
    made = dict(x.split("|") for x in rows.stdout.splitlines() if x.count("|") == 1)
    old = [s for s in services if now.get(s) and made.get(s) and made[s] != now[s]]
    if old:
        raise Fail(f"compose.yaml has changed since {' and '.join(old)} started, so what runs is not what the file says. Apply the file: cd {here} && {how}",
                   expected="containers made from the file as it is now", actual=f"{' and '.join(old)} from before the change")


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
