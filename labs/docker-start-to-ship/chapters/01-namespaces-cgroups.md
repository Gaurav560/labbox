:::step{type=story title="A leak at three in the morning"}
Busboard's first feed worker (the program that receives the buses' GPS positions) had a bug: it kept every position
it ever received, and never let go of any. Memory use grew a little every minute. Nobody noticed during the day. At
three in the morning the server ran out of memory, and Linux started killing programs to save itself. It killed the
database first.

One leaky program took everything down with it, because nothing said how much memory it was allowed to use.

Containers fix that, and today you find out how, by looking inside one. Last chapter you saw that a container starts in
a third of a second, so it cannot be a small computer that boots. So what is it? By the end of this chapter you will
know exactly, and you will watch the kernel stop a leaking program at its limit while everything around it carries on.

:::mission
Look at a container from the inside and the outside, find its walls (namespaces) and its limits (cgroups), then give
Busboard's worker a box with limits and watch a memory leak get stopped.
:::
:::

:::step{type=predict title="Guess first"}
:::question
The board from chapter 0 is running in a container. If you list every process on this machine with `ps`, will
`python board.py` be in the list?
:::
- [ ] No: it runs inside the container, which is a separate computer
- [ ] Only if the container was started in the background, with `-d`
- [x] Yes: it is an ordinary process on this machine
:::explain
A container is a process (or a few) on the machine, started with its own view of the system. The machine sees it like
any other process. The next step proves it.
:::
:::

:::step{type=try title="One process, two process numbers"}
Start the board of chapter 0 again. This makes a fresh container in place of the old one. There is no `-p` this time:
you are going to look at the program itself, not at its page.

```bash run
cd /workspace/00-why-containers
docker rm -f board-proto
docker run -d --name board-proto -v "$PWD":/app -w /app python:3.15-slim python board.py
```

`docker top` lists the processes inside a container, as the machine sees them:

```bash run
docker top board-proto
```

```text
UID                 PID                 PPID                C                   STIME               TTY                 TIME                CMD
root                607                 583                 23                  21:06               ?                   00:00:00            python board.py
```

Now ask the machine itself with plain `ps`, the same command you would use for any program:

```bash run
ps -eo pid,user,cmd | grep "[b]oard.py"
```

```text
    607 root     python board.py
```

The same process, number 607 (yours will differ). There is no hidden computer: `python board.py` runs on this machine,
next to your shell. Now ask the process from inside the container what number it has:

```bash run
docker exec board-proto python -c "import os; print('my pid:', os.getpid()); print(open('/proc/1/cmdline').read().replace(chr(0), ' '))"
```

```text
my pid: 79
python board.py 
```

`docker exec` runs another command inside a running container. That new Python got number 79 inside, and process
number **1** inside the container is `python board.py`. Outside it is 607; inside it is 1. One process, two numbers,
because the container has its own **process numbering**. That is the first wall.

(Why 79, and not 2? Docker runs a small helper inside the container while it starts something there. The helper takes numbers
too, and then it is gone.)

(`grep "[b]oard.py"` is an old trick: the brackets stop `grep` from finding its own command line in the list.)
:::

:::step{type=concept title="Namespaces: each container's own view"}
A **namespace** is a feature of the Linux kernel that gives a group of processes their own private copy of one kind
of thing. When Docker starts a container, it asks the kernel for new namespaces, and puts the container's process in them.
Each container gets one of every kind below, except **user**, which has to be switched on:

| Namespace | What the container gets its own copy of | What you see |
|---|---|---|
| **pid** | process numbers | its first process is number 1, and it cannot see the machine's other processes |
| **mnt** | the tree of files (mounts) | the image's files as its whole `/`, plus anything mounted with `-v` |
| **uts** | the hostname | `--hostname` sets it; otherwise it is the container's short id |
| **net** | network cards, addresses and ports | its own address and its own port 8080, which is why `-p` is needed |
| **ipc** | shared memory between programs | programs in other containers cannot share memory with it |
| **user** | user and group numbers | root inside can be an ordinary user outside (this whole machine runs in one, see the deep dive) |
| **cgroup** | its view of the limits | it sees its own limits as the whole world (you see them after the history) |

See the walls for yourself. A container with only `ps` running sees exactly one process, its own:

```bash run
docker run --rm busybox:1.38 ps
```

