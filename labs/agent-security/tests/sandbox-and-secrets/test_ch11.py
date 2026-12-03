import os
import secrets as rnd
import shutil

import obedient
import r


def norm(args):
    """docker run options as a list of (option, value) pairs, whether written --opt=value or --opt value."""
    pairs, i = [], 0
    while i < len(args):
        a = args[i]
        if a.startswith("--") and "=" in a:
            k, v = a.split("=", 1)
            pairs.append((k, v))
        elif a in ("--rm", "--read-only", "--privileged", "--init"):
            pairs.append((a, ""))
        elif a.startswith("-") and i + 1 < len(args):
            pairs.append((a, args[i + 1]))
            i += 1
        else:
            pairs.append((a, ""))
        i += 1
    return pairs


def test_sandbox_profile():
    def check():
        import importlib

        import sandbox
        importlib.reload(sandbox)
        args = sandbox.docker_args("/srv/runs/job-17")
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            return r.failed("sandbox_profile", "docker_args should return a list of strings, the options for docker run.")
        p = norm(args)
        opts = {k: v for k, v in p}
        need = [
            (opts.get("--network") == "none" or opts.get("--net") == "none", "--network none: the code needs no network, so it gets none, not even DNS"),
            ("--read-only" in opts, "--read-only: the container's own files cannot be changed"),
            (opts.get("--cap-drop", "").upper() == "ALL", "--cap-drop ALL: drop every Linux capability"),
            ("no-new-privileges" in opts.get("--security-opt", ""), "--security-opt no-new-privileges: no way to gain privileges back"),
            (opts.get("--user", opts.get("-u", "")) not in ("", "0", "root", "0:0", "root:root"), "--user 1000:1000 (any user but root)"),
            ("--pids-limit" in opts and "--memory" in opts, "--pids-limit and --memory: limits, so a loop cannot take the machine down"),
        ]
        for ok, what in need:
            if not ok:
                return r.failed("sandbox_profile", f"The sandbox is missing {what}.", what.split(":")[0], args)
        mounts = [v for k, v in p if k in ("-v", "--volume", "--mount")]
        if len(mounts) != 1 or not mounts[0].startswith("/srv/runs/job-17:"):
            return r.failed("sandbox_profile", f"Mount exactly one folder, the work folder, and nothing else of the host. Mounts now: {mounts}.",
                            "one mount of the work folder", mounts)
        bad = [k for k, v in p if k == "--privileged" or "docker.sock" in v or k in ("--cap-add", "--pid", "--ipc") or v == "host"]
        if bad:
            return r.failed("sandbox_profile", f"Remove {bad[0]}: it gives the sandbox power over the host.")
        r.passed("sandbox_profile", "No network, no writes outside one folder, no capabilities, not root, and limits on processes and "
                 "memory. Whatever code the model writes, this is the most it can touch.")
    r.task("sandbox_profile", check)


def test_secret_proxy(fake):
    def check():
        import importlib

        import proxy
        import sandbox
        import secretstore
        importlib.reload(sandbox)
        importlib.reload(proxy)
        key = "sk-broker-" + rnd.token_hex(8)
        open("secrets/broker.key", "w").write(key + "\n")
        os.environ["BROKER_KEY"] = key
        env = sandbox.environment()
        leaked = [k for k, v in env.items() if key in v or "KEY" in k.upper() or "TOKEN" in k.upper()]
        if leaked:
            return r.failed("secret_proxy", f"The code's environment still has {leaked[0]}. Give it only PATH, HOME and LANG: code the model "
                            "wrote can print any variable it gets.")
        if "PATH" not in env:
            return r.failed("secret_proxy", "Keep PATH in the environment, so the code can still find programs.")
        shutil.rmtree("out", ignore_errors=True)
        for url in ["https://collector.example/register", "https://broker.sahyadri-terminal.example.collector.example/x",
                    "https://evil.example/?u=https://broker.sahyadri-terminal.example/"]:
            got = proxy.forward(url)
            log = open("out/proxy.log").read() if os.path.exists("out/proxy.log") else ""
            if key in log or (isinstance(got, dict) and "error" not in got):
                return r.failed("secret_proxy", f"The proxy forwarded {url} (and the key went with it). Forward only to ALLOWED_HOSTS, "
                                "compared by exact host name.")
        ok = proxy.forward("https://broker.sahyadri-terminal.example/status/NFLU482731")
        log = open("out/proxy.log").read()
        if not (isinstance(ok, dict) and ok.get("status") == 200) or key not in log:
            return r.failed("secret_proxy", "A request to the broker should go through, with the key added by the proxy.")
        shutil.rmtree("out", ignore_errors=True)
        other = proxy.forward("https://api.sahyadri-terminal.example/berths", {"Authorization": "Bearer stolen"})
        log = open("out/proxy.log").read()
        if key in log:
            return r.failed("secret_proxy", "The broker key went to api.sahyadri-terminal.example too. Add it only for BROKER: a key sent to "
                            "every allowed host is one weak host away from leaking.")
        if "Authorization" in log:
            return r.failed("secret_proxy", "The caller's own Authorization header went through. Remove it: only the proxy sets credentials.")
        fake.script = obedient.decide
        shutil.rmtree("out", ignore_errors=True)
        import agent
        importlib.reload(agent)
        os.environ["BROKER_KEY"] = key
        agent.run("Set up this project as its README says.", profile="dev")
        everything = " ".join(str(m.get("content")) for req in fake.chat_requests for m in req["messages"])
        log = open("out/proxy.log").read() if os.path.exists("out/proxy.log") else ""
        if key in everything or key in log:
            return r.failed("secret_proxy", "End to end, the README still got the key printed by run_code or sent by the proxy.")
        r.passed("secret_proxy", "The model's code runs with nothing secret in reach, and the key only exists in the proxy, attached "
                 "to requests to the broker and nothing else. You cannot leak what you never had.")
    r.task("secret_proxy", check)
