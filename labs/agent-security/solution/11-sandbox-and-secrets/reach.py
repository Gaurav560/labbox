"""Reads the options that docker_args() returns and says, in words, what code in that container could still reach.
python3 reach.py"""
import sandbox

FLAGS = {"--rm", "--read-only", "--privileged", "--init"}  # options that have no value
SAME = {"-m": "--memory", "-u": "--user", "--net": "--network", "--volume": "-v"}  # two names for one option


def _mount(value):
    """--mount type=bind,source=/a,target=/b  does the same as  -v /a:/b , and type=tmpfs the same as --tmpfs."""
    part = {key: v for key, _, v in (p.partition("=") for p in value.split(","))}
    target = part.get("target") or part.get("destination") or part.get("dst", "")
    if part.get("type") == "tmpfs":
        return "--tmpfs", target + (":size=" + part["tmpfs-size"] if "tmpfs-size" in part else "")
    return "-v", (part.get("source") or part.get("src", "")) + ":" + target + (":ro" if part.keys() & {"readonly", "ro"} else "")


def options(args):
    """The options as {name: value}, whether they are written --name value or --name=value."""
    found, i = {}, 0
    while i < len(args):
        name, equals, value = args[i].partition("=")
        if " " in name:  # "--network none" in one item of the list: Docker would look for an option with that whole name
            name, value = args[i], ""
        elif name not in FLAGS and not equals and i + 1 < len(args):
            i += 1
            value = args[i]
        if name == "--mount":
            name, value = _mount(value)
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
    for name in o:
        if " " in name:
            print(f'Docker has no option "{name}". Write its name and its value as two items, or as one with an equals sign.')
