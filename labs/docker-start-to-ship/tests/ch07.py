"""Chapter 7: PID 1 and signals. A clean, fast stop for the API; no zombies in the feed worker."""
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from common import Fail, build_error, commands_of, container_of, docker, instructions, last_words, reason, same_image

TAG = "labbox-check-07"


def _not_a_list(dockerfile: str) -> str:
    """The CMD or ENTRYPOINT line that is no JSON list of words, so that Docker takes it for shell form ('' if none)."""
    for line in re.sub(r"\\\s*\n\s*", " ", commands_of(dockerfile)).splitlines():
        m = re.match(r"\s*(?:CMD|ENTRYPOINT)\s+(.*)", line, re.I)
        if m:
            try:
                if isinstance(json.loads(m.group(1)), list):
                    continue
            except ValueError:
                pass
            return line.strip()
    return ""


def clean_stop(here: str) -> str:
    api = str(Path(here) / "api")
    chk = docker("build", "--check", api, timeout=120)
    if "JSONArgsRecommended" in chk.stdout + chk.stderr:
        line = _not_a_list(f"{api}/Dockerfile")
        if re.match(r"\w+\s+\[", line):  # meant as a list, but Docker could not read it as one
            raise Fail("docker build --check still warns JSONArgsRecommended: Docker cannot read your list, so it takes the line for shell "
                       "form. JSON wants straight double quotes around every word, a comma between two words and none after the last, and ] at the end.",
                       expected='["word", "word"]', actual=line)
        if re.match(r"\w+\s+exec\s", line):
            raise Fail("With exec, uvicorn does become process 1. But the line is still in shell form, and docker build --check still "
                       "warns. The task asks for the form that needs no shell at all: the feed worker's Dockerfile shows it.",
                       expected="a JSON list of words", actual=line)
        raise Fail("docker build --check still warns JSONArgsRecommended: the CMD in api/Dockerfile is in shell form, "
                   "so /bin/sh is process 1 and never passes docker stop's signal on. The feed worker's Dockerfile shows the other "
                   "form.", expected="a JSON list of words", actual="shell form")
    r = docker("build", "--progress=plain", "-t", TAG, api, timeout=300)
    if r.returncode != 0:
        raise Fail(f"api/Dockerfile did not build: {build_error(r)}", expected="a build without errors",
                   actual="it stopped")
    name = "labbox-check-07-api"
    docker("rm", "-f", name)
    r = docker("run", "-d", "--name", name, "--label", "labbox.check=1", TAG)
    try:
        if r.returncode != 0:
            raise Fail(f"A container from api/Dockerfile could not start: {reason(r)}. In the list, every word is a "
                       "string of its own.", expected="uvicorn starts", actual="Docker found no such program")
        for _ in range(120):
            if "Application startup complete" in last_words(name, 20, 3000):
                break
            if docker("inspect", "-f", "{{.State.Running}}", name).stdout.strip() != "true":
                raise Fail(f"A container from api/Dockerfile stopped by itself. Its last log lines: {last_words(name)}",
                           expected="uvicorn runs", actual="stopped")
            time.sleep(0.5)
        else:
            raise Fail(f"A container from api/Dockerfile runs, but uvicorn did not say that it had started. Its last log lines: "
                       f"{last_words(name)}", expected="Application startup complete", actual="not in the logs")
        for _ in range(20):  # uvicorn's next line says where it listens
            where = re.search(r"Uvicorn running on (\S+)", last_words(name, 20, 3000))
            if where:
                break
            time.sleep(0.25)
        if where and where[1] != "http://0.0.0.0:8080":
            raise Fail("uvicorn starts, but not with the whole command: it listens at another address than before, so nobody outside the container could "
                       "reach it on port 8080. The command stays the same, word for word: every one of its six words belongs in the list.",
                       expected="http://0.0.0.0:8080", actual=where[1])
        start = time.monotonic()
        docker("stop", name, timeout=30)
        took = time.monotonic() - start
        code = docker("inspect", "-f", "{{.State.ExitCode}}", name).stdout.strip()
    finally:
        docker("rm", "-f", name)
        docker("rmi", "-f", TAG)
    if took > 9:
        shell = next((rest for word, rest in reversed(instructions(f"{api}/Dockerfile")) if word in ("CMD", "ENTRYPOINT") and re.match(r'\[\s*"(?:/bin/)?(?:ba|da)?sh"', rest)), "")
        raise Fail("docker stop still waited ten seconds and then killed it: process 1 did not hear the signal." + (
                   " Your list starts a shell, so the shell is process 1 again. The first word of the list is the program itself." if shell else ""),
                   expected="a stop within a second or two, exit code 0", actual=f"{took:.1f} s, exit code {code}")
    if code == "137":
        raise Fail("docker stop killed uvicorn at once, so it could not finish the requests it was working on. Does a STOPSIGNAL in the Dockerfile send "
                   "another signal than TERM?", expected="uvicorn ends by itself, exit code 0", actual="killed, exit code 137")
    return (f"docker stop took {took:.1f} s and uvicorn exited with code {code}: it is process 1 now, it heard the TERM "
            "signal, and it shut down cleanly instead of being killed after ten seconds.")


def no_zombies(here: str) -> str:
    c = container_of(here, "run-feed.sh", "feed", "Build the worker (docker build -t busboard-feed:0.1 feed), write the run command in "
                                                  "run-feed.sh with --name feed, and run `bash run-feed.sh`.")
    if not same_image(c, "busboard-feed:0.1"):
        raise Fail("feed does not run the busboard-feed:0.1 image.", expected="busboard-feed:0.1", actual=c["Config"]["Image"])
    if not c["HostConfig"].get("Init"):
        raise Fail("feed has no init process: python feed.py is process 1, and the orphaned fetches it inherits are never "
                   "reaped. Docker's own init is one option of docker run, before the image name.", expected="Docker's init as process 1",
                   actual="python feed.py as process 1")
    started = datetime.fromisoformat(c["State"]["StartedAt"][:26].rstrip("Z") + "+00:00")
    age = (datetime.now(timezone.utc) - started).total_seconds()
    if age < 12:
        time.sleep(12 - age)  # let a few batches run
    ps = docker("run", "--rm", "--pid", "container:feed", "busybox:1.38", "ps", "-o", "stat,args", timeout=120)
    if ps.returncode != 0:
        raise Fail(f"The checks could not look at feed's processes: {ps.stderr.strip()[-200:]}")
    zombies = [l for l in ps.stdout.splitlines()[1:] if l.strip().startswith("Z")]
    if zombies:
        raise Fail(f"feed has {len(zombies)} zombie processes: nothing collects its finished fetches.", expected="0 zombies",
                   actual=f"{len(zombies)}")
    return ("feed runs under docker-init: it is process 1, it passes docker stop's signal to the worker, and it reaps "
            "every orphaned fetch. No zombies, however long it runs.")
