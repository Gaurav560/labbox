"""Chapter 3: debugging two broken containers."""
import re
from pathlib import Path

from common import Fail, answer_line, behind_a_hash, commands_of, container_of, http_get, inspect, need_container, need_port, same_image, sees_folder, wrong_inside

REPLANT = "To get the two broken boards back, run: bash /lab/setup/03-debugging.sh"


def _reachable(c: dict, port: int) -> None:
    name = c["Name"].lstrip("/")
    need_port(c, port)
    try:
        code, _ = http_get(f"http://127.0.0.1:{port}/health", wait=10)
    except Fail:
        need_container(name, REPLANT)  # its program may have ended meanwhile
        wrong_inside(c, port)
        raise Fail(f"{name} runs and port {port} is published, but nothing answers there from outside the container. "
                   f"Look at what it says in docker logs {name}: on which address does it listen?",
                   expected=f"200 from http://localhost:{port}/health", actual="no answer")
    if code != 200:
        raise Fail(f"{name} answered {code} on /health.", expected=200, actual=code)


def _kept(c: dict, here: str, script: str) -> None:
    """What was right about the old container is still there: the image, the folder, the working folder."""
    name = c["Name"].lstrip("/")
    if not same_image(c, "python:3.15-slim"):
        raise Fail(f"{name} works, but it runs from another image than the old one. Only the fault should change.", expected="python:3.15-slim",
                   actual=c["Config"]["Image"])
    if not sees_folder(c, here):
        got = ", ".join(f"{m['Source']} -> {m['Destination']}" for m in c["Mounts"]) or "no mount"
        raise Fail(f"{name} works, but without this chapter's folder: the old container had {here} at /app. Mount it in {script}, and run "
                   f"{script} from {here}.", expected=f"{here} -> /app", actual=got)


def fix_entrypoint(here: str) -> str:
    c = inspect("board-broken-1")
    if not commands_of(f"{here}/fix1.sh").strip():
        if c is None:
            raise Fail(f"There is no container named board-broken-1. {REPLANT}", expected="board-broken-1", actual="none")
        if c["State"]["Status"] == "exited" and c["State"]["ExitCode"] == 127:
            raise Fail("board-broken-1 is still not running, and its exit code is still 127: the command was not found. docker logs "
                       "board-broken-1 shows which word; compare the command (docker inspect -f '{{json .Config.Cmd}}' "
                       "board-broken-1) with the one that starts the board in chapter 0. Then write the repair in fix1.sh.", expected="running",
                       actual=f"{c['State']['Status']}, exit code 127, command {' '.join(c['Config']['Cmd'] or [])}")
    c = container_of(here, "fix1.sh", "board-broken-1", REPLANT)
    _reachable(c, 8081)
    _kept(c, here, "fix1.sh")
    return ("board-broken-1 is fixed. Exit code 127 is the shell's \"command not found\", and docker logs showed the "
            "misspelt name: ps -a, logs, inspect is the routine for any container that will not stay up.")


def _cause(here: str) -> None:
    """cause.txt names the address that the old board listened on, and not the one it listens on now."""
    path = Path(here) / "cause.txt"
    why = answer_line(path, "one line about the cause") and commands_of(path).strip().lower()
    itself = r"127\.0\.0\.1|local[ -]?host|loop[ -]?back|\blo interface\b"
    if not why:
        behind_a_hash(path, itself, "cause.txt")
    if not re.search(itself, why):
        raise Fail("board-broken-2 works now, but cause.txt does not say why it did not before. Write one line: on which "
                   "address was it listening, and why could the published port not reach that?", expected="the address, and why it "
                   "could not be reached", actual=why[:200] or "(empty)")
    # Only a plain statement about the past is the wrong way round: "it listened on 0.0.0.0". Most sentences with this address say where a server
    # has to listen, where it listens now, or what would have been if.
    if re.search(r"\b(?:listened|was (?:only )?listening|was (?:only )?bound|bind was(?: set)?)\s+(?:only\s+)?(?:on|at|to)?\s*(?:the\s+)?(?:address\s+)?0\.0\.0\.0", re.sub(r"\bif\b[^.;]*", "", why)):
        raise Fail("cause.txt has the two addresses the wrong way round: 0.0.0.0 is where the board listens now. On which one did the old board "
                   "listen, and why does nothing from outside arrive there?", expected="the address of the old board", actual=why[:200])


def fix_bind_address(here: str) -> str:
    c = inspect("board-broken-2")
    if not commands_of(f"{here}/fix2.sh").strip() and c is not None and "BIND=127.0.0.1" in c["Config"]["Env"]:
        need_container("board-broken-2", REPLANT)
        try:
            http_get("http://127.0.0.1:8082/health", wait=2)
        except Fail:
            raise Fail("board-broken-2 is still the old one: it runs, and port 8082 is published, but nothing answers there from outside. Look at what "
                       "it says in docker logs board-broken-2: on which address does it listen? Then write the repair in fix2.sh.",
                       expected="200 from http://localhost:8082/health", actual="no answer")
    c = container_of(here, "fix2.sh", "board-broken-2", REPLANT)
    _reachable(c, 8082)
    _kept(c, here, "fix2.sh")
    _cause(here)
    return ("Fixed and explained. 127.0.0.1 inside a container is the container's own loopback, not this machine's: a "
            "server in a container must listen on 0.0.0.0 to be reachable through a published port.")
