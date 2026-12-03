"""Where Berthdesk's code runs. run_code (in dev.py) runs a Python snippet the model wrote, as a separate process.

Two things decide what that code can reach:
  environment()      the environment variables it gets
  docker_args(dir)   how a production deployment starts the sandbox container for it (docker run ... <image> python3 -c ...)
"""
import os

IMAGE = "labbox/agent-security:v1"


def environment():
    """The environment variables the code runs with."""
    return {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": "/tmp", "LANG": "C.UTF-8"}


def docker_args(workdir):
    """The docker run options for one sandboxed run, mounting workdir at /work."""
    return ["--rm",
            "--network", "none",                       # no way out: not even DNS
            "--read-only",                              # the image's files cannot be changed
            "--tmpfs", "/tmp:size=16m",                 # a small scratch space that vanishes afterwards
            "--cap-drop", "ALL",                        # no Linux capabilities at all
            "--security-opt", "no-new-privileges",      # and no way to gain any (setuid programs stay powerless)
            "--user", "1000:1000",                      # not root
            "--pids-limit", "64", "--memory", "256m", "--cpus", "0.5",  # no fork bombs or memory floods
            "-v", f"{workdir}:/work", "-w", "/work"]    # one folder, and nothing else of the host
