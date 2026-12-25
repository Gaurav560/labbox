"""Chapter 8: configuration from ENV defaults and -e; a version from a build argument, recorded as an OCI label."""
import json
import re

from common import Fail, build_error, docker, get_json, instructions, last_words, reason

CHECK_TAG = "labbox-check-08"
LABEL = "org.opencontainers.image.version"


def _serve(image: str, port: int, *env: str) -> tuple[dict, dict]:
    name = f"labbox-check-08-{port}"
    docker("rm", "-f", name)
    args = ["run", "-d", "--name", name, "--label", "labbox.check=1", "-p", f"{port}:8080"]
    for e in env:
        args += ["-e", e]
    r = docker(*args, image)
    what = "your Dockerfile" if image == CHECK_TAG else image
    if r.returncode != 0:
        raise Fail(f"A container from {what} could not start: {reason(r)}", expected="a running container",
                   actual="it did not start")
    try:
        for _ in range(45):
            try:
                return (get_json(f"http://127.0.0.1:{port}/api/config", wait=1), get_json(f"http://127.0.0.1:{port}/version", wait=1))
            except Fail:
                if docker("inspect", "-f", "{{.State.Running}}", name).stdout.strip() != "true":
                    break
        raise Fail(f"A container from {what} did not answer. Its last log lines: {last_words(name)}",
                   expected="an answer at /api/config and /version", actual="none")
    finally:
        docker("rm", "-f", name)


WANTED = {"BOARD_CITY": "Varunpur", "BOARD_REFRESH_S": "5"}


def _defaults(env: dict) -> None:
    """The two ENV defaults of the task; for the usual slips in the ENV line, what became of it."""
    show = lambda: ", ".join(f'{k} is "{env[k]}"' if k in env else f"{k} is missing" for k in WANTED)
    expected = ", ".join(f'{k} is "{v}"' for k, v in WANTED.items())
    swallowed = next((k for k in WANTED for other in WANTED if other != k and other in env.get(k, "")), None)
    if swallowed:
        raise Fail(f"{swallowed} got the whole rest of its line as its value, the other variable with it. Write NAME=value for each one, with a "
                   "blank between them, and quotes around one value only.", expected=expected, actual=show())
    missing = [k for k in WANTED if k not in env]
    if missing:
        raise Fail(f"The image has no default for {' and '.join(missing)}: no ENV line of the Dockerfile sets {'it' if len(missing) == 1 else 'them'}, so "
                   "a container started with no -e finds nothing there.", expected=expected, actual=show())
    if {k: env[k] for k in WANTED} != WANTED:
        why = (" There is no blank around the =." if any(v.startswith("=") for v in env.values()) else
               " A blank stands between two variables: a comma becomes a part of the value." if any(env[k].endswith(",") for k in WANTED) else "")
        raise Fail(f"The image has both defaults, but not with the values the task asks for.{why}", expected=expected, actual=show())


def _argument_is_late(here: str) -> None:
    """ARG VERSION below the pip step: every RUN under an ARG runs again for each new value (the lesson's arg-early and arg-late)."""
    words = instructions(f"{here}/Dockerfile")
    stage = max((i for i, (word, _) in enumerate(words) if word == "FROM"), default=0)
    arg = next((i for i, (word, rest) in enumerate(words) if i > stage and word == "ARG" and re.search(r"\bVERSION\b", rest)), None)
    below = next((re.sub(r"--\S+\s+", "", rest, count=1) for i, (word, rest) in enumerate(words)
                  if arg is not None and i > arg and word == "RUN" and "install" in rest), None)
    if below:
        raise Fail("The label and the variable are right, but ARG VERSION stands above a RUN line, and every RUN below an ARG runs again for each new "
                   "value: with each version the packages would be installed again. Put the three lines where the TODO was, after the ENV line.",
                   expected="ARG VERSION below the slow steps", actual=f"ARG VERSION above RUN {below[-60:]}")


