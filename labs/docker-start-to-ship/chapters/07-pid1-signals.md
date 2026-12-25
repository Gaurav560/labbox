:::step{type=story title="Ten seconds, every time"}
You have seen it twice already. In chapter 0, `docker stop first-board` took ten and a half seconds and the container
ended with exit code 137: killed. In chapter 5, uvicorn said `Started server process [68]`, not 1, and BuildKit warned
about `JSONArgsRecommended`.

Ten seconds sounds harmless. It is not. Every deploy stops the old containers: ten seconds each, for every service,
on every release. Worse, a killed program gets no chance to finish what it was doing: the request half answered, the
row half written, the message taken from a queue and never processed.

And Busboard's new **feed worker** has a quieter problem. It runs fine, but processes that have finished are piling up
inside its container, and nothing removes them.

Both come from the same place: **process 1**, the first process in a container, which has special duties in Linux
that most programs were never written to perform.

:::mission
Find out why `docker stop` waits ten seconds, make the API stop in a fraction of a second with a clean exit, then find
the zombie processes in the feed worker and get rid of them with an init process.
:::
:::

:::step{type=concept title="How docker stop works"}
A signal to a program is like a railway signal to a train driver: a message the driver must be watching for. A train whose
driver ignores the signal keeps going until something stronger stops it, which is exactly what happens to a container that
ignores `docker stop`.