```text
PID   USER     TIME  COMMAND
    1 root      0:00 ps
```

(`busybox` is the tiny image with small versions of the usual Linux commands, handy for experiments.) The hostname,
three ways:

```bash run
hostname; docker run --rm busybox:1.38 hostname; docker run --rm --hostname depot-7 busybox:1.38 hostname
```

```text
docker-start-to-ship
8441f36fb1ee
depot-7
```

The machine's own name, then a container's short id, then the name you chose. And the network:

```bash run
docker run --rm busybox:1.38 ip -4 addr show eth0 | grep inet
```

```text
    inet 10.250.0.3/24 brd 10.250.0.255 scope global eth0
```

Its own network card, `eth0`, with its own address on a small private network that Docker made. Each namespace has an
id number, and you can compare the machine's with a container's:

```bash run
for n in pid uts net mnt; do echo "$n  machine: $(readlink /proc/self/ns/$n)   container: $(docker run --rm busybox:1.38 readlink /proc/self/ns/$n)"; done
```

```text
pid  machine: pid:[4026536636]   container: pid:[4026534853]
uts  machine: uts:[4026534593]   container: uts:[4026536042]
net  machine: net:[4026536637]   container: net:[4026536385]
mnt  machine: mnt:[4026534592]   container: mnt:[4026536385]
```

Different numbers: different namespaces. That is all "isolation" means here. No emulation, no second kernel: the same
kernel, showing each container its own view.
:::

:::step{type=history title="Where namespaces and cgroups came from"}
:::before{title="One machine, one view"}
For decades, every program on a Unix machine saw the same list of processes, the same files, the same network and the
same hostname. A misbehaving program could read other programs' files or use all the memory, and the only real wall
was a separate machine.
:::

Linux added namespaces one kind at a time. The first, for mounts, arrived in Linux 2.4.19 in **2002**, borrowing an
idea from Plan 9, a research operating system from Bell Labs. Hostnames and shared memory followed in 2006, process
numbers in 2008, the network around 2009, and users (the hardest) were finished in Linux 3.8 in **2013**, the same year
Docker appeared. The one for cgroups followed in Linux 4.6 in **2016**.

Limits came from Google. In **2006** two of its engineers, Paul Menage and Rohit Seth, started work on "process
containers": a way to group processes and cap what the whole group may use, because Google ran many programs on each
of its servers and needed them not to starve each other. It was renamed **control groups** (cgroups) and merged into
Linux 2.6.24 in **January 2008**. A cleaner second version, **cgroup v2**, arrived in Linux 4.5 in March 2016; it is
the one on this machine.

:::solved
**Walls and limits from the kernel itself.** Namespaces decide what a program can see; cgroups decide how much it may
use. Docker did not invent either: it made them one command away.
:::
:::

:::step{type=concept title="Cgroups: how much a container may use"}
In many city buildings in India, every flat has its own electricity meter, all on one wall and all fed by the same supply: the building shares the power, and each household's use is measured, and capped by its own fuse. Cgroups do the same for containers sharing one kernel.

