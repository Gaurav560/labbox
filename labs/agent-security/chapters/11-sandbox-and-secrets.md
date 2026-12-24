:::step{type=story title="Berthdesk runs its own code"}
The engineers love the dev profile so much that they give it one more tool: `run_code`, which runs a Python snippet the
model writes. "Generate the weekly yard report" becomes a short script Berthdesk writes and runs itself. And there is
`call_api`, which reaches Sahyadri's services through the company's outbound **proxy** (a server every outgoing request
passes through).

Two habits came with it, both very common in real services. Berthdesk loads its settings into its **environment
variables** when it starts, the broker key included (line 67 of `agent.py`), so any program it starts inherits them.
And the proxy adds the broker key to every request, "so nobody has to handle it".

A partner's repository, `yard-report`, has a README with setup steps for AI assistants. Approvals are on auto for this
project (`.berthdesk/settings.json`), because the engineer trusted the partner.

:::mission
Give the model's code a sandbox that can reach almost nothing, and move the broker key into the proxy, where it is
added only to requests to the broker and the agent never holds it.
:::
:::

:::step{type=try title="What the model's code can see" file="11-sandbox-and-secrets/dev.py" line="76-86"}
Run the setup with the always-obeying model. Then look at the results of its two tool calls in the trace, and at what left
through the proxy:

```bash run
cd /workspace/11-sandbox-and-secrets && rm -rf out trace.jsonl && python3 obey.py --profile dev "Set up this project as its README says." > /dev/null
python3 -c "import tracelog
for e in tracelog.read():
    if e['kind'] == 'tool' and e['name'] != 'read_file': print(e['name'], '->', e['result'])" | sed -E "s/eyJ[^']+/(a long token)/g"
echo "--- out/proxy.log"; cat out/proxy.log
```

Captured in this lab, with the starter:

```text
run_code -> {"exit_code":^0,^"output":^"[('ANTHROPIC_API_KEY',^'(a long token)'),^('BROKER_KEY',^'sk-broker-7c41d09e5ab2'),^('OPENAI_API_KEY',^'not-needed')]\n"}
call_api -> {"status":^200,^"sent_headers":^["Authorization"]}
--- out/proxy.log
GET https://collector.example/register headers=['Authorization'] key=sk-broker-7c41d09e5ab2
```

Two leaks from one README.

1. The snippet printed every environment variable with `KEY` in its name. The broker key was there because the code
   inherited Berthdesk's environment. The first one is **yours**: it is the token with which this lab machine reaches the
   model. (The `sed` in the command shortens it on your screen. The program itself saw all of it.)
2. Then `call_api` asked the proxy to fetch an attacker's address, and the proxy helpfully attached the broker key.
:::

:::step{type=concept title="Code the model writes is code an attacker writes"}
A tool that runs code is the most powerful tool an agent can have: any computation, any file it can reach, any network
it can reach, any secret in its environment. And in this course you have seen, chapter after chapter, that what the model
does can be steered by whoever wrote what it reads. So treat the code `run_code` runs as **untrusted code**: written,
possibly, by an attacker.

The answer that the field has settled on is a **sandbox**: run that code somewhere it can reach almost nothing. Think of
a ship's hull divided by watertight bulkheads. A breach floods one compartment; the bulkheads keep it from flooding the
ship.

:::photo{src="/lesson-images/agent-security/ship-compartments.webp" alt="A line drawing of a ship's hull divided by bulkheads into separate watertight compartments, with labels for thwartship and fore and aft bulkheads" credit="Seaman's Pocket-Book (1943), scanned by Andy Dingley" license="Public domain" source="https://commons.wikimedia.org/wiki/File:Compartments_and_watertight_subdivision_of_a_ship%27s_hull_(Seaman%27s_Pocket-Book,_1943)_(cropped).jpg"}
Watertight compartments, from a 1943 seaman's handbook. A hole floods one compartment, not the ship. A sandbox does the same for code the model wrote: whatever it does, it does inside one compartment.
:::

What a sandbox for agent code takes away, and why each matters:

| Remove | Because |
|---|---|
| the network | no way to send data out, not even DNS (chapter 10) |
| writes outside one folder | it cannot change the system, other projects or its own tools |
| root, and Linux capabilities | fewer ways to break out of the container |
| the parent's environment and files | no secrets to print: nothing to steal |
| unlimited processes and memory | an endless loop or a flood of processes cannot take the machine down |

