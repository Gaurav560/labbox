"""Chapter 1: namespaces and cgroups, seen from inside and outside."""
import re
from pathlib import Path

from common import Fail, answer_lines, behind_a_hash, container_of, docker, inspect, last_words, same_image

MB64 = 64 * 1024 * 1024
HOW = "Write the docker run command in run.sh (with --name boxed) and run it: bash run.sh"


def _limits(c: dict) -> None:
    """The limits as the kernel enforces them, whichever options set them."""
    if c["Config"]["Hostname"] != "depot-7":
        raise Fail("boxed runs, but its hostname is not what the task asks for. Set it with --hostname depot-7.",
                   expected="depot-7", actual=c["Config"]["Hostname"])
    r = docker("exec", "boxed", "cat", "/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/pids.max", "/sys/fs/cgroup/cpu.max")
    rows = r.stdout.split("\n")
    if r.returncode != 0 or len(rows) < 3:
        raise Fail(f"The kernel's limit files inside boxed could not be read: {(r.stderr or r.stdout).strip()[-200:]}")
    memory, pids, cpu = (x.strip() for x in rows[:3])
    if memory != str(MB64):
        raise Fail("boxed runs, but its memory limit is not 64 MB: the kernel's own file inside it, memory.max, says "
                   "otherwise. Set it with --memory 64m.", expected=f"memory.max {MB64}", actual=f"memory.max {memory}")
    quota, _, period = cpu.partition(" ")
    if quota == "max" or int(quota) * 2 != int(period or 100000):
        raise Fail("boxed runs, but its CPU limit is not half a CPU: the kernel's cpu.max file inside it says otherwise. "
                   "Set it with --cpus 0.5.", expected="cpu.max 50000 100000", actual=f"cpu.max {cpu}")
    if pids != "50":
        raise Fail("boxed runs, but its process limit is not 50: the kernel's pids.max file inside it says otherwise. Set "
                   "it with --pids-limit 50.", expected="pids.max 50", actual=f"pids.max {pids}")


def _program(c: dict) -> None:
    """The image of the task, with sleep 3600 as its program (also behind sh -c, or through --entrypoint)."""
    if not same_image(c, "busybox:1.38"):
        raise Fail(f"boxed runs from the image {c['Config']['Image']}. The task asks for busybox:1.38.", expected="busybox:1.38",
                   actual=c["Config"]["Image"])
    runs = " ".join([c["Path"], *c["Args"]])
    if not re.search(r"\bsleep\W+3600\b", runs):
        raise Fail("boxed does not run the placeholder of the task, sleep 3600. The command stands at the end of the docker run line, behind the "
                   "image name.", expected="sleep 3600", actual=runs)


def boxed_limits(here: str) -> str:
    c = container_of(here, "run.sh", "boxed", HOW)
    _program(c)
    _limits(c)
    return ("Check ran your run.sh once more, and the new boxed has its own hostname and its limits, enforced by the kernel: "
            "memory.max inside it says 67108864. A container is an ordinary process with its own view (namespaces) and its "
            "own limits (cgroups).")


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
        what = "has no memory limit, so nothing would stop its leak" if not hc["Memory"] else "has another memory limit than 64 MB"
        raise Fail(f"This memhog {what}. Remove it (docker rm memhog) and run it again with --memory 64m --memory-swap 64m.",
                   expected=MB64, actual=hc["Memory"])
    if st.get("ExitCode") == 137 and not st.get("OOMKilled"):
        raise Fail("memhog ended with 137, but Docker has no record of it reaching its memory limit: was it stopped by hand "
                   "(docker kill, docker stop)? Run it again and let it end by itself.",
                   expected="stopped by the kernel at 64 MB", actual="stopped by somebody's KILL signal")
    if not st.get("OOMKilled"):
        raise Fail(f"memhog ended with exit code {st.get('ExitCode')}, before it reached its limit. Its last log lines: "
                   f"{last_words('memhog')}. Run memhog.py from this chapter's folder.",
                   expected="exit code 137, stopped at 64 MB", actual=f"exit code {st.get('ExitCode')}")
    answer = " ".join(answer_lines(Path(here) / "answer.txt", "the name of the flag"))
    if not answer:
        behind_a_hash(Path(here) / "answer.txt", r"oom\W*killed", "answer.txt")
    said = re.sub(r"\boom[\s_-]*killed\b", "oomkilled", answer.lower())
    words = {re.sub(r"[^a-z]", "", x) for x in re.split(r"[\s=:,.]+", said)}  # also State.OOMKilled, "OOMKilled": true
    flags = words & {"running", "paused", "restarting", "oomkilled", "dead"}
    if "oomkilled" not in flags and "oom" in words:
        raise Fail("OOM is the reason, short for out of memory. The flag under State has a longer name: write it as docker inspect prints it.",
                   expected="the flag's whole name", actual=answer[:200])
    if "oomkilled" not in flags:
        raise Fail("answer.txt does not name what killed memhog yet. Look at `docker inspect memhog` under State: one "
                   "flag there is true.", expected="the flag that is true", actual=answer[:200] or "(empty)")
    if flags - {"oomkilled"}:
        raise Fail("answer.txt names more than one flag. Under State only one of them is true: write that one alone.",
                   expected="the flag that is true", actual=answer[:200])
    return ("memhog was stopped at its limit by the kernel's out-of-memory killer (exit code 137 = 128 + 9, the KILL "
            "signal), and every other program on the machine was safe. Without the limit it would have kept growing.")
