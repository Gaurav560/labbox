"""Chapter 8: configuration from ENV defaults and -e; a version from a build argument, recorded as an OCI label."""
import json

from common import Fail, docker, get_json

CHECK_TAG = "labbox-check-08"
LABEL = "org.opencontainers.image.version"


def _serve(image: str, port: int, *env: str) -> tuple[dict, dict]:
    name = f"labbox-check-08-{port}"
    docker("rm", "-f", name)
    args = ["run", "-d", "--name", name, "--label", "labbox.check=1", "-p", f"{port}:8080"]
    for e in env:
        args += ["-e", e]
    r = docker(*args, image)
    if r.returncode != 0:
        raise Fail(f"{image} could not start: {r.stderr.strip()[-300:]}")
    try:
        try:
            cfg = get_json(f"http://127.0.0.1:{port}/api/config", wait=20)
            ver = get_json(f"http://127.0.0.1:{port}/version")
        except Fail:
            logs = docker("logs", "--tail", "4", name)
            raise Fail(f"A container from {image} did not answer. Its last log lines: "
                       f"{(logs.stdout + logs.stderr).strip()[-300:]}")
        return cfg, ver
    finally:
        docker("rm", "-f", name)


def env_config(here: str) -> str:
    r = docker("build", "-q", "-t", CHECK_TAG, here, timeout=300)
    if r.returncode != 0:
        raise Fail(f"The Dockerfile did not build: {(r.stderr or r.stdout).strip()[-300:]}")
    try:
        env = dict(e.split("=", 1) for e in json.loads(docker("image", "inspect", "-f", "{{json .Config.Env}}", CHECK_TAG).stdout))
        if env.get("BOARD_REFRESH_S") != "5" or env.get("BOARD_CITY") != "Varunpur":
            raise Fail("The image has no ENV defaults for BOARD_CITY and BOARD_REFRESH_S yet, so a container started with "
                       "no -e crashes with KeyError: 'BOARD_REFRESH_S'.", expected="BOARD_CITY=Varunpur BOARD_REFRESH_S=5",
                       actual=" ".join(f"{k}={v}" for k, v in env.items() if k.startswith("BOARD_")) or "none")
        cfg, _ = _serve(CHECK_TAG, 18086)
        if cfg != {"city": "Varunpur", "refresh_s": 5}:
            raise Fail("With no -e, the board does not use the defaults.", expected={"city": "Varunpur", "refresh_s": 5}, actual=cfg)
        cfg, _ = _serve(CHECK_TAG, 18087, "BOARD_CITY=Testpur", "BOARD_REFRESH_S=10")
        if cfg != {"city": "Testpur", "refresh_s": 10}:
            raise Fail("With -e BOARD_CITY=Testpur -e BOARD_REFRESH_S=10, the board does not use them.",
                       expected={"city": "Testpur", "refresh_s": 10}, actual=cfg)
    finally:
        docker("rmi", "-f", CHECK_TAG)
    return ("The image runs with no settings at all (the ENV defaults), and every setting can be changed per container "
            "with -e: one image for the railway station, the bus stand and the test machine.")


def version_label(here: str) -> str:
    r = docker("image", "inspect", "busboard-api:0.4")
    if r.returncode != 0:
        raise Fail("There is no image busboard-api:0.4 yet. Build it with --build-arg VERSION=0.4.0.")
    labels = json.loads(r.stdout)[0]["Config"].get("Labels") or {}
    if labels.get(LABEL) != "0.4.0":
        raise Fail(f"busboard-api:0.4 has no {LABEL} label of 0.4.0. Declare ARG VERSION, use it in a LABEL, and build "
                   "with --build-arg VERSION=0.4.0.", expected="0.4.0", actual=labels.get(LABEL, "no label"))
    _, ver = _serve("busboard-api:0.4", 18088)
    if ver.get("version") != "0.4.0":
        raise Fail("The label is right, but /version does not say 0.4.0: pass the argument on with ENV BUSBOARD_VERSION.",
                   expected="0.4.0", actual=ver.get("version"))
    d = docker("build", "-q", "-t", CHECK_TAG, here, timeout=300)
    if d.returncode == 0:
        default = (json.loads(docker("image", "inspect", CHECK_TAG).stdout)[0]["Config"].get("Labels") or {}).get(LABEL)
        docker("rmi", "-f", CHECK_TAG)
        if default != "dev":
            raise Fail("Built without --build-arg, the label should fall back to dev (ARG VERSION=dev).",
                       expected="dev", actual=default)
    return ("busboard-api:0.4 knows its own version: in a standard OCI label that any tool can read, and at /version for "
            "people and monitors. Built without --build-arg it says dev, never a wrong number.")