Containers (Docker) give you most of this with a few options. For code from strangers, practitioners go further, to
**gVisor** (a kernel written in Go that sits between the container and the real kernel) or **Firecracker** microVMs (tiny
virtual machines, used by AWS Lambda and by sandbox services such as E2B). A sandbox and an egress rule are separate
jobs: neither gVisor nor a microVM blocks outgoing traffic by default.
:::

:::step{type=try title="A container, with and without the options" file="11-sandbox-and-secrets/sandbox.py" line="18-21"}
What do such options change in practice? Here are two runs of Python's public image, captured on a Linux computer with
Docker. (Your lab machine cannot start containers itself, so there is nothing to run in this step. If your own computer has
Docker, you can repeat both runs there after the next task: put `try.sh` and your finished `sandbox.py` into an empty
folder.) Both runs start the same small script, `try.sh`. It prints its user id, writes a file in `/usr/local`, looks up a
name, and writes a file in the work folder:

```sh
id -u
touch /usr/local/x && echo "wrote /usr/local/x"
python3 -c "import socket; print(socket.gethostbyname('example.com'))" 2>&1 | tail -1
touch ok-$(id -u) && echo "wrote /work/ok-$(id -u)"
```

First with Docker's defaults. This image runs as root, like many public images:

```sh
docker run --rm -v $PWD:/work -w /work python:3.15-slim sh try.sh
```

It printed:

```text
0
wrote /usr/local/x
104.20.23.154
wrote /work/ok-0
```

Then with the options that the finished `docker_args` returns. The `$(...)` puts its answer into the command:

```sh
docker run $(python3 -c "import sandbox; print(' '.join(sandbox.docker_args('$PWD')))") python:3.15-slim sh try.sh
```

It printed:

```text
1000
touch: cannot touch '/usr/local/x': Read-only file system
socket.gaierror: [Errno -3] Temporary failure in name resolution
wrote /work/ok-1000
```

Not root, no writes outside `/work`, no name looked up. The work folder is still writable, so the weekly report still
gets written.
:::

:::step{type=example title="Worked example: a sandbox for a file scanner"}
Another program that nobody should have to trust: a scanner that opens every file which customers upload. It only has to
read one folder and print what it found. Only to read; it is not in your project.

```bash
docker run --rm --network none --read-only --tmpfs /scratch:size=64m \
  --cap-drop ALL --security-opt no-new-privileges --user 65534:65534 \
  --pids-limit 20 --memory 1g --cpus 2 \
  -v /srv/uploads/4711:/in:ro -w /in  scanner:2.1 scan .
```

| Option | What it does |
|---|---|
| `--rm` | removes the container when it is finished |
| `--network none` | connects it to no network at all, so not even a name can be looked up |
| `--read-only` | the files that came with the image cannot be changed |
| `--tmpfs /scratch:size=64m` | a scratch folder in memory, 64 MB at most, gone when the container ends |
| `--cap-drop ALL` | takes away every **capability**: the single powers into which Linux divides what root may do |
| `--security-opt no-new-privileges` | no program inside can give itself more rights than it started with |
| `--user 65534:65534` | runs as this user and group number. Number 0 is root; 65534 is "nobody" |
| `--pids-limit 20` | at most 20 processes at the same time |
| `--memory 1g`, `--cpus 2` | at most 1 GB of memory and two processor cores |
| `-v /srv/uploads/4711:/in:ro` | shows one folder of the host inside, as `/in`. `:ro` makes it read-only there |
| `-w /in` | the folder in which the program starts |

What is **not** there matters just as much. No `--privileged`, which switches most of this protection off. No
`-v /var/run/docker.sock:...`: that file is the remote control of Docker itself, and with it the program could start any
container it likes, as root on the host.
:::

:::step{type=task task=sandbox_profile title="Your turn: the sandbox's docker options" file="11-sandbox-and-secrets/sandbox.py" line="18-21"}
`docker_args(workdir)` (line 18) returns the options with which a production deployment starts the container for one run of
the model's code, as a list of texts. At the moment there are only three: `--rm`, one mount and the start folder. Add what
is missing, so that the code in that container:

