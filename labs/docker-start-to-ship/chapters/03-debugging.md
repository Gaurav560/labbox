:::step{type=story title="Two boards are down"}
It is Monday morning at Varunpur City Bus. Two new arrivals boards went up over the weekend, at the railway station
and the bus stand, each running its own copy of Busboard in a container. Both screens are blank.

The person who set them up is on leave. You have the machine, the two containers (`board-broken-1` and
`board-broken-2`), and Docker's own tools. Nothing else.

This is most of real work with containers: not starting them, but finding out why one does not work. Today you learn
a routine that finds almost every problem in a few commands, and you fix both boards with it. The two faults planted
here are two of the most common in the world: a container that dies at once, and a container that runs perfectly
but cannot be reached.

:::mission
Diagnose both broken boards with `docker ps -a`, `docker logs`, `docker inspect` and `docker exec`, replace each with a
working container, and explain the second fault in one line.
:::
:::

:::step{type=try title="The scene" file="03-debugging/board.py" line="17-20"}
When you opened this chapter, its setup planted both boards (from the same `board.py` as chapter 0, copied into
`03-debugging/`). If they are ever missing (after a reset of your machine), plant them again; the script replaces both:

```bash run
bash /lab/setup/03-debugging.sh
```

```text
Planted board-broken-1 and board-broken-2.
```

**Step 1 of the routine: what exists, and in what state?** `docker ps` shows only running containers, so always
start with `-a`:

```bash run
docker ps -a --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
```

```text
NAMES            STATUS                       PORTS
board-broken-2   Up 2 seconds                 0.0.0.0:8082->8080/tcp, [::]:8082->8080/tcp
board-broken-1   Exited (127) 2 seconds ago   
```

Two different problems, visible in one line each. `board-broken-1` **exited** with code 127, two seconds after it
started. `board-broken-2` is **up**, with port 8082 published, and yet the board is blank. Take them one at a time.
:::

:::step{type=concept title="The routine"}
Almost every broken container gives itself away in four commands. Learn them in this order:

| Step | Command | Answers |
|---|---|---|
| 1 | `docker ps -a` | Does it exist? Is it running, restarting, or exited, and with which exit code? |
| 2 | `docker logs NAME` | What did the program itself print before it died (or while it runs)? |
| 3 | `docker inspect NAME` | What exactly was it started with: command, environment, mounts, ports, limits, state? |
| 4 | `docker exec NAME ...` | (only while it runs) What does the world look like from inside? |

And the exit codes you will meet most:

| Exit code | Usually means |
|---|---|
| 0 | the program finished normally (for a server, that it stopped on purpose, or that its command was wrong and did nothing) |
| 1 | the program raised an error (Python prints a traceback in the logs) |
| 126 | the command was found but could not be run (not executable) |
| 127 | **the command was not found** |
| 137 | killed with signal 9: `docker stop` after its timeout, or the out-of-memory killer (chapter 1) |
| 143 | ended by signal 15 (TERM): a polite stop that the program obeyed |

Codes above 128 are always 128 plus the number of the signal that ended the program.
:::

:::step{type=predict title="Guess first"}
:::question
`board-broken-1` exited with code 127. Before you look at its logs: what kind of problem do you expect?
:::
- [ ] It ran out of memory
- [x] The command it was told to run does not exist in the image
- [ ] Its port is already taken
:::explain
127 is the shell's "command not found". A typo in the command, a program the image does not have, or a script whose
path is wrong all give 127. The logs will show which.
:::
:::

:::step{type=try title="Board 1: read what it said"}
**Step 2: the logs.** A container's logs keep everything its program printed, even after it died:

```bash run
docker logs board-broken-1
```

```text
sh: 1: pyhton: not found
```

The shell could not find `pyhton`. **Step 3: inspect** confirms what the container was told to run:

```bash run
docker inspect -f "{{.State.Status}} exit={{.State.ExitCode}} cmd={{json .Config.Cmd}}" board-broken-1
```

```text
exited exit=127 cmd=["sh","-c","pyhton board.py"]
```

A typo: `pyhton` for `python`. The command of a container is fixed when it is created, so the fix is a new container
with the right command (same name, same port, same folder). Step 4, `exec`, was not possible here: you can only
`exec` into a running container.
:::

:::step{type=try title="Board 2: it runs, so why the silence?"}
`board-broken-2` is up, and its port is published. Ask it, from this machine, the way the screen does:

```bash run
curl -sS localhost:8082/health; echo "curl exit: $?"
```

```text
curl: (56) Recv failure: Connection reset by peer
curl exit: 56
```

"Connection reset": something accepted the connection at port 8082 and then dropped it. **The logs:**

```bash run
docker logs board-broken-2
```