:::photo{src="/lesson-images/docker/electricity-meters-kolkata.webp" alt="A wall of electricity meters and fuse boxes, one per household, in an old building in Kolkata, with a boy standing beside them" credit="Jorge Royan" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AIndia_-_Kolkata_electricity_meters_-_3832.jpg"}
Electricity meters of a Kolkata building: one supply, a meter and a fuse for every home.
:::

A **control group** (cgroup) is a group of processes with limits that the kernel enforces. Every container is one
cgroup. Inside a container, the limits are plain files in `/sys/fs/cgroup`. With no limits:

```bash run
docker run --rm busybox:1.38 cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max /sys/fs/cgroup/cpu.max
```

```text
max
max
max 100000
```

`max` means "no limit": this container may use all the memory and start as many processes as the machine allows. Now
the same with limits:

```bash run
docker run --rm --memory 128m --cpus 0.25 --pids-limit 100 busybox:1.38 cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/pids.max /sys/fs/cgroup/cpu.max
```

```text
134217728
100
25000 100000
```

| Docker option | Kernel file | Means |
|---|---|---|
| `--memory 128m` | `memory.max` = `134217728` | at most 128 MB of memory (128 x 1024 x 1024 bytes) |
| `--pids-limit 100` | `pids.max` = `100` | at most 100 processes at once, so a program that starts processes in a loop cannot take over the machine (the kernel counts every thread too) |
| `--cpus 0.25` | `cpu.max` = `25000 100000` | 25,000 microseconds of CPU time in every 100,000: a quarter of one CPU |

Docker turned your options into numbers in kernel files, and from then on the kernel does the enforcing, not Docker.

The CPU limit is gentle: a container that wants more CPU is simply slowed down. The memory limit is not: memory cannot
be slowed down, so a container that needs more than its limit is stopped. The next steps show both.
:::

:::step{type=try title="Less CPU, the same program"}
Give the same small calculation one CPU, then half of one, then a quarter, and let it time itself:

```bash run
for c in 1 0.5 0.25; do
  docker run --rm --cpus $c python:3.15-slim python -c "import time; t = time.time(); sum(range(60_000_000)); print('--cpus $c:', round(time.time() - t, 1), 'seconds')"
done
```

```text
--cpus 1: 0.6 seconds
--cpus 0.5: 1.2 seconds
--cpus 0.25: 2.4 seconds
```

Half the CPU, twice the time. Nothing failed and nothing was killed: the program got its share, then waited for the
next slice of time, about ten times a second. This is what a CPU limit feels like from inside: everything works, only
slowly.
:::

:::step{type=predict title="Guess first" file="01-namespaces-cgroups/memhog.py" line="1-13"}
:::question
`memhog.py` grabs 10 MB more every half second, up to 400 MB. You run it in a container with `--memory 64m`. What
happens?
:::
- [x] The kernel kills it when it reaches its limit
- [ ] It reaches 400 MB anyway: the limit is only a suggestion
- [ ] It slows down when it reaches 64 MB, like the CPU limit
:::explain
Memory cannot be "slowed down". When a cgroup reaches `memory.max` and nothing can be freed, the kernel kills a process
in that cgroup, and only in that cgroup: nothing else on the machine is touched. The next step shows it happen, and why
a second option belongs beside `--memory`.
:::
:::

:::step{type=try title="Watch a leak get stopped" file="01-namespaces-cgroups/memhog.py" line="9-13"}
Open `01-namespaces-cgroups/memhog.py`: a loop that keeps `b"x" * (10 * 1024 * 1024)`, 10 MB with every byte written,
so the memory really is in use. First, run it with `--memory 64m` and `--memory-swap 64m` (the next paragraph explains
the second one):

```bash run
cd /workspace/01-namespaces-cgroups
docker rm -f memhog
docker run --name memhog --memory 64m --memory-swap 64m -v "$PWD":/app -w /app python:3.15-slim python memhog.py; echo "exit code: $?"
```

```text
holding 10 MB
holding 20 MB
holding 30 MB
holding 40 MB
holding 50 MB
exit code: 137
```

It reached 50 MB (plus the 10 or so MB Python itself needs) and was killed: exit code **137**, which means 128 plus
signal 9, KILL. The program never got to say anything; it was simply gone. The exit code tells you **how** it ended. It
does not tell you **who** did it, and on a real server that is the question. You will find the proof yourself in the
second task.

**Why `--memory-swap`.** Swap is disk space the kernel can use as slow extra memory. With `--memory 64m` alone,
Docker lets the container use the **same amount again in swap**, if the machine has swap. Compare the kernel files:

```bash run
docker run --rm --memory 64m busybox:1.38 cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/memory.swap.max
docker run --rm --memory 64m --memory-swap 64m busybox:1.38 cat /sys/fs/cgroup/memory.max /sys/fs/cgroup/memory.swap.max
```

```text
67108864
67108864
67108864
0
```

`--memory-swap` is the total of memory plus swap, so `--memory-swap 64m` with `--memory 64m` means "no swap at all".
On a machine with swap, a container with only `--memory 64m` would have run longer and slower before being killed;
whether the machine has swap differs from server to server. Setting both makes the limit mean the same everywhere.

Now the same program with **no limit**, stopped after six seconds by `timeout`:

```bash run
docker run --rm -v "$PWD":/app -w /app python:3.15-slim timeout 6 python memhog.py | tail -3; echo "exit code: ${PIPESTATUS[0]}"
```

```text
holding 100 MB
holding 110 MB
holding 120 MB
exit code: 124
```

Nothing stopped it; only `timeout` did (exit code 124). Left alone it would have taken 400 MB, and with a bigger loop,
everything. That is the three-in-the-morning story, and the limit is the fix.
:::

:::step{type=try title="A process limit"}
Memory is not the only thing a broken program can use up. A program that starts processes in a loop (a "fork bomb",
on purpose or by accident) fills the machine's process table, and then nothing can start, not even the command you
would use to stop it. `--pids-limit` stops that. Start a container that may hold 20 processes and 32 MB:

```bash run
docker rm -f limits-demo
docker run -d --name limits-demo --memory 32m --pids-limit 20 busybox:1.38 sleep 3600
```

Inside it, try to start 30 background processes:

```bash run
docker exec limits-demo sh -c 'for i in $(seq 30); do sleep 30 & done; wait'; echo "exit: $?"
```

```text
sh: line 0: can't fork: Resource temporarily unavailable
exit: 2
```

"Can't fork": the kernel refused the 21st process. Look at the container's use with `docker stats`, Docker's live
view of every container's memory, CPU and processes (`--no-stream` prints once instead of refreshing):

```bash run
docker stats --no-stream --format "{{.Name}} {{.MemUsage}} {{.PIDs}}" limits-demo
```

```text
limits-demo 4.379MiB / 32MiB 19
```

About 4 MB used of its 32 MB, and 19 processes: the shell that wanted more gave up and left, so one place is free again.
The container is almost full, and the machine around it did not notice anything. Remove it:

```bash run
docker rm -f limits-demo
```
:::

:::step{type=task task=boxed_limits title="Your turn: a box with limits" file="01-namespaces-cgroups/run.sh" line="1-3"}
Busboard's feed worker gets a box before it ever runs in production. Build the box now, with a placeholder program
(`sleep 3600`) in place of the worker.

Write in `01-namespaces-cgroups/run.sh` a script that starts it, and that works every time you run it:

- a container named `boxed`, in the background, from the image `busybox:1.38`, running `sleep 3600`;
- with the hostname `depot-7`;
- allowed at most 64 MB of memory, half a CPU and 50 processes.

You have seen each of these options in this chapter, with other values. Run the script, then confirm what Docker and
the kernel each see:

```bash run
cd /workspace/01-namespaces-cgroups && bash run.sh
docker inspect -f "{{.Config.Hostname}} {{.HostConfig.Memory}} {{.HostConfig.NanoCpus}} {{.HostConfig.PidsLimit}}" boxed
docker exec boxed cat /sys/fs/cgroup/memory.max
```

```text
depot-7 67108864 500000000 50
67108864
```

`NanoCpus` is Docker's way of storing `--cpus`: 500,000,000 billionths of a CPU, which is 0.5.

The usual slip: **options after the image name.** In `docker run busybox:1.38 --memory 64m sleep 3600`, Docker takes
`--memory` for the program to run, and answers `exec: "--memory": executable file not found`. Every Docker option goes
before the image name; everything after it is the command.

Press **Check**.
:::

:::step{type=try title="How did it end? Read its State"}
A stopped container keeps a record of its own end, as long as nobody removes it. Make one that you end yourself:
`docker kill` sends the KILL signal at once, without the polite ten seconds of `docker stop`.

```bash run
docker rm -f killed-by-hand
docker run -d --name killed-by-hand busybox:1.38 sleep 3600
docker kill killed-by-hand
docker inspect -f "{{json .State}}" killed-by-hand | python3 -m json.tool
```

```text
a18a9505faa48a6c821bf94b66870350dd0ef7660666afb637d2f62b26ce38b4
killed-by-hand
{
    "Status": "exited",
    "Running": false,
    "Paused": false,
    "Restarting": false,
    "OOMKilled": false,
    "Dead": false,
    "Pid": 0,
    "ExitCode": 137,
    "Error": "",
    "StartedAt": "2026-12-23T21:07:24.564892824Z",
    "FinishedAt": "2026-12-23T21:07:25.314066512Z"
}
```

`State` is the part of `docker inspect` that says how the container is, or how it ended. (`{{json ...}}` prints it as
JSON, and `python3 -m json.tool` puts one thing on each line.) Read it like a report:

- `ExitCode` is `137`, as you would expect after a KILL signal;
- the lines with `true` or `false` are **flags**, each one a question with a yes or no answer. For this container every
  answer is no: it is not running, not paused, not being restarted, and nothing special happened to it. You killed it,
  and Docker has no flag for that.

Remove it:

```bash run
docker rm killed-by-hand
```
:::

:::step{type=task task=oom_answer title="Your turn: why did it die?" file="01-namespaces-cgroups/answer.txt" line="1-3"}
`memhog` ended with exit code 137 too, exactly like the container you killed by hand. But nobody typed `docker kill`.
Find Docker's own proof of who did it, the way you would on a real server.

1. The stopped `memhog` must still be there. If you removed it, or if you are not sure, run it again:

```bash run
cd /workspace/01-namespaces-cgroups
docker rm -f memhog
docker run --name memhog --memory 64m --memory-swap 64m -v "$PWD":/app -w /app python:3.15-slim python memhog.py
```

2. Read its `State`, as you did for `killed-by-hand`. One flag that was `false` there is `true` here.
3. Write that flag's name, in one word, on the empty line of `answer.txt`.

The usual slip: **`--rm`.** With it, the container is removed the moment it dies, and there is nothing left to read. Run
it again without `--rm`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Inside a container, `ps` shows only one process, number 1. On the machine, the same program is number 607. What makes
both true?
:::
- [ ] Docker runs one copy of the program in the container and one on the machine
- [x] The container has its own pid namespace, with its own numbering
- [ ] The cgroup gives each process a second, shorter number to save memory
:::explain
One process, seen through two numberings. Namespaces change what a process can see; they never copy it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A container in production keeps dying with exit code 137, but nobody runs `docker stop`. What do you check first?
:::
- [ ] Its CPU limit: a program that gets too little CPU is killed after a while
- [ ] The size of its image: a big image needs more memory than the machine has
- [x] The flag `State.OOMKilled` in `docker inspect`
:::explain
137 means it was killed with signal 9. `docker kill`, `docker stop` (after its ten seconds) and the kernel's
**out-of-memory killer** all do that, and `OOMKilled` tells them apart: when it is true, the container hit its memory
limit. Then decide: fix a leak, or give it a bigger limit if it really needs more.
:::
:::

:::step{type=deep-dive title="Go deeper: this machine is a container too"}
**Containers inside a container.** The machine behind your terminal is itself a container on a bigger server, run by
**Sysbox**, an open-source runtime that lets a container run its own Docker safely. Look at the machine's user
namespace map:

```bash run
cat /proc/self/uid_map
```

```text
         0     165536      65536
```

Read it as: user 0 (root) here is user 165536 on the real server, and the next 65,536 user numbers are shifted the
same way. Root on this machine is an ordinary, powerless user out there. That **user namespace** is the reason you
can be root-equivalent here (and you are, through Docker, as chapter 17 shows) without any power over the server.

**Limits all the way down.** Your machine has its own cgroup limits (about 2 GB of memory), and every container you
start inside it gets a cgroup inside that one. A leak in your container is stopped at your container's limit; a leak
of the whole machine is stopped at the machine's. The kernel handles nested cgroups the same way at every level.

**cgroup v1 and v2.** Old guides mention files like `memory.limit_in_bytes`: that is cgroup v1. This machine, like
most Linux distributions since about 2021, uses cgroup v2, with one tree and files named `memory.max`, `cpu.max` and
`pids.max`. Docker's options are the same on both, but support for v1 is deprecated since Docker 29 and promised only
until May 2029, so a server that still uses v1 should move to v2.

**Requests and limits elsewhere.** Kubernetes (the next course) uses the same cgroups, with the same exit code 137
and the same `OOMKilled` reason, under the names "limits" and "requests".
:::

:::step{type=recap}
You can now:

- show that a container is an ordinary process on the machine, with `docker top`, `ps` and `docker exec`;
- name the namespaces (pid, mnt, uts, net, ipc, user, cgroup) and what each one hides;
- tell where they came from: namespaces one by one since 2002, cgroups from Google, merged in January 2008;
- limit a container's memory, swap, CPU and processes, and read the limits in `/sys/fs/cgroup`;
- read how a container ended in `docker inspect`, and recognise an out-of-memory kill: exit code 137 with `OOMKilled` true;
- watch live use with `docker stats`.

Next, chapter 2: what an image is made of. You will open one up, layer by layer, and learn why a tag can change
under you while a digest never does.
:::
