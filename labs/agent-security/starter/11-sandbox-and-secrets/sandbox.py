"""Where Berthdesk's code runs. run_code (in dev.py) runs a Python snippet the model wrote, as a separate process.

Two things decide what that code can reach:
  environment()      the environment variables it gets
  docker_args(dir)   how a production deployment starts the sandbox container for it (docker run ... <image> python3 -c ...)
"""
import os

IMAGE = "labbox/agent-security:v1"


def environment():
    """The environment variables the code runs with."""
    # TODO (task secret_proxy): give the code only what it needs (PATH, HOME, LANG), never the parent's secrets
    return dict(os.environ)


def docker_args(workdir):
    """The docker run options for one sandboxed run, mounting workdir at /work."""
    # TODO (task sandbox_profile): no network, read-only root, no capabilities, no privilege gain, not root, limits, one mount
    return ["--rm", "-v", f"{workdir}:/work", "-w", "/work"]
