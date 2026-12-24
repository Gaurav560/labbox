"""Reads the options that docker_args() returns and says, in words, what code in that container could still reach.
python3 reach.py"""
import sandbox

FLAGS = {"--rm", "--read-only", "--privileged", "--init"}  # options that have no value
SAME = {"-m": "--memory", "-u": "--user", "--net": "--network", "--volume": "-v"}  # two names for one option


def options(args):
    """The options as {name: value}, whether they are written --name value or --name=value."""
    found, i = {}, 0
    while i < len(args):
        name, equals, value = args[i].partition("=")
        if name not in FLAGS and not equals and i + 1 < len(args):
            i += 1
            value = args[i]
        name = SAME.get(name, name)
        found[name] = found[name] + ", " + value if name in found else value
        i += 1
    return found


if __name__ == "__main__":
    o = options(sandbox.docker_args("/srv/runs/job-17"))
    rows = [
        ("network", "none" if o.get("--network") == "none" else "open: it can send data anywhere"),
        ("the image's own files", "read-only" if "--read-only" in o else "writable"),
        ("scratch space", o.get("--tmpfs", "none of its own")),
        ("Linux capabilities", "none" if o.get("--cap-drop", "").upper() == "ALL" else "Docker's usual set"),
        ("getting more rights", "blocked" if "no-new-privileges" in o.get("--security-opt", "") else "possible"),
        ("user", o.get("--user", "the image's own, often root")),
        ("processes", o.get("--pids-limit", "no limit")),
        ("memory", o.get("--memory", "no limit")),
        ("CPUs", o.get("--cpus", "no limit")),
        ("folders of this host", o.get("-v", "none")),
    ]
    for what, now in rows:
        print(f"{what:<22} {now}")
