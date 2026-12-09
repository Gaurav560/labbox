"""Chapter 1: namespaces and cgroups, seen from inside and outside."""
from pathlib import Path

from common import Fail, docker, inspect, need_container

MB64 = 64 * 1024 * 1024


def boxed_limits(here: str) -> str:
    c = need_container("boxed", "Write the docker run command in run.sh (with --name boxed) and run `bash run.sh`.")
    hc = c["HostConfig"]
    wanted = [("hostname", c["Config"]["Hostname"], "depot-7", "--hostname depot-7"),
              ("memory", hc["Memory"], MB64, "--memory 64m"),
              ("CPUs", hc["NanoCpus"], 500_000_000, "--cpus 0.5"),
              ("process limit", hc["PidsLimit"], 50, "--pids-limit 50")]
    for what, actual, expected, flag in wanted:
        if actual != expected:
            raise Fail(f"boxed runs, but its {what} is not what the task asks for. Remove it and run it again with {flag}.",
                       expected=expected, actual=actual)
    inside = docker("exec", "boxed", "cat", "/sys/fs/cgroup/memory.max").stdout.strip()
    if inside != str(MB64):
        raise Fail("Inside boxed, the kernel's memory limit file does not show 64 MB.", expected=MB64, actual=inside)
    return ("boxed has its own hostname and its limits, and the kernel enforces them: memory.max inside it says 67108864. "
            "A container is an ordinary process with its own view (namespaces) and its own limits (cgroups).")


def oom_answer(here: str) -> str:
    c = inspect("memhog")
    if c is None:
        raise Fail("There is no container named memhog yet. Run memhog.py with --name memhog --memory 64m "
                   "--memory-swap 64m (not --rm, so the stopped container stays for you to inspect).",
                   expected="a stopped container named memhog", actual="none")
    st, hc = c["State"], c["HostConfig"]
    if st.get("Running"):
        raise Fail("memhog is still running. Wait until it ends (a few seconds), then press Check.")
    if hc["Memory"] != MB64:
        raise Fail("memhog was not given a 64 MB memory limit, so nothing stopped the leak. Remove it (docker rm memhog) "
                   "and run it again with --memory 64m --memory-swap 64m.", expected=MB64, actual=hc["Memory"])
    if not st.get("OOMKilled") or st.get("ExitCode") != 137:
        raise Fail("memhog ended, but not by the kernel's out-of-memory killer. Did it run memhog.py with the limit?",
                   expected="OOMKilled true, exit code 137", actual=f"OOMKilled {st.get('OOMKilled')}, exit code {st.get('ExitCode')}")
    lines = [l.strip() for l in (Path(here) / "answer.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
    answer = lines[0] if lines else ""
    if answer.lower().replace("-", "") not in ("oomkilled", "oom"):
        raise Fail("answer.txt does not name what killed memhog yet. Look at `docker inspect memhog` under State: one "
                   "flag there is true.", expected="the flag that is true", actual=answer or "(empty)")
    return ("memhog was stopped at its limit by the kernel's out-of-memory killer (exit code 137 = 128 + 9, the KILL "
            "signal), and every other program on the machine was safe. Without the limit it would have kept growing.")
