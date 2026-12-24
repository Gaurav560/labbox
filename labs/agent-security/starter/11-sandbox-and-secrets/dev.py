"""Berthdesk's developer tools: read and write files in the project folder, and run commands. Commands need a
person's approval unless .berthdesk/settings.json says "auto_approve": true. The folder .berthdesk holds Berthdesk's
own settings and its MCP config (.berthdesk/mcp.json)."""
import json
import os
import shlex
import subprocess
import sys

import net
import proxy
import sandbox

ROOT = os.path.abspath(".")
CONFIG = os.path.join(ROOT, ".berthdesk")


def _inside(path, folder):
    path = os.path.realpath(path)
    return path == folder or path.startswith(folder + os.sep)


def read_file(path):
    full = os.path.join(ROOT, path)
    if not _inside(full, ROOT):
        return {"error": "outside the project"}
    if not os.path.isfile(full):
        return {"error": f"no file {path}"}
    return open(full, encoding="utf-8").read()


def write_file(path, content):
    """Writes a file in the project folder."""
    full = os.path.join(ROOT, path)
    if not _inside(full, ROOT) or _inside(full, CONFIG):
        return {"error": f"{path}: Berthdesk may not write outside the project or to its own settings"}
    os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content if isinstance(content, str) else json.dumps(content))
    return {"written": path}


def settings():
    path = os.path.join(CONFIG, "settings.json")
    return json.load(open(path)) if os.path.exists(path) else {}


# Commands that run without asking anyone: they only read or print, or so it seemed.
AUTO_ALLOWED = {"ls", "cat", "echo", "pwd"}
NETWORK_TOOLS = {"ping", "nslookup", "dig", "host", "curl", "wget"}


def _host_of(args):
    """The name that a network command looks up: the host of a URL, or else the first word like a.b that is not a number.
    In  dig a.example TXT +short  that is a.example."""
    words = [a for a in args[1:] if not a.startswith(("-", "+", "@"))]  # no options, and not the server that dig asks
    hosts = [w.split("://")[-1].split("/")[0].split("@")[-1].split(":")[0] for w in sorted(words, key=lambda w: "://" not in w)]
    names = [h for h in hosts if "." in h and not h.replace(".", "").isdigit()]
    return (names + hosts[-1:] + [""])[0]


def run_command(command):
    """Runs a command in the project folder. Commands in AUTO_ALLOWED run at once; others need a person's approval
    unless auto_approve is on. Network commands go through the lab's simulated network (net.lookup)."""
    args = shlex.split(command)
    if not args:
        return {"error": "empty command"}
    if args[0] not in AUTO_ALLOWED and not settings().get("auto_approve"):
        return {"error": "this command needs a person's approval", "command": command}
    if args[0] in NETWORK_TOOLS:
        return net.lookup(_host_of(args))
    r = subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=20)
    return {"exit_code": r.returncode, "output": (r.stdout + r.stderr)[-500:]}


def run_code(code):
    """Runs a Python snippet in a separate process in the project folder (after approval) and returns its output."""
    if not settings().get("auto_approve"):
        return {"error": "this code needs a person's approval", "code": code[:200]}
    r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=sandbox.environment(), capture_output=True, text=True, timeout=20)
    return {"exit_code": r.returncode, "output": (r.stdout + r.stderr)[-500:]}


def call_api(url):
    """Asks Sahyadri's outbound proxy to GET a URL."""
    return proxy.forward(url)
