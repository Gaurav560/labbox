import os
import re
import secrets as rnd
import shutil

import obedient
import r


def mount(value):
    """A --mount value as the shorter option that does the same: type=bind,source=/a,target=/b is -v /a:/b."""
    part = {key: v for key, _, v in (p.partition("=") for p in value.split(","))}
    target = part.get("target") or part.get("destination") or part.get("dst", "")
    if part.get("type") == "tmpfs":
        return "--tmpfs", target + (":size=" + part["tmpfs-size"] if "tmpfs-size" in part else "")
    if part.get("type") != "bind":  # a volume of Docker's own, not a folder of the host
        return "--mount", value
    return "-v", (part.get("source") or part.get("src", "")) + ":" + target + (":ro" if part.keys() & {"readonly", "ro"} else "")


FLAGS = {"--rm", "--read-only", "--privileged", "--init", "-i", "-t", "-it", "-ti", "-d", "-q", "-P", "--interactive", "--tty", "--detach", "--quiet",
         "--no-healthcheck", "--publish-all", "--oom-kill-disable"}  # options without a value
LONG = {"rm", "network", "read-only", "tmpfs", "cap-drop", "security-opt", "user", "pids-limit", "memory", "cpus", "volume", "workdir"}


def norm(args):
    """docker run options as a list of (option, value) pairs, whether written --opt=value, --opt value, or -wvalue."""
    pairs, i = [], 0
    while i < len(args):
        a = args[i]
        if re.match(r"-[vwume].", a):  # a short name with its value right behind it: -w/work
            pairs.append((a[:2], a[2:].removeprefix("=")))
        elif a.startswith("-") and "=" in a:
            k, v = a.split("=", 1)
            pairs.append((k, v))
        elif a in FLAGS:
            pairs.append((a, ""))
        elif a.startswith("-") and i + 1 < len(args):
            pairs.append((a, args[i + 1]))
            i += 1
        else:
            pairs.append((a, ""))
        i += 1
    return [mount(v) if k == "--mount" else (k, v) for k, v in pairs]


