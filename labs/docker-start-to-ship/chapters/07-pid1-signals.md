:::step{type=story title="Ten seconds, every time"}
You have seen it twice already. In chapter 0, `docker stop board-proto` took 10.16 seconds and the container ended
with exit code 137: killed. In chapter 5, uvicorn said `Started server process [67]`, not 1, and BuildKit warned about
`JSONArgsRecommended`.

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
A signal to a program is like a railway signal to a train driver: a message the driver must be watching for. A train whose driver ignores the signal keeps going until something stronger stops it, which is exactly what happens to a container that ignores `docker stop`.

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
- [ ] uvicorn
- [x] `/bin/sh`, which then starts uvicorn as its child
- [ ] Docker itself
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
docker build -q -t busboard-api:0.3 api >/dev/null
docker run -d --name api-shell busboard-api:0.3 >/dev/null; sleep 2
docker top api-shell -o pid,ppid,cmd
docker exec api-shell cat /proc/1/cmdline | tr "\0" " "; echo
```

```text
PID                 PPID                CMD
952                 930                 /bin/sh -c uvicorn app.main:app --host 0.0.0.0 --port 8080
1094                952                 /usr/local/bin/python3.15 /usr/local/bin/uvicorn app.main:app --host 0.0.0.0 --port 8080
/bin/sh -c uvicorn app.main:app --host 0.0.0.0 --port 8080 
```

Two processes: the shell (952 seen from outside, and process 1 inside, as `/proc/1/cmdline` shows) and uvicorn, its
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

real	0m10.130s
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

The fix is the **exec form**: write `CMD` as a JSON list of words.

```dockerfile
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
```

Docker then starts uvicorn directly, with no shell, so uvicorn is process 1. Uvicorn installs a handler for `SIGTERM`
and uses it to shut down gracefully: stop taking new requests, finish the ones in progress, exit with code 0.

| Form | Written as | Process 1 is | Hears `docker stop` |
|---|---|---|---|
| shell form | `CMD uvicorn app.main:app` | `/bin/sh` | no (10 s, then killed) |
| exec form | `CMD ["uvicorn", "app.main:app"]` | uvicorn | yes |

:::diagram{name="docker-stop"}
Why the shell form takes ten seconds to stop and ends with exit code 137.
:::

The same holds for `ENTRYPOINT` (the deep dive below explains how it differs from `CMD`). In the exec form, nothing
expands `$VARIABLES` (there is no shell to do it); the program must read its environment itself, as uvicorn and
FastAPI do.

This is what BuildKit's warning meant:

```bash run
docker build --check api 2>&1 | tail -9
```

```text
WARNING: JSONArgsRecommended - https://docs.docker.com/go/dockerfile/rule/json-args-recommended/
JSON arguments recommended for CMD to prevent unintended behavior related to OS signals
api/Dockerfile:9
--------------------
   7 |     EXPOSE 8080
   8 |     # TODO (task clean_stop): the exec form, so uvicorn itself is process 1 and hears docker stop.
   9 | >>> CMD uvicorn app.main:app --host 0.0.0.0 --port 8080
  10 |     
--------------------
```
:::

:::step{type=task task=clean_stop title="Your turn: a stop in a fraction of a second" file="07-pid1-signals/api/Dockerfile" line="8-9"}
In `07-pid1-signals/api/Dockerfile`, rewrite the `CMD` in the exec form and delete the TODO. Then confirm the check is
clean, and stop a container from the new image:

```bash run
cd /workspace/07-pid1-signals
docker build --check api 2>&1 | tail -1
docker rm -f api-shell >/dev/null
docker build -q -t busboard-api:0.3 api >/dev/null
docker run -d --name api-exec busboard-api:0.3 >/dev/null; sleep 2
docker top api-exec -o pid,ppid,cmd
time docker stop api-exec; docker inspect -f "exit={{.State.ExitCode}}" api-exec; docker logs api-exec 2>&1 | tail -4
```

```text
Check complete, no warnings found.
PID                 PPID                CMD
1708                1685                /usr/local/bin/python3.15 /usr/local/bin/uvicorn app.main:app --host 0.0.0.0 --port 8080
api-exec