```text
Busboard for Varunpur listening on 127.0.0.1:8080
```

No error at all. The program believes it is fine. **Step 4: look from inside.** `docker exec` runs Python inside the
container and asks the board on its own port:

```bash run
docker exec board-broken-2 python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/health').read())"
```

```text
b'ok'
```

It answers! From inside, everything works; from outside, nothing does. When you see that pattern, suspect the
**address the program listens on**.

Images like `python:3.15-slim` have no network tools, and you should not install tools into a running container. Instead,
start a throwaway tool container that **joins the broken container's network namespace** with
`--network container:NAME`: it sees exactly the network the board sees.

```bash run
docker run --rm --network container:board-broken-2 busybox:1.37 netstat -tln
```

```text
Active Internet connections (only servers)
Proto Recv-Q Send-Q Local Address           Foreign Address         State       
tcp        0      0 127.0.0.1:8080          0.0.0.0:*               LISTEN      
```

`netstat -tln` lists the TCP ports that something listens on. Port 8080, but only on **127.0.0.1**. Why, and why does
that matter? Inspect its environment:

```bash run
docker inspect -f "{{json .Config.Env}}" board-broken-2
```

```text
["BIND=127.0.0.1","PATH=/usr/local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","LANG=C.UTF-8","PYTHON_VERSION=3.15.3","PYTHON_SHA256=56662f9aa410e0477977b21dcda5f81884e5e0083c915e7259d2f4ccde4fb1a8"]
```

`BIND=127.0.0.1`, set with `-e` when the container was created, and `board.py` reads `BIND` (line 19) to choose its
address.
:::

:::step{type=concept title="Whose 127.0.0.1?"}
`127.0.0.1` ("localhost", the **loopback** address) means "this machine, talking to itself". The catch: every network
namespace has its own loopback. Inside a container, 127.0.0.1 is **the container itself**, not the machine around it.

A published port does not arrive on the container's loopback. Docker forwards traffic for port 8082 of this machine
to the container's own network card, `eth0`, at the container's address. Find that address (in Docker 29 it is under
`Networks`; older guides use `.NetworkSettings.IPAddress`, which no longer exists):

```bash run
docker inspect -f "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}" board-broken-2
curl -sS --max-time 3 http://10.250.0.2:8080/health; echo " (exit $?)"
```

```text
10.250.0.2
curl: (7) Failed to connect to 10.250.0.2 port 8080 after 0 ms: Couldn't connect to server
```

Nothing listens on 10.250.0.2, so the forwarded traffic finds no one. (Your address may differ; use the one
`inspect` printed.)

| The program listens on | Reachable from | Through a published port? |
|---|---|---|
| `127.0.0.1` | only inside the same container | no |
| `0.0.0.0` (every address it has) | inside, and anything that reaches the container's address | **yes** |

This is one of the most common container bugs in the world, because `127.0.0.1` is the safe default for programs on a
laptop (Flask, many Node servers and database tools start that way). In a container, a server must listen on
`0.0.0.0`; the published port, not the program, decides who outside may connect.
:::

:::step{type=history title="Why we call it a bug"}
Engineers called faults "bugs" long before computers: Thomas Edison wrote of the "bugs" in his inventions in the
1870s. But computing has a famous real one. On **9 September 1947**, the team running the Harvard Mark II, an
electromechanical computer full of relays (switches moved by magnets), found a moth trapped between the contacts of
relay number 70 in panel F. They taped it into the logbook with the note "First actual case of bug being found".

The Harvard Mark II's logbook for 9 September 1947, with the moth still taped to the page at 15:45.