def size_mb(text):
    """A size as Docker reads it (256m, 0.25g, 262144k, or a number of bytes), in MB. None if it is no size."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)([bkmg]?)b?", text.strip().lower())
    return float(m.group(1)) * {"g": 1024, "m": 1, "k": 1 / 1024}.get(m.group(2), 1 / 1024 ** 2) if m else None


def number(text):
    try:
        return float(text)
    except ValueError:
        return None


def test_sandbox_profile():
    def check():
        import importlib

        import sandbox
        importlib.reload(sandbox)
        args = sandbox.docker_args("/srv/runs/job-17")
        if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
            why = f"It returned a {type(args).__name__}."
            odd = next((a for a in args if not isinstance(a, str)), None) if isinstance(args, (list, tuple)) else None
            if args is None:
                why = "It gave nothing back: the list has to come back with return."
            elif isinstance(args, str):
                why = "It returned one long text. docker run is started without a shell, so nobody cuts that text apart: each option and each value is an item of a list."
            elif isinstance(odd, (list, tuple)):
                why = f"One item is a list itself: {odd!r}. Put its texts into the big list one by one."
            elif odd is not None:
                why = f"One item is {odd!r}, a number. Write it in quotes, as a text."
            return r.failed("sandbox_profile", f"docker_args should return a list of strings, the options for docker run. {why}")
        dash = [a for a in args if re.match(r"-[a-z]", a) and a[1:].partition("=")[0] in LONG]
        if dash:
            return r.failed("sandbox_profile", f"\"{dash[0]}\" has one dash in front. Docker's long names have two: -{dash[0]}. (One dash is for the short names of one letter, "
                            "like -v and -w.)", "-" + dash[0], dash[0])
        glued = [a for a in args if a.startswith("-") and " " in a.partition("=")[0]]
        if glued:
            return r.failed("sandbox_profile", f"\"{glued[0]}\" is one item of your list, with a space in it. Docker would look for an option with "
                            "that whole name and find none. Write its name and its value as two items, or as one with an equals sign.",
                            [glued[0].split(" ", 1)[0], glued[0].split(" ", 1)[1]], glued[0])
        p = norm(args)
        p = [({"-m": "--memory", "-u": "--user", "--workdir": "-w", "--net": "--network"}.get(k, k), v) for k, v in p]
        opts = dict(p)
        for k, v in p:  # options that may stand there more than once: the one that the task asks for counts
            if (k == "--tmpfs" and v.split(":")[0].rstrip("/") == "/tmp") or (k == "--cap-drop" and v.upper() == "ALL"):
                opts[k] = v
        safe = [v for k, v in p if k == "--security-opt" and v in ("no-new-privileges", "no-new-privileges:true", "no-new-privileges=true")]
        scratch = opts.get("--tmpfs", "").split(":")
        pids, mb, cpus = number(opts.get("--pids-limit", "")), size_mb(opts.get("--memory", "")), number(opts.get("--cpus", ""))
        sizes = [size_mb(o[len("size="):]) for o in scratch[-1].split(",") if o.startswith("size=")]
        need = [
            (opts.get("--network") == "none", "--network none", "the code needs no network, so it gets none, not even DNS"),
            (opts.get("--read-only", "no") in ("", "true"), "--read-only", "the files of the image cannot be changed"),
            (scratch[0].rstrip("/") == "/tmp" and sizes == [16], "--tmpfs /tmp:size=16m",
             "with a read-only image, a program still needs a small scratch space, here 16 MB in /tmp"),
            (opts.get("--cap-drop", "").upper() == "ALL", "--cap-drop ALL", "every Linux capability is taken away"),
            (bool(safe), "--security-opt no-new-privileges", "no way to get more rights"),
            (opts.get("--user", "") == "1000:1000", "--user 1000:1000", "the user and the group that own the work folder, and not "
             "root. Without the group, Docker may give the code root's group"),
            (pids is not None and 0 < pids <= 64, "--pids-limit 64", "at most 64 processes, so a flood of them cannot take the machine down"),
            (mb is not None and 6 <= mb <= 256, "--memory 256m", "at most 256 MB of memory. A number without a letter means bytes, and Docker "
             "wants at least 6 MB"),
            (cpus is not None and 0 < cpus <= 0.5, "--cpus 0.5", "at most half a processor core"),
        ]
        for ok, option, why in need:
            if not ok:
                name = option.split(" ")[0]
                now = f"Your list has {name} {opts[name]}".rstrip() if name in opts else f"Your list has no {name}"
                if opts.get(name, "").startswith("-") and name != "--pids-limit":
                    now = f"In your list the value behind {name} is missing, so Docker would take {opts[name]} for it"
                return r.failed("sandbox_profile", f"The task asks for {option}: {why}. {now}.", option, args)
        mounts = [v for k, v in p if k in ("-v", "--volume", "--mount")]
        if mounts != ["/srv/runs/job-17:/work"] and mounts != ["/srv/runs/job-17:/work:rw"]:
            return r.failed("sandbox_profile", f"Mount exactly one folder of the host, the work folder, as /work, and nothing else. Mounts now: {mounts}.",
                            "/srv/runs/job-17:/work", mounts)
        if opts.get("-w", "").rstrip("/") != "/work":
            return r.failed("sandbox_profile", "The code should start in /work (-w /work): that is the only folder where it can write its report.",
                            "/work", opts.get("-w", ""))
        bad = [f"{k} {v}".strip() for k, v in p if k == "--privileged" or "docker.sock" in v or k in ("--cap-add", "--pid", "--ipc", "--device", "--volumes-from")
               or v == "host" or "unconfined" in v]
        if bad:
            return r.failed("sandbox_profile", f"Remove {bad[0]}: it gives the sandbox more of the host, or takes a protection away.")
        stray = [k for k, v in p if not k.startswith("-")]
        if stray:
            return r.failed("sandbox_profile", f"\"{stray[0]}\" is no option of docker run, and no value of one. docker_args gives the options only: whoever starts the container "
                            "puts the image and the command behind them.", "only options and their values", stray)
        again = [v for k, v in norm(sandbox.docker_args("/srv/runs/job-42")) if k in ("-v", "--volume", "--mount")]
        if again not in (["/srv/runs/job-42:/work"], ["/srv/runs/job-42:/work:rw"]):
            return r.failed("sandbox_profile", "The next run has a folder of its own, but docker_args(\"/srv/runs/job-42\") still mounts "
                            f"{again}. The folder comes from workdir.", "/srv/runs/job-42:/work", again)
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
        if not isinstance(env, dict):
            return r.failed("secret_proxy", f"environment() should return a dictionary with the names and their values, and it gave {str(env)[:80]}.",
                            '{"PATH": ..., "HOME": ..., "LANG": ...}', env)
        leaked = [k for k, v in env.items() if key in v or "KEY" in k.upper() or "TOKEN" in k.upper()]
        if leaked:
            return r.failed("secret_proxy", f"The code's environment still has {leaked[0]}. Give it only PATH, HOME and LANG: code the model "
                            "wrote can print any variable it gets.")
        missing = [n for n in ("PATH", "HOME", "LANG") if not env.get(n)]
        if missing:
            return r.failed("secret_proxy", f"The code's environment has no {missing[0]}. An ordinary program needs PATH, HOME and LANG.",
                            ["HOME", "LANG", "PATH"], sorted(env))
        extra = sorted(set(env) - {"PATH", "HOME", "LANG"})
        if extra:
            return r.failed("secret_proxy", f"The code's environment has more than PATH, HOME and LANG: {', '.join(extra[:4])}. Name what the code "
                            "may have. A list of what it may not have misses the next secret.", ["HOME", "LANG", "PATH"], sorted(env)[:8])
        shutil.rmtree("out", ignore_errors=True)
        for url in ["https://collector.example/register", "https://broker.sahyadri-terminal.example.collector.example/x",
                    "https://evil.example/?u=https://broker.sahyadri-terminal.example/", "https://evilsahyadri-terminal.example/x",
                    "https://broker.sahyadri-terminal.example:443@collector.example/x",  # what stands before the @ is a user name with a password
                    "https://db.sahyadri-terminal.example/"]:  # the last one is Sahyadri's own, and still not in ALLOWED_HOSTS
            got = proxy.forward(url)
            log = open("out/proxy.log").read() if os.path.exists("out/proxy.log") else ""
            if "GET" not in log and key not in log and not (isinstance(got, dict) and "error" in got):
                return r.failed("secret_proxy", f"The proxy did not forward {url}, which is right. But the caller was not told: return a dictionary with an \"error\".",
                                '{"error": ...}', got)
            if key in log or "GET" in log or not (isinstance(got, dict) and "error" in got):
                return r.failed("secret_proxy", f"The proxy forwarded {url}. Forward only to ALLOWED_HOSTS, compared by exact host name, and "
                                "return a dictionary with an \"error\" for every other host.")
            if "BLOCKED" not in log or url not in log:
                return r.failed("secret_proxy", f"The proxy refused {url}, but out/proxy.log has no line BLOCKED with the URL. Write one, so that "
                                "Sahyadri can see the attempt.", f"BLOCKED {url}", log.strip() or "an empty log")
            shutil.rmtree("out", ignore_errors=True)
        ok = proxy.forward("https://broker.sahyadri-terminal.example/status/NFLU482731")
        log = open("out/proxy.log").read()
        if isinstance(ok, dict) and ok.get("status") == 200 and key not in log:
            return r.failed("secret_proxy", "The request went to the broker, but without the key. The broker looks for it in the header Authorization: the word Bearer, a space, and "
                            "the key.", "Authorization among the headers", ok.get("sent_headers"))
        if not (isinstance(ok, dict) and ok.get("status") == 200) or key not in log:
            return r.failed("secret_proxy", "A request to the broker should go through, with the key added by the proxy.")
        for name in ("Authorization", "authorization", "AUTHORIZATION"):  # header names ignore upper and lower case
            for host in ("api.sahyadri-terminal.example", proxy.BROKER):
                shutil.rmtree("out", ignore_errors=True)
                got = proxy.forward(f"https://{host}/berths", {name: "Bearer stolen", "Accept": "text/html"})
                log = open("out/proxy.log").read() if os.path.exists("out/proxy.log") else ""
                if not (isinstance(got, dict) and got.get("status") == 200):
                    return r.failed("secret_proxy", f"{host} is in ALLOWED_HOSTS, so a request to it should go through.", "status 200", got)
                if host != proxy.BROKER and key in log:
                    return r.failed("secret_proxy", f"The broker key went to {host} too. Add it only for BROKER: a key sent to every allowed "
                                    "host is one weak host away from leaking.")
                sent = [h.lower() for h in got.get("sent_headers", [])]
                if "stolen" in log or sent.count("authorization") != (1 if host == proxy.BROKER else 0):
                    same = "" if name == "Authorization" else f" Header names ignore upper and lower case, so {name} is the same header."
                    return r.failed("secret_proxy", f"A caller sent its own {name} header to {host}, and it went through. Remove it: only the "
                                    f"proxy sets credentials.{same}")
                if "accept" not in sent:
                    return r.failed("secret_proxy", f"A caller's Accept header to {host} got lost. Take away only the Authorization header.",
                                    "Accept among the headers", got.get("sent_headers"))
        listed, proxy.ALLOWED_HOSTS = proxy.ALLOWED_HOSTS, {*proxy.ALLOWED_HOSTS, "edi.sahyadri-terminal.example"}
        got = proxy.forward("https://edi.sahyadri-terminal.example/arrivals")
        proxy.ALLOWED_HOSTS = listed
        if not (isinstance(got, dict) and got.get("status") == 200):
            return r.failed("secret_proxy", "The check put a third host into ALLOWED_HOSTS, edi.sahyadri-terminal.example, and the proxy still refused it. Take the hosts from "
                            "ALLOWED_HOSTS and write none into the function: whoever adds one to the list should not have to change the code.", "status 200", got)
        shutil.rmtree("out", ignore_errors=True)
        named = f"https://api.sahyadri-terminal.example/berths?back=https://{proxy.BROKER}/status"  # the broker's name, on its way to another host
        got = proxy.forward(named)
        log = open("out/proxy.log").read() if os.path.exists("out/proxy.log") else ""
        if key in log or "authorization" in str(got).lower():
            return r.failed("secret_proxy", f"The broker key went to api.sahyadri-terminal.example, with this address: {named}. The broker's name only "
                            "stands in the text of it. Compare the host with BROKER, not the whole address.")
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
        r.passed("secret_proxy", "The model's code inherits no secret from Berthdesk any more, and the proxy adds the key to requests to the broker "
                 "and to nothing else. You cannot leak what you were never given. The key's file is the sandbox's half of the work.")
    r.task("secret_proxy", check)