real	0m0.323s
exit=0
INFO:     Shutting down
INFO:     Waiting for application shutdown.
INFO:     Application shutdown complete.
INFO:     Finished server process [1]
```

One process, uvicorn, which is process 1 (`Finished server process [1]`). It heard `SIGTERM`, shut down in order, and
exited with 0, in **0.32 seconds** instead of 10.13.

The usual slips:

- **Single quotes.** `CMD ['uvicorn', ...]` is not JSON (JSON needs double quotes), so Docker treats the whole line as
  shell form again, and the warning stays.
- **One string with spaces.** `CMD ["uvicorn app.main:app --host 0.0.0.0"]` asks Docker to run a program whose name is
  that whole sentence. Each word is its own string.

Press **Check**.
:::

:::step{type=story title="The feed worker"}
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
:::

:::step{type=concept title="Orphans and zombies" file="07-pid1-signals/feed/feed.py" line="23-28"}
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
on to it**, and **reap every orphan**. Docker ships one: `docker run --init` makes `docker-init` (a build of **tini**)
process 1, with your command as its child.
:::

:::step{type=try title="Find the zombies"}
Build the worker and run it without an init for 21 seconds:

```bash run
cd /workspace/07-pid1-signals
docker build -q -t busboard-feed:0.1 feed >/dev/null
docker run -d --name feed-noinit busboard-feed:0.1 >/dev/null; sleep 21
docker top feed-noinit -o pid,ppid,stat,cmd
```

```text
PID                 PPID                STAT                CMD
3233                3210                Ss                  python feed.py
```

Looks healthy: one process. But `docker top` lists the processes in the container's **cgroup**, and with cgroup v2 a
process that has ended leaves its cgroup: zombies are invisible here. Look from inside the container's process
namespace instead, with a busybox tool container that shares it (`--pid container:NAME`, the same trick as
`--network container:` in chapter 3):

```bash run
docker run --rm --pid container:feed-noinit busybox:1.37 ps -o pid,ppid,stat,args
```

```text
PID   PPID  STAT COMMAND
    1     0 S    python feed.py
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
   90     1 Z    [python]
   92     1 Z    [python]
   94     1 Z    [python]
   95     0 R    ps -o pid,ppid,stat,args
```

Thirteen zombies (`STAT` **Z**), every one a finished fetch, every one with parent `1`. In a day that is 43,200. The
kernel's process table is limited (and this container's `--pids-limit`, if it had one, would be reached much sooner),
and when it is full, nothing can start: not a fetch, not a shell to investigate. Stop it; the worker's own
`SIGTERM` handler works:

```bash run
time docker stop feed-noinit; docker logs feed-noinit | tail -2
```

```text
feed-noinit

real	0m0.961s
got signal 15: finishing this batch, then stopping
feed stopped cleanly
```
:::

:::step{type=task task=no_zombies title="Your turn: an init for the feed worker" file="07-pid1-signals/run-feed.sh" line="1-3"}
In `07-pid1-signals/run-feed.sh`, replace the TODO lines with: remove any old `feed` container, then run
`busboard-feed:0.1` in the background, named `feed`, with Docker's init process. Then look again after 21 seconds:

```bash run
cd /workspace/07-pid1-signals
docker rm -f feed-noinit >/dev/null 2>&1
bash run-feed.sh >/dev/null; sleep 21
docker run --rm --pid container:feed busybox:1.37 ps -o pid,ppid,stat,args
```

```text
PID   PPID  STAT COMMAND
    1     0 S    /sbin/docker-init -- python feed.py
   73     1 S    python feed.py
   96     0 R    ps -o pid,ppid,stat,args
```

Process 1 is `docker-init`; the worker is its child; not one zombie. The init collected every orphaned fetch as it
finished. And `docker stop` still works, because the init passes `SIGTERM` on to the worker:

```bash run
time docker stop feed; docker logs feed | tail -2; docker start feed >/dev/null
```

```text
feed

real	0m0.948s
got signal 15: finishing this batch, then stopping
feed stopped cleanly
```

(The last command starts it again, for Check.)

The usual slip: **`--init` after the image name.** It becomes an argument to the worker's command and the container
fails. Docker options go before the image.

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
- [ ] The exec form is wrong; use the shell form
- [x] `worker.py` is process 1 and has no handler for `SIGTERM`, so the kernel does not apply the default "terminate"
- [ ] The container ran out of memory
:::explain
Exec form makes your program process 1, but process 1 still only gets signals it handles. Python installs no
`SIGTERM` handler by default. Either add one (as `feed.py` does) or run with `--init`, whose `docker-init` receives
the signal and passes it on to the worker, which is no longer process 1 and so gets the default "terminate".
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why did `docker top` show no zombies, while the busybox `ps` showed thirteen?
:::
- [ ] busybox invents them
- [x] `docker top` lists the container's cgroup, and with cgroup v2 a process that has ended has already left its cgroup; `ps` in the shared process namespace sees every process number in use
- [ ] Zombies are hidden from root
:::explain
Tools see what they look at. When something "cannot be there" but the symptoms say it is, look from another angle:
here, from inside the process namespace.
:::
:::

:::step{type=deep-dive title="Go deeper: ENTRYPOINT, STOPSIGNAL and exec in scripts"}
**`ENTRYPOINT` and `CMD`.** `ENTRYPOINT` is the program; `CMD` is its default arguments. With
`ENTRYPOINT ["uvicorn"]` and `CMD ["app.main:app", "--port", "8080"]`, `docker run IMAGE --port 9000` replaces only
the `CMD` part. Images of command-line tools use this so the image behaves like the tool. Both should be in the exec
form.

**Start-up scripts.** Many images run a shell script first (to wait for something, or set things up). The script's
last line must be `exec your-program`, so the program replaces the shell as process 1; otherwise you are back to a
shell that ignores signals. The official Postgres image's script ends that way.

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
- explain orphans and zombies, find zombies that `docker top` cannot see, and remove them with `--init`;
- tell the story from Unix init to tini and `docker run --init` (Docker 1.13, 2017).

Next, chapter 8: configuration. Busboard reads its city, its database and its version from the environment and from
labels, and you learn what must never go in either.
:::
