"""Chapter 3: debugging two broken containers."""
import re
from pathlib import Path

from common import Fail, answer_line, commands_of, docker, http_get, inspect, need_container, run_again

REPLANT = "To get the two broken boards back, run: bash /lab/setup/03-debugging.sh"


def _reachable(name: str, port: int) -> None:
    published = docker("port", name, "8080/tcp").stdout.strip()
    if f":{port}" not in published:
        raise Fail(f"{name} runs, but port {port} of this machine does not lead to its port 8080. Recreate it with "
                   f"-p {port}:8080.", expected=f"0.0.0.0:{port}", actual=published or "no published port")
    try:
        code, _ = http_get(f"http://127.0.0.1:{port}/health", wait=8)
    except Fail:
        raise Fail(f"{name} runs and port {port} is published, but nothing answers there from outside the container. "
                   f"Look at what it says in docker logs {name}: on which address does it listen?",
                   expected=f"200 from http://localhost:{port}/health", actual="no answer")
    if code != 200:
        raise Fail(f"{name} answered {code} on /health.", expected=200, actual=code)


def fix_entrypoint(here: str) -> str:
    c = inspect("board-broken-1")
    if c is None:
        raise Fail(f"There is no container named board-broken-1. {REPLANT}", expected="board-broken-1", actual="none")
    if c["State"]["Status"] == "exited" and c["State"]["ExitCode"] == 127:
        script = commands_of(Path(here) / "fix1.sh")
        if "pyhton" in " ".join(c["Config"]["Cmd"] or []) and "pyhton" not in script and re.search(r"\brun\b", script):
            # The new command is written, and the old container is still there: the command is not what to look at.
            removes = re.search(r"(?<!-)\b(rm|rename)\b", script)
            raise Fail("board-broken-1 is still the old container. " + (
                "Your fix1.sh would replace it: run the script (bash fix1.sh) and read what Docker answers." if removes else
                "Your fix1.sh starts a new one, but a dead container keeps its name, so Docker answers Conflict. Begin the script "
                "with a line that removes the old one: docker rm -f board-broken-1."),
                expected="a new board-broken-1", actual="the old one, exit code 127")
        raise Fail("board-broken-1 is still not running, and its exit code is still 127: the command was not found. docker logs "
                   "board-broken-1 shows which word; compare the command (docker inspect -f '{{json .Config.Cmd}}' "
                   "board-broken-1) with the one that starts the board in chapter 0.", expected="running",
                   actual=f"{c['State']['Status']}, exit code 127, command {' '.join(c['Config']['Cmd'] or [])}")
    need_container("board-broken-1", REPLANT)
    _reachable("board-broken-1", 8081)
    run_again(here, "fix1.sh", "board-broken-1")
    _reachable("board-broken-1", 8081)
    return ("board-broken-1 is fixed. Exit code 127 is the shell's \"command not found\", and docker logs showed the "
            "misspelt name: ps -a, logs, inspect is the routine for any container that will not stay up.")


def fix_bind_address(here: str) -> str:
    need_container("board-broken-2", REPLANT)
    _reachable("board-broken-2", 8082)
    run_again(here, "fix2.sh", "board-broken-2")
    _reachable("board-broken-2", 8082)
    path = Path(here) / "cause.txt"
    why = answer_line(path, "one line about the cause") and commands_of(path).strip().lower()
    if not any(k in why for k in ("127.0.0.1", "localhost", "loopback", "bind")):
        raise Fail("board-broken-2 works now, but cause.txt does not say why it did not before. Write one line: on which "
                   "address was it listening, and why could the published port not reach that?", expected="the address, and why it "
                   "could not be reached", actual=why[:200] or "(empty)")
    return ("Fixed and explained. 127.0.0.1 inside a container is the container's own loopback, not this machine's: a "
            "server in a container must listen on 0.0.0.0 to be reachable through a published port.")
