"""Chapter 15: limits on every service; a worker that comes back by itself."""
import time

from common import Fail, docker, get_json, need_container

SERVICES = ["db", "cache", "api", "feed", "web"]
KILL_FEED = ("import os, signal\n"
             "for p in os.listdir('/proc'):\n"
             "    if p.isdigit() and int(p) != os.getpid():\n"
             "        try:\n"
             "            if b'feed.py' in open(f'/proc/{p}/cmdline', 'rb').read():\n"
             "                os.kill(int(p), signal.SIGKILL)\n"
             "        except OSError:\n"
             "            pass\n")


def limits_everywhere(here: str) -> str:
    rows = []
    for svc in SERVICES:
        c = need_container(f"busboard-{svc}-1", "Start the project: docker compose up -d --build --wait")
        hc = c["HostConfig"]
        missing = [what for what, value in (("memory", hc.get("Memory")), ("CPUs", hc.get("NanoCpus")),
                                             ("processes", hc.get("PidsLimit"))) if not value or value < 0]
        if missing:
            raise Fail(f"{svc} has no limit on {', '.join(missing)}. Give every service mem_limit, cpus and pids_limit, "
                       "then docker compose up -d.", expected="memory, CPUs and processes limited", actual=f"{svc}: no {', '.join(missing)} limit")
        rows.append(f"{svc} {hc['Memory'] // 1048576} MB")
    return ("Every service has a ceiling (" + ", ".join(rows) + "): a leak or a runaway loop in one container can no "
            "longer take the machine from the others.")


def feed_restarts(here: str) -> str:
    c = need_container("busboard-feed-1", "Start the project: docker compose up -d --build --wait")
    policy = c["HostConfig"]["RestartPolicy"]["Name"] or "no"
    if policy not in ("unless-stopped", "always", "on-failure"):
        raise Fail("feed has no restart policy, so when it dies it stays dead. Add restart: unless-stopped and "
                   "docker compose up -d.", expected="unless-stopped", actual=policy)
    before = c["RestartCount"]
    docker("exec", "busboard-feed-1", "python", "-c", KILL_FEED)
    after, state = before, ""
    for _ in range(40):
        time.sleep(0.5)
        out = docker("inspect", "-f", "{{.RestartCount}} {{.State.Status}}", "busboard-feed-1").stdout.split()
        if len(out) == 2:
            after, state = int(out[0]), out[1]
        if after > before and state == "running":
            break
    if after <= before:
        raise Fail("The checks killed the feed worker's process, and Docker did not restart the container.",
                   expected="RestartCount up by one", actual=f"{before} -> {after}, {state}")
    age = 99.0
    for _ in range(30):
        try:
            age = get_json("http://127.0.0.1:8080/api/arrivals", wait=3).get("age_s", 99)
        except Fail:
            pass
        if age < 10:
            break
        time.sleep(1)
    if age >= 10:
        raise Fail("feed was restarted, but the board's arrivals did not become fresh again.", expected="under 10 s", actual=f"{age} s")
    return (f"The checks killed the worker; Docker restarted it (restart count {before} to {after}) and the board was "
            f"live again ({age} s old) without anyone touching it.")