:::photo{src="/lesson-images/docker/first-bug-1947.webp" alt="A page of a handwritten logbook on squared paper, with times down the left side and, in the middle, a dead moth taped to the page above the words First actual case of bug being found" credit="Courtesy of the Naval Surface Warfare Center, Dahlgren, VA., 1988" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AFirst_Computer_Bug%2C_1945.jpg"}
"Relay #70 Panel F (moth) in relay. First actual case of bug being found." The page is kept at the Smithsonian.
:::

:::solved
**A logbook, and a routine.** The Mark II team found their moth the way you find a broken container: check the state,
read the record, look inside. Grace Hopper, who worked on the Mark II, told the story for decades, and the word
"debugging" stuck.
:::
:::

:::step{type=task task=fix_entrypoint title="Your turn: fix board 1" file="03-debugging/fix1.sh" line="1-3"}
Replace `board-broken-1` with a working board. In `03-debugging/fix1.sh`, write two commands, then run
`bash fix1.sh`:

1. remove the broken container (`docker rm -f`, which works on stopped containers too);
2. run it again: the same name (`board-broken-1`), the same published port (`8081` to `8080`), the same folder
   mounted at `/app` (`/workspace/03-debugging`), the working folder `/app`, image `python:3.15-slim`, and the right
   command. You may drop the `sh -c` wrapper: `python board.py` is enough.

```bash run
cd /workspace/03-debugging && bash fix1.sh
sleep 1; curl -s localhost:8081/health; echo
```

```text
ok
```

The usual slips:

- **`docker run` before `docker rm`.** The name is still taken by the dead container, and Docker answers
  `Conflict. The container name "/board-broken-1" is already in use`.
- **`docker start board-broken-1`.** It starts the same broken container with the same broken command, and it dies
  again with 127. A container's command cannot be changed; make a new one.

Press **Check**.
:::

:::step{type=task task=fix_bind_address title="Your turn: fix board 2, and say why" file="03-debugging/fix2.sh" line="1-3"}
Replace `board-broken-2` with a board that can be reached on port 8082, in `03-debugging/fix2.sh`, the same way as
board 1: remove it, then run it again with the same name, port (8082), folder and image. `board.py` listens on
`0.0.0.0` when `BIND` is not set, so either leave `-e BIND=...` out, or set it to `0.0.0.0` (clearer for the next
person).

Then, in `03-debugging/cause.txt`, write one line: why could nothing reach the old one from outside?

```bash run
cd /workspace/03-debugging && bash fix2.sh
sleep 1; curl -s localhost:8082/health; echo
docker run --rm --network container:board-broken-2 busybox:1.37 netstat -tln | tail -1
```

```text
ok
tcp        0      0 0.0.0.0:8080            0.0.0.0:*               LISTEN      
```

Listening on `0.0.0.0` now, and reachable. Both boards are back.

The usual slip: **`-p 8082:127.0.0.1`** or other guesses at the port option. The problem was never the publishing;
it was the address inside. Change `BIND`, keep `-p 8082:8080`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A container shows `Exited (0)` a second after you start it, and its logs are empty. The image is a web server. What
is the most likely cause?
:::
- [ ] It ran out of memory
- [x] Its command did nothing long-running (for example a command that only printed a version, or a server started in the background inside the container), so it finished at once
- [ ] Its port is not published
:::explain
A container lives exactly as long as its main process. Exit code 0 means that process ended normally. A server
container needs a command that keeps running in the foreground; chapter 7 looks closely at the main process.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why use `docker run --network container:board-broken-2 busybox ...` instead of installing tools in the broken
container?
:::
- [ ] Installing tools is impossible in containers
- [x] The tool container shares the broken one's network namespace, so it sees exactly what the program sees, and the broken container stays untouched
- [ ] busybox is faster
:::explain
Containers should stay as they were built: what you change by hand inside one is lost when it is replaced, and makes
it differ from every other copy. Sharing a namespace gives you tools without changing the patient. The same works for
processes: `--pid container:NAME` lets a tool container see the other's processes.
:::
:::

:::step{type=deep-dive title="Go deeper: more tools for stubborn containers"}
**Events.** `docker events` streams what the engine does, as it happens: every container created, started, killed,
stopped, dying and restarting, with a time for each. When a container restarts on its own at night, `docker events
--since 1h --filter container=NAME` shows when and how often.

**A container that dies too fast to exec into.** Start a copy of it with a different command, so it stays up and you
can look around: `docker run --rm -it --entrypoint sh python:3.15-slim` (chapter 7 explains entrypoints). Or run the
original command by hand inside that shell and watch it fail.

**Files.** `docker cp NAME:/path/in/container ./here` copies a file out of a container, even a stopped one, which
helps when a program writes its error to a file instead of to its output. `docker diff` (chapter 2) shows what it
changed.

**Logs that are too long.** `docker logs --tail 50 NAME`, `--since 10m`, and `-f` to follow new lines as they come.
Chapter 16 makes logs structured and keeps them from filling the disk.

**Docker Desktop's `docker debug`** attaches a toolbox shell to any container, even one built from an image with no
shell at all. It needs a paid Docker subscription and Docker Desktop, so it is not on this machine; the
`--network container:` and `--pid container:` sidecars above do the same with plain Docker.
:::

:::step{type=recap}
You can now:

- run the debugging routine: `docker ps -a`, `docker logs`, `docker inspect`, `docker exec`;
- read exit codes: 0, 1, 126, 127, 137 and 143, and the 128 + signal rule;
- recognise "command not found" (127) and fix a container by replacing it;
- recognise "works inside, unreachable outside", and explain why a server in a container must listen on `0.0.0.0`;
- debug without changing the patient, with a tool container that shares its network namespace;
- find a container's address in Docker 29 (`.NetworkSettings.Networks`).

Next, chapter 4: data that survives. You will put Busboard's stops in Postgres, delete the container, and get them back.
:::