def env_config(here: str) -> str:
    r = docker("build", "--progress=plain", "-t", CHECK_TAG, here, timeout=300)
    if r.returncode != 0:
        raise Fail(f"The Dockerfile did not build: {build_error(r)}", expected="a build without errors",
                   actual="it stopped")
    try:
        env = dict(e.split("=", 1) for e in json.loads(docker("image", "inspect", "-f", "{{json .Config.Env}}", CHECK_TAG).stdout))
        _defaults(env)
        # The version is the other task: a value of its own here, so that a slip there does not stop these containers.
        cfg, _ = _serve(CHECK_TAG, 18086, "BUSBOARD_VERSION=check")
        if cfg != {"city": "Varunpur", "refresh_s": 5}:
            raise Fail("With no -e, the board does not use the defaults.", expected={"city": "Varunpur", "refresh_s": 5}, actual=cfg)
        cfg, _ = _serve(CHECK_TAG, 18087, "BUSBOARD_VERSION=check", "BOARD_CITY=Testpur", "BOARD_REFRESH_S=10")
        if cfg != {"city": "Testpur", "refresh_s": 10}:
            raise Fail("With -e BOARD_CITY=Testpur -e BOARD_REFRESH_S=10, the board does not use them.",
                       expected={"city": "Testpur", "refresh_s": 10}, actual=cfg)
    finally:
        docker("rmi", "-f", CHECK_TAG)
    return ("The image runs with no settings at all (the ENV defaults), and every setting can be changed per container "
            "with -e: one image for the railway station, the bus stand and the test machine.")


def version_label(here: str) -> str:
    d = docker("build", "--progress=plain", "-t", CHECK_TAG, here, timeout=300)
    if d.returncode != 0:
        raise Fail(f"The Dockerfile did not build: {build_error(d)}", expected="a build without errors",
                   actual="it stopped")
    config = json.loads(docker("image", "inspect", CHECK_TAG).stdout)[0]["Config"]
    docker("rmi", "-f", CHECK_TAG)
    default = (config.get("Labels") or {}).get(LABEL)
    near = next((k for k, v in (config.get("Labels") or {}).items() if v in ("dev", "") and k != LABEL), None)
    if default is None and near:
        raise Fail(f"Your image has the label {near}. The standard key is another one, and tools look for it letter by letter: {LABEL}.",
                   expected=LABEL, actual=near)
    if default is None:
        raise Fail(f"An image built from your Dockerfile has no {LABEL} label. A build argument alone leaves nothing in the image: "
                   "a LABEL has to take its value.", expected=f"the label {LABEL}", actual="no such label")
    if default == "":
        raise Fail("The label is there, but it is empty: at that line $VERSION has no value. Either the argument has no default, or "
                   "it is declared before FROM (then it counts only for the FROM line), or below the label (too late).",
                   expected="dev when nothing is passed", actual="an empty label")
    if default != "dev":
        raise Fail("Built without --build-arg, the label should fall back to dev, the argument's default."
                   + (" Single quotes keep Docker from putting the value in: write $VERSION without them." if "$" in default else ""), expected="dev",
                   actual=default)
    if f"BUSBOARD_VERSION={default}" not in (config.get("Env") or []):
        raise Fail("The label is right, but the program cannot know it: a label never reaches a container's environment. Pass the "
                   "argument on in BUSBOARD_VERSION too.", expected="BUSBOARD_VERSION is dev when nothing is passed",
                   actual=next((v for v in config.get("Env") or [] if v.startswith("BUSBOARD_VERSION=")), "not set"))
    _argument_is_late(here)
    r = docker("image", "inspect", "busboard-api:0.4")
    if r.returncode != 0:
        raise Fail("Your Dockerfile is right, but there is no image busboard-api:0.4 yet. Build it with --build-arg VERSION=0.4.0.",
                   expected="an image busboard-api:0.4", actual="none")
    labels = json.loads(r.stdout)[0]["Config"].get("Labels") or {}
    if labels.get(LABEL) != "0.4.0":
        raise Fail("Your Dockerfile is right, but busboard-api:0.4 was not built from it as version 0.4.0. Build it again, with "
                   "--build-arg VERSION=0.4.0.", expected="the label 0.4.0", actual=labels.get(LABEL, "no label"))
    _, ver = _serve("busboard-api:0.4", 18088)
    if ver.get("version") != "0.4.0":
        raise Fail("busboard-api:0.4 has the right label, but its /version says something else. Build it again from the Dockerfile you "
                   "have now.", expected="0.4.0", actual=ver.get("version"))
    return ("busboard-api:0.4 knows its own version: in a standard OCI label that any tool can read, and at /version for "
            "people and monitors. Built without --build-arg it says dev, never a wrong number.")