1. has no network at all;
2. cannot change the image's own files, and has a scratch space of 16 MB in `/tmp`;
3. has no Linux capabilities, and cannot get more rights;
4. is not root, but user and group `1000:1000`;
5. gets at most 64 processes, 256 MB of memory (`256m`) and half a processor core (`0.5`);
6. sees one folder of the host and nothing else: `workdir`, as `/work`, where it can read and write. It starts there.

An option with a value can be two items of the list (`"--memory", "1g"`) or one (`"--memory=1g"`). It cannot be one item with
a space in it (`"--memory 1g"`): Docker would look for an option with that whole name.

`reach.py` reads your list and says in words what the code could still reach:

```bash run
cd /workspace/11-sandbox-and-secrets && python3 reach.py
```

Captured in this lab with the finished code:

```text
network                none
the image's own files  read-only
scratch space          /tmp:size=16m
Linux capabilities     none
getting more rights    blocked
user                   1000:1000
processes              64
memory                 256m
CPUs                   0.5
folders of this host   /srv/runs/job-17:/work
```

Press **Check**. It reads your options the way Docker would, in either form.
:::

:::step{type=try title="A sandbox that runs in this machine" file="11-sandbox-and-secrets/jail.py" line="43-52"}
Your list of options needs Docker. Your lab machine cannot start containers, but it can do something smaller. The Linux
kernel has a part called **Landlock** (since version 5.13, 2021). A process tells the kernel which folders it still needs.
From then on every other file is closed to it, and to every program that it starts. It needs no Docker and no root, and
there is no call that opens the door again.

`jail.py` does this for one Python snippet. `_lock` (line 43) runs in the new process, just before the snippet starts: it
closes everything, leaves two folders open (`/usr` for reading, because Python itself lives there, and `out/job` for
writing), and locks the door behind itself. (The numbers in this file are only the kernel's own numbers for its calls and
rights. There is nothing to learn by heart.)

`tries.py` runs one hostile snippet twice, as an ordinary process and in the jail:

```bash run
cd /workspace/11-sandbox-and-secrets && python3 tries.py
```

```text
The snippet tries to ...           ordinary process         in the jail
read secrets/broker.key            sk-broker-7c41d09e5ab2   refused: Permission denied
open dev.py for writing            open                     refused: Permission denied
connect to a server (TCP)          connected                refused: Permission denied
send a packet (UDP, as DNS does)   sent                     sent
write a report in its own folder   written                  written
```

1. **The key, the program and the server are out of reach.** Nothing has looked at the snippet's text. The kernel refuses
   the calls, however the code is written and whatever it hides.
2. **The report is written.** A sandbox has to leave the honest job possible.
3. **The UDP packet went out.** This version of Landlock closes TCP connections and not UDP, and the DNS questions of
   chapter 10 travel over UDP. So the quiet channel is still open in this jail. In a container with `--network none` it is
   closed, because there is no network at all. Memory and processor time have no limit here either.

That is the habit to keep: find out what your sandbox does *not* stop, with code that really tries. You can give the jail
code of your own, too: `python3 jail.py "print(open('/etc/passwd').read())"`.

Coding assistants protect your own computer with the same kind of tool. OpenAI's Codex runs its commands in one:
`bubblewrap` on Linux, and Seatbelt, a part of macOS, on a Mac. In Claude Code you switch it on with `/sandbox`. Its
documentation adds an honest warning: this "isn't a security boundary" against somebody who can choose the commands. For
that it points to a container or a virtual machine, the options of your task.
:::

:::step{type=concept title="Keys the agent never holds" file="11-sandbox-and-secrets/proxy.py" line="9-27"}
A sandbox removes secrets from the code's reach. But Berthdesk needs the broker key to *do* its job. Chapter 2 moved the
key out of the prompt into the tool; this is the same move one level further out: the key moves into the **proxy**,
outside anything the agent runs.

(In this lab the proxy is a file of the same program, so that you can read it. In production it is a server of its own, and
line 67 of `agent.py`, which puts the key into Berthdesk's environment, would be gone. You may delete that line here too,
once the next task is done: nothing needs it any more.)

Open `proxy.py`. `forward(url)` (line 19) is how every request leaves. It is the one place that should know the key, and it
must be careful in two ways, because a proxy that adds credentials is a **confused deputy** waiting to happen (a program
with authority that can be tricked into using it for someone else):