:::photo{src="/lesson-images/docker/semaphore-signal-mettupalayam.webp" alt="A tall railway semaphore signal with a red and white arm beside tracks at a small Indian station with a long platform building" credit="David Brossard" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3ASemaphore_Signal_in_the_Mettupalayam_Railway_Station_%2815382871336%29.jpg"}
A semaphore signal at Mettupalayam railway station, Tamil Nadu.
:::

Programs on Linux are told things with **signals**: small numbered messages the kernel delivers to a process. Two
matter here:

| Signal | Number | Means | Can the program ignore it? |
|---|---|---|---|
| `SIGTERM` | 15 | "please stop": finish what you are doing and exit | yes, or handle it in its own way |
| `SIGKILL` | 9 | stop now: the kernel removes the process | no |

`docker stop` is polite first and forceful after:

1. it sends `SIGTERM` to **process 1** of the container (only to process 1);
2. it waits up to **10 seconds** (change it with `docker stop -t 30` or `--stop-timeout` on `docker run`);
3. if process 1 is still running, it sends `SIGKILL`.

Exit code **143** (128 + 15) means the program ended because of `SIGTERM`; **0** means it caught the signal and exited
normally; **137** (128 + 9) means it was killed at the end of the wait. So `Exited (137)` after a `docker stop` that
took ten seconds means one thing: **process 1 ignored `SIGTERM`**.
:::

:::step{type=predict title="Guess first" file="07-pid1-signals/api/Dockerfile" line="8-9"}
:::question
`api/Dockerfile` ends with `CMD uvicorn app.main:app --host 0.0.0.0 --port 8080`. When a container starts, which
program is process 1?
:::
- [ ] `uvicorn`, because it is the first word of the command
- [ ] `docker`, which starts and watches every container
- [x] `/bin/sh`, a shell
:::explain
A `CMD` written as plain words is the **shell form**: Docker runs it as `/bin/sh -c "your words"`. The shell is
process 1, and uvicorn is its child. The next step proves it.
:::
:::

:::step{type=try title="Who is process 1?"}
Build version 0.3 as it is, start it, and list its processes. (`python:3.15-slim` has no `ps` command, so use
`docker top`, which runs `ps` from outside.)

```bash run
cd /workspace/07-pid1-signals
docker build -q -t busboard-api:0.3 api
docker rm -f api-shell
docker run -d --name api-shell busboard-api:0.3; sleep 2
docker top api-shell -o pid,ppid,cmd
docker exec api-shell cat /proc/1/cmdline | tr "\0" " "; echo
```

```text
sha256:7f1a0f80232cf533daec9509d43b342a8f76c4917ba36efd0a9cb10dc181d4ef
0cb39bba51b653dc66a28daddc69ef2bf9ad8f2c54fad24e96b29e3239a67268
PID                 PPID                CMD
926                 903                 /bin/sh -c uvicorn app.main:app --host 0.0.0.0 --port 8080
1066                926                 /usr/local/bin/python3.15 /usr/local/bin/uvicorn app.main:app --host 0.0.0.0 --port 8080
/bin/sh -c uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Two processes: the shell (926 seen from outside, and process 1 inside, as `/proc/1/cmdline` shows) and uvicorn, its
child. Docker stored the command exactly as it will run it:

```bash run
docker inspect -f "{{json .Config.Cmd}}" api-shell
```

```text
["/bin/sh","-c","uvicorn app.main:app --host 0.0.0.0 --port 8080"]
```

Now stop it:

```bash run
time docker stop api-shell; docker inspect -f "exit={{.State.ExitCode}}" api-shell
```

```text
api-shell

real    0m10.533s
user    0m0.013s
sys     0m0.013s
exit=137
```

Ten seconds, then killed.
:::

:::step{type=concept title="Why process 1 is special"}
Two facts explain the ten seconds:

1. **`docker stop` signals only process 1.** Here that is the shell. The shell does not pass `SIGTERM` on to its child,
   so uvicorn never hears it.
2. **Process 1 is protected.** The Linux kernel does not apply a signal's default action ("terminate") to the first
   process of a process namespace: process 1 receives only signals it has installed a handler for. On a normal
   machine, process 1 is `init` (today usually systemd), and killing it by accident would bring down the whole system,
   so the kernel guards it. In a container, whatever you start is process 1, and gets the same protection, wanted or
   not. `/bin/sh` installs no handler for `SIGTERM`, so it simply carries on.

The fix is the **exec form**: write the command as a JSON list of words, each in double quotes. The Dockerfile of
Busboard's new feed worker (`feed/Dockerfile`, line 5) does it already:

```dockerfile
CMD ["python", "feed.py"]
```

Docker then starts the program directly, with no shell in between, so the program itself is process 1. The feed worker has
a handler for `SIGTERM` (you will read it in a moment), so it can answer:

```bash run
cd /workspace/07-pid1-signals
docker build -q -t busboard-feed:0.1 feed
docker rm -f feed-try
docker run -d --name feed-try busboard-feed:0.1; sleep 2
docker exec feed-try cat /proc/1/cmdline | tr "\0" " "; echo
time docker stop feed-try; docker inspect -f "exit={{.State.ExitCode}}" feed-try
docker rm feed-try
```

```text
sha256:c3b8dba1d6b464c16fab1040a6b00689aed7d4ebe8ec4923c1290b53b6d38ac6
d956bbd8c48ad61c1e005c7b209edeb6b5a0a0cf3cd35f9da400c0099c694cc7
python feed.py
feed-try

real    0m0.627s
user    0m0.018s
sys     0m0.008s
exit=0
feed-try
```

Process 1 is the worker, and it stopped by itself, with exit code 0, long before the ten seconds were over. Uvicorn has
such a handler too: it stops taking new requests, finishes the ones in progress, and exits with code 0. It only has to
hear the signal.

| Form | Written as | Process 1 is | Hears `docker stop` |
|---|---|---|---|
| shell form | `CMD python feed.py` | `/bin/sh` | no (10 s, then killed) |
| exec form | `CMD ["python", "feed.py"]` | `python` | yes, if it has a handler |

:::diagram{name="docker-stop"}
Why the shell form takes ten seconds to stop and ends with exit code 137.
:::

The same holds for `ENTRYPOINT` (you meet it after your first task). In the exec form, nothing
expands `$VARIABLES` (there is no shell to do it); the program must read its environment itself, as uvicorn and
FastAPI do.

This is what BuildKit's warning meant:

```bash run
cd /workspace/07-pid1-signals
docker build --check api 2>&1 | tail -9
```

```text
WARNING: JSONArgsRecommended - https://docs.docker.com/go/dockerfile/rule/json-args-recommended/
JSON arguments recommended for CMD to prevent unintended behavior related to OS signals
api/Dockerfile:9
--------------------
   7 |     EXPOSE 8080
   8 |     # TODO (task clean_stop): make uvicorn itself process 1, so that it hears docker stop.
   9 | >>> CMD uvicorn app.main:app --host 0.0.0.0 --port 8080
  10 |
--------------------
```
:::

:::step{type=task task=clean_stop title="Your turn: a stop in a fraction of a second" file="07-pid1-signals/api/Dockerfile" line="8-9"}
In `07-pid1-signals/api/Dockerfile`, change the last instruction so that uvicorn itself is process 1. The command stays the
same, word for word; only the form changes. Delete the TODO. Then confirm that the build check is clean, and stop a
container of the new image:

```bash run
cd /workspace/07-pid1-signals
docker build --check api 2>&1 | tail -1
docker build -q -t busboard-api:0.3 api
docker rm -f api-shell api-exec
docker run -d --name api-exec busboard-api:0.3
for i in $(seq 30); do docker logs api-exec 2>&1 | grep "startup complete" && break; sleep 1; done
docker top api-exec -o pid,ppid,cmd
time docker stop api-exec; docker inspect -f "exit={{.State.ExitCode}}" api-exec; docker logs api-exec 2>&1 | tail -4
```

```text
Check complete, no warnings found.
sha256:54488703d732c60fcc11370fc06edae4cde6a3b8e13354f203c127a221e2bcb8
api-shell
e0bd47231247c508f4e15b6c31c73abcdd61250bd40cc4a5806f6f4db4afd84e
INFO:     Application startup complete.
PID                 PPID                CMD
6108                6084                /usr/local/bin/python3.15 /usr/local/bin/uvicorn app.main:app --host 0.0.0.0 --port 8080
api-exec

real    0m0.679s
user    0m0.024s
sys     0m0.011s
exit=0
INFO:     Shutting down
INFO:     Waiting for application shutdown.
INFO:     Application shutdown complete.
INFO:     Finished server process [1]
```

One process, uvicorn, which is process 1 (`Finished server process [1]`). It heard `SIGTERM`, shut down in order, and
exited with 0, in **0.7 seconds** instead of ten and a half.

The usual slips:

- **Single quotes.** `['python', 'feed.py']` is not JSON (JSON needs double quotes), so Docker treats the whole line as
  shell form again. The warning stays, and the shell looks for a program with a strange name: `[python,: not found`.
- **One string with spaces.** `["python feed.py"]` asks Docker to run a program whose name is that whole sentence:
  `exec: "python feed.py": executable file not found in $PATH`. Each word is its own string.

Press **Check**.
:::

:::step{type=try title="A program and its arguments: ENTRYPOINT with CMD"}
Until now every Dockerfile of Busboard ended with `CMD`, and you know what `CMD` does: it holds the command that runs when
you give no other. Write something behind the image's name, and it replaces the whole `CMD`. For a server that is right. For a tool it is a nuisance: you
would have to type the program's name every time.

A second instruction separates the program from its arguments. **`ENTRYPOINT`** is the program, and it always runs. **`CMD`** then holds
only the arguments that the program gets when you give none. Here is the voice that calls out the stops in Varunpur's buses. Its program is `echo`, and its
first argument is fixed as well:

```bash run
docker pull -q busybox:1.38
mkdir -p /tmp/announcer && cd /tmp/announcer
cat > Dockerfile <<'END'
FROM busybox:1.38
ENTRYPOINT ["echo", "Next stop:"]
CMD ["Railway Station"]
END
docker build -q -t announcer:1 .
docker run --rm announcer:1
docker run --rm announcer:1 Old Fort
docker run --rm announcer:1 ls /
```

```text
docker.io/library/busybox:1.38
sha256:e674afb8f863d5c467072e23458350a373df30d3c702fac08ec2277359dda37a
Next stop: Railway Station
Next stop: Old Fort
Next stop: ls /
```

| You write | `ENTRYPOINT` | `CMD` | What runs |
|---|---|---|---|
| `docker run announcer:1` | stays | stays | `echo "Next stop:" "Railway Station"` |
| `docker run announcer:1 Old Fort` | stays | replaced | `echo "Next stop:" "Old" "Fort"` |
| `docker run announcer:1 ls /` | stays | replaced | `echo "Next stop:" "ls" "/"` |

Look at the third one. `ls /` did not run. It was read out, because the program is still `echo`. Then how do you look inside such an
image? With the option `--entrypoint`: it replaces the program, for this one run. Only the program's name stands there. Its arguments
stand behind the image's name, as always:

```bash run
docker run --rm --entrypoint ls announcer:1 -l /bin/echo
docker run --rm --entrypoint echo announcer:1; echo "(an empty line)"
docker inspect -f "{{json .Config.Entrypoint}} {{json .Config.Cmd}}" announcer:1
```

```text
-rwxr-xr-x  411 root     root       1041984 May 13  2026 /bin/echo

(an empty line)
["echo","Next stop:"] ["Railway Station"]
```

The second command shows that `--entrypoint` puts the image's `CMD` aside too: `echo` got no argument, so there is no Railway Station.

Both instructions belong in the exec form. An `ENTRYPOINT` in the shell form makes a shell process 1 again, and it takes no arguments at
all: with `ENTRYPOINT echo "Next stop:"`, this image says `Next stop:` and nothing more, whatever you write behind it.

When do you use which?

- **A server**, like Busboard's API or its feed worker: only `CMD`. It is always started in the same way, and
  `docker run -it --rm IMAGE sh` still gives you a shell for a look inside.
- **A tool**: `ENTRYPOINT`, with a sensible default in `CMD`. The image then behaves like the tool itself. In chapter 19 you run one
  like that.
- **A program that needs some preparation**: `ENTRYPOINT` is a script that prepares things and then starts whatever stands in `CMD`. The
  official Postgres image works like this. "Go deeper" shows the one line that matters in such a script.
:::

:::step{type=concept title="The feed worker, orphans and zombies" file="07-pid1-signals/feed/feed.py" line="23-28"}
Busboard's buses report their positions to a GPS provider, and the **feed worker** fetches them. Open
`07-pid1-signals/feed/feed.py`: every two seconds it starts a fetch, a small separate program (`fetch.py`), through a
shell, in the background:

```python
subprocess.run(["sh", "-c", "python fetch.py >> /tmp/pings.log 2>&1 &"])
```

The `&` starts the fetch in the background, and the shell exits at once without waiting for it. This is how the old
cron scripts of Varunpur City Bus worked, and it looks harmless. The worker's own `CMD` is already in the exec form,
and the worker even handles `SIGTERM` itself (lines 14 to 20), so it stops cleanly. Its problem is different, and
harder to see.

When a process ends, the kernel keeps a tiny record of it (its exit code) until its **parent** collects it with a call
named `wait`. A process that has ended but has not been collected is a **zombie**: it uses no CPU and almost no
memory, but it keeps its process number and its slot in the process table.

Here is the chain in the feed worker:

1. `feed.py` starts `sh`; `sh` starts `python fetch.py` in the background and exits.
2. The fetch has lost its parent: it is an **orphan**. Linux gives every orphan a new parent: **process 1** of its
   namespace, which in this container is `feed.py`.
3. The fetch finishes 0.2 seconds later. Its new parent, `feed.py`, has no idea it adopted anything, and never calls
   `wait` for it.
4. The fetch stays a zombie for as long as the container runs. One more every two seconds.

On a normal machine, process 1 is `init`, and one of init's oldest duties is exactly this: collecting the exit codes
of the orphans it adopts. Programs like `feed.py`, or uvicorn, or Node, were never written to be init.

The cure is to put a real (tiny) init in front: a program whose only jobs are to start your program, **pass signals
on to it**, and **reap every orphan** (collect its exit code, so that its record can go). Docker ships one: with the option
`--init`, `docker-init` (a build of **tini**) becomes process 1, and your command is its child. See it with a container that
does nothing but list its own processes, without and with the option:

```bash run
docker run --rm busybox:1.38 ps
docker run --rm --init busybox:1.38 ps
```

```text
PID   USER     TIME  COMMAND
    1 root      0:00 ps
PID   USER     TIME  COMMAND
    1 root      0:00 /sbin/docker-init -- ps
   74 root      0:00 ps
```
:::

:::step{type=try title="Find the zombies"}
Build the worker and run it without an init for 20 seconds:

```bash run
cd /workspace/07-pid1-signals
docker build -q -t busboard-feed:0.1 feed
docker rm -f feed-noinit
docker run -d --name feed-noinit busboard-feed:0.1; sleep 20
docker top feed-noinit -o pid,ppid,stat,cmd
```

```text
sha256:c3b8dba1d6b464c16fab1040a6b00689aed7d4ebe8ec4923c1290b53b6d38ac6
439ebb3b392856ec79225617f09663d926e5e0c8b59462a5932bac7f7642b5da
PID                 PPID                STAT                CMD
5404                5382                Ss                  python feed.py
```

Looks healthy: one process. But `docker top` asks the kernel for the list of the container's **cgroup**, and that list
leaves out every process that has ended: zombies are invisible here. Look from inside the container's process namespace
instead, with a busybox tool container that shares it (`--pid container:NAME`, the same trick as `--network container:`
in chapter 3):

```bash run
docker run --rm --pid container:feed-noinit busybox:1.38 ps -o pid,ppid,stat,args
```

```text
PID   PPID  STAT COMMAND
    1     0 S    python feed.py
   68     1 Z    [python]
   70     1 Z    [python]
   72     1 Z    [python]
   74     1 Z    [python]
   76     1 Z    [python]
   78     1 Z    [python]
   80     1 Z    [python]
   82     1 Z    [python]
   84     1 Z    [python]
   86     1 Z    [python]
   88     1 Z    [python]
   89     0 R    ps -o pid,ppid,stat,args
```

Eleven zombies (`STAT` **Z**), every one a finished fetch, every one with parent `1`. (A line `python fetch.py` with
`STAT` **S** is a fetch that is still at work.) In a day that is 43,200. The
kernel's process table is limited (and a container with a `--pids-limit` reaches its own limit much sooner, because zombies
count), and when it is full, nothing can start: not a fetch, not a shell to investigate. Stop it; the worker's own
`SIGTERM` handler works:

```bash run
time docker stop feed-noinit; docker logs feed-noinit | tail -2
```

```text
feed-noinit

real    0m2.434s
user    0m0.016s
sys     0m0.008s
got signal 15: finishing this batch, then stopping
feed stopped cleanly
```
:::

:::step{type=task task=no_zombies title="Your turn: an init for the feed worker" file="07-pid1-signals/run-feed.sh" line="1-3"}
In `07-pid1-signals/run-feed.sh`, write the commands that start the feed worker for good: the image `busboard-feed:0.1`,
in the background, as a container named `feed`, with Docker's own init process in front of it. As always, the script works
again and again. Then look after 20 seconds, as before:

```bash run
cd /workspace/07-pid1-signals
docker rm -f feed-noinit
bash run-feed.sh; sleep 20
docker run --rm --pid container:feed busybox:1.38 ps -o pid,ppid,stat,args
```

```text
feed-noinit
b1678d0a64de9951b0e466f332b4e5c8f758fc8e1b960ad55347dcf9bb38e56c
PID   PPID  STAT COMMAND
    1     0 S    /sbin/docker-init -- python feed.py
   67     1 S    python feed.py
   90     0 R    ps -o pid,ppid,stat,args
```

Process 1 is `docker-init`; the worker is its child; not one zombie. The init collected every orphaned fetch as it
finished. And `docker stop` still works, because the init passes `SIGTERM` on to the worker:

```bash run
time docker stop feed; docker logs feed | tail -2; docker start feed
```

```text
feed

real    0m0.981s
user    0m0.015s
sys     0m0.008s
got signal 15: finishing this batch, then stopping
feed stopped cleanly
feed
```

(The last command starts it again, for Check.)

The usual slip: **the option after the image name.** What stands behind the image replaces the image's `CMD`, so Docker
looks for a program called `--init`: `exec: "--init": executable file not found in $PATH`. Docker's own options go before
the image.

Press **Check**.
:::

:::step{type=history title="init, tini and --init"}
Process 1 has been called **init** since the first versions of Unix at Bell Labs in the early 1970s: the first
program the kernel starts, which starts everything else and adopts every orphan. Its descendants run every Linux
machine today: System V init from 1983, and systemd, written by Lennart Poettering and Kay Sievers and released in
2010.

Containers broke the old assumption that process 1 is always a real init. In 2015 a developer named Thomas Orozco
published **tini**, "a tiny but valid init for containers": a few hundred lines of C that pass signals on and reap
zombies, and nothing else. In January 2017, Docker 1.13 added `docker run --init`, which uses tini; the program you
saw as `/sbin/docker-init` is tini built into Docker. Compose has `init: true` (chapter 11), and Kubernetes solves
the same problem in its own way.

:::solved
**A tiny init in front of your program.** It costs almost nothing (tini is under a megabyte) and removes a whole
class of problems: ignored signals and piling zombies.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A container takes ten seconds to stop and exits with 137. Its Dockerfile has `CMD ["python", "worker.py"]`, the exec
form. What is the most likely cause?
:::
- [x] `worker.py` has no handler for `SIGTERM`
- [ ] The exec form is wrong here: a shell would pass the signal on
- [ ] The container reached its memory limit while it was stopping
:::explain
Exec form makes your program process 1, but process 1 only gets the signals it handles: the kernel does not apply the
default "terminate" to it. Python installs no `SIGTERM` handler by default. Either add one (as `feed.py` does) or run with
`--init`: then `docker-init` receives the signal and passes it on to the worker, which is no longer process 1 and so gets
the default "terminate".
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why did `docker top` show no zombies, while the busybox `ps` showed one for every finished fetch?
:::
- [ ] Zombies are hidden from the user who starts `docker top`
- [ ] The zombies belong to the busybox container, not to the feed worker
- [x] The list that `docker top` reads leaves out ended processes
:::explain
`docker top` asks the kernel which processes the container's cgroup has, and zombies are not on that list. `ps` in the
shared process namespace sees every process number that is still in use. Tools see what they look at. When something "cannot
be there" but the symptoms say it is, look from another angle: here, from inside the process namespace.
:::
:::

:::step{type=deep-dive title="Go deeper: start-up scripts, STOPSIGNAL and how long to wait"}
**Start-up scripts.** Many images run a shell script first (to wait for something, or set things up). It stands in `ENTRYPOINT`, and the
`CMD` comes in as its arguments, `"$@"`. The script's last line must be `exec "$@"`: with `exec`, the program replaces the shell as
process 1. Without it you are back to a shell that ignores signals. This is the last thing that the official Postgres image's script does.

**`STOPSIGNAL`.** A program that stops on a different signal (nginx finishes requests on `SIGQUIT`) declares it in its
Dockerfile, `STOPSIGNAL SIGQUIT`, and `docker stop` sends that instead.

**How long to wait.** Ten seconds is a default, not a rule. A worker that finishes a long batch may need
`--stop-timeout 60`; Kubernetes calls it `terminationGracePeriodSeconds` (30 by default).
:::

:::step{type=recap}
You can now:

- explain how `docker stop` works: `SIGTERM` to process 1, ten seconds, then `SIGKILL`; and read 0, 137 and 143;
- tell the shell form from the exec form, and see which program is process 1;
- explain why process 1 ignores signals it has no handler for;
- make a container stop cleanly in a fraction of a second;
- divide a command into `ENTRYPOINT` (the program) and `CMD` (its default arguments), and replace each of them for one run;
- explain orphans and zombies, find zombies that `docker top` cannot see, and remove them with `--init`;
- tell the story from Unix init to tini and `docker run --init` (Docker 1.13, 2017).

Next, chapter 8: configuration. Busboard reads its city, its database and its version from the environment and from
labels, and you learn what must never go in either.
:::