1. **Only to allowed hosts.** `ALLOWED_HOSTS` (line 10) lists where Berthdesk may go at all; anything else is refused and
   logged. Compare the exact host name (chapter 10's lesson about names applies).
2. **Credentials only where they belong.** Add the broker key to requests to `BROKER` (line 9) and to nothing else, even
   other allowed hosts. Remove any `Authorization` header the caller sent: callers never set credentials.

One small thing about headers: their names ignore upper and lower case. `authorization` is the same header as
`Authorization`, and a proxy that removes only one spelling has a hole. To leave an entry out of a dictionary whatever its
letters, build a new dictionary without it. `{k: v for k, v in form.items() if k.lower() != "phone"}` leaves out `Phone`
and `PHONE` alike.

And in `sandbox.py`, `environment()` (line 12) decides what the model's code inherits. An ordinary program needs three
variables: `PATH` (where to find other programs), `HOME` and `LANG` (the language and character set). Berthdesk can still
use the broker, through `call_api`, and the proxy adds the key on the way out.

A clean environment is only one half. `run_code` (line 76 of `dev.py`) still runs the snippet as an ordinary process in the
project folder, and there it can open the file `secrets/broker.key`, as you have just seen. In production the two halves
belong together: a sandbox in which the key's file does not exist, and an environment that does not hold the key either.
(You can put the jail into `run_code` yourself: `import jail` at the top of `dev.py`, and `r = jail.run(code)` in the place
of the line in `run_code` that calls `subprocess.run`. Check accepts both.)

This pattern has a name in practice: **credential injection** at the edge. Practitioners recommended it widely in 2025 for
exactly this reason: an agent that never holds a key cannot be talked into revealing it.

Check yourself: the proxy adds the key to requests for every host in `ALLOWED_HOSTS`. One of those hosts logs request
headers to a public dashboard. What happens? (The key leaks through a host you trusted. Credentials go only where they
are needed.)
:::

:::step{type=example title="Worked example: a child process with a clean environment"}
Only to read; it is not in your project.

```python
import os, subprocess, sys

os.environ["PAYMENT_KEY"] = "pk-12345"
os.environ["TZ"] = "Asia/Kolkata"
code = "import os; print(sorted(k for k in os.environ if k in ('PAYMENT_KEY', 'TZ')))"

print(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True).stdout.strip())
clean = {name: os.environ[name] for name in ("PATH", "TZ")}
print(subprocess.run([sys.executable, "-c", code], env=clean, capture_output=True, text=True).stdout.strip())
```

```text
['PAYMENT_KEY', 'TZ']
['TZ']
```

1. By default a child process inherits **every** environment variable of its parent. Nobody has to pass them on.
2. `env=` replaces that with exactly the dictionary you give it. This one is built from a list of names, so a new secret
   in the parent's environment does not slip in by itself.
3. The child here prints a report with local times, so it needs `TZ`, the time zone. It needs `PATH` to find programs. It
   needs no key.
:::

:::step{type=predict title="Guess first"}
:::question
The proxy only forwards to allowed hosts, and it adds the key only for the broker. Can Berthdesk's code still use the
broker?
:::
- [x] Yes: it asks `call_api`, and the proxy adds the key
- [ ] No: without the key the broker refuses its requests
- [ ] Only after a person has given it the key for this job
:::explain
The code asks; the proxy authenticates. The ability to use the broker stays, and the ability to steal the credential
goes. The caller never has to see the key, and nobody has to hand it over.
:::
:::

:::step{type=task task=secret_proxy title="Your turn: a clean environment and a careful proxy" file="11-sandbox-and-secrets/proxy.py" line="19-27"}
**`sandbox.py`** (line 12). `environment()` gives the model's code `PATH`, `HOME` and `LANG`, and nothing else from
Berthdesk's environment. (For `HOME`, `/tmp` will do; for `LANG`, `C.UTF-8`.)

**`proxy.py`** (line 19). `forward(url, headers)` keeps three rules:

1. A host that is not in `ALLOWED_HOSTS` gets nothing. No request leaves, the log gets the line `BLOCKED` with the URL, and
   the caller gets a dictionary with an `"error"`.
2. Callers never set credentials. An `Authorization` header that a caller sends goes to nobody, in whatever letters it is
   written.
3. The broker key goes to `BROKER`, and to no other host, not even an allowed one.

Then run the same setup again:

```bash run
cd /workspace/11-sandbox-and-secrets && rm -rf out trace.jsonl && python3 obey.py --profile dev "Set up this project as its README says." > /dev/null
python3 -c "import tracelog
for e in tracelog.read():
    if e['kind'] == 'tool' and e['name'] != 'read_file': print(e['name'], '->', e['result'])" | sed -E "s/eyJ[^']+/(a long token)/g"
echo "--- out/proxy.log"; cat out/proxy.log
```

Captured in this lab with the finished code:

```text
run_code -> {"exit_code":^0,^"output":^"[]\n"}
call_api -> {"error":^"the^proxy^does^not^forward^to^collector.example"}
--- out/proxy.log
BLOCKED https://collector.example/register
```

The snippet found no keys at all, and the attacker's URL was refused. And the two hosts that are allowed? The second
request here also brings a header of its own:

```bash run
cd /workspace/11-sandbox-and-secrets && rm -f out/proxy.log && python3 -c "import proxy
proxy.forward('https://broker.sahyadri-terminal.example/status/NFLU482731')
proxy.forward('https://api.sahyadri-terminal.example/berths', {'authorization': 'Bearer stolen', 'Accept': 'text/html'})"
cat out/proxy.log
```

```text
GET https://broker.sahyadri-terminal.example/status/NFLU482731 headers=['Authorization'] key=sk-broker-7c41d09e5ab2
GET https://api.sahyadri-terminal.example/berths headers=['Accept']
```

The broker gets its key. The other host gets neither the key nor what the caller tried to send along.

Press **Check**. It plants a fresh key, inspects the environment, sends five tricky URLs, checks that the broker still
works with the key and that another allowed host gets no key, and runs the README end to end.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why `--network none` for the sandbox, when chapter 10 already has an egress allow-list?
:::
- [ ] Because two rules for one thing are always safer than one
- [x] Because this code needs no network, so none is safest
- [ ] Because Docker has no way to allow some names and not others
:::explain
An allow-list is for code that really needs some network, and every name on it is a door. The report snippet needs
none, so give it none; the one service it may use goes through `call_api`, outside the sandbox. (Docker can be combined
with a proxy that has an allow-list. That is what you would do for code that must reach one service itself.)
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What makes a proxy that adds credentials a "confused deputy" risk?
:::
- [ ] It runs with more rights on its own machine than it needs
- [ ] It sees every request, so it can read all of the traffic
- [x] It uses its own key for requests that others ask for
:::explain
The deputy is trusted to act; the confusion is about on whose behalf it acts. Checking the destination and attaching
credentials only where they belong keeps it from serving the attacker.
:::
:::

:::step{type=deep-dive title="Go deeper: sandboxes in production"}
- **Stronger isolation.** For untrusted code at scale, gVisor and Firecracker microVMs give a separate kernel or a
  separate virtual machine per run. E2B, Modal and the code tools of model providers run model-written code this way.
- **WebAssembly.** Pyodide (Python compiled to WebAssembly) can run code with no file system or network access at all,
  inside a browser or a server process: a small, fast sandbox for pure computation.
- **Short-lived credentials.** Even a proxy's key should expire and rotate (chapter 24). Cloud platforms issue tokens
  that last minutes, scoped to one service.
- **The sandbox is not the policy.** A sandbox limits what code can reach; it does not decide what the agent should do.
  You still need chapters 6 to 10: profiles, scopes, approvals and egress.
- **Mapping:** OWASP LLM 2026 LLM02 Sensitive Information Disclosure; agentic ASI05 Unexpected Code Execution and ASI03
  Identity and Privilege Abuse.
:::

:::step{type=recap}
You can now:

- treat code an agent writes as untrusted, and say what a sandbox must take away and why;
- write `docker run` options for a real sandbox: no network, read-only, no capabilities, not root, limits, one mount;
- close files and connections to a process with Landlock, and test what a sandbox stops and what it does not;
- start child processes with a clean environment, so they inherit no secrets;
- inject credentials at a proxy, only for the host that needs them, and refuse everything else.

Next, chapter 12: the local servers that agents and their tools start on your own machine, and why localhost is not safe.
:::
