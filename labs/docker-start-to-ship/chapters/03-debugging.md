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
This script puts both boards on your machine, with their faults. They run the same `board.py` as chapter 0, copied into
`03-debugging/`. Run it now, and again whenever you want the two faults back: it removes both boards first. (After a break you
need not: the machine brings both boards back by itself, and one you have fixed stays fixed.)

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
board-broken-2   Up 3 seconds                 0.0.0.0:8082->8080/tcp, [::]:8082->8080/tcp
board-broken-1   Exited (127) 4 seconds ago
```

Two different problems, visible in one line each. (Containers of the earlier chapters may be in your list too. Only these
two count today.) `board-broken-1` **exited** four seconds ago, with code 127: it ended almost as soon as it had started.
`board-broken-2` is **up**, with port 8082 published, and yet the board is blank. Take them one at a time.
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
| 2 | the program started, but could not use what it was given: `python board.py` where there is no `board.py`, for example |
| 126 | the command was found but could not be run (not executable) |
| 127 | **the command was not found** |
| 137 | killed with signal 9: by `docker stop` after its timeout, by `docker kill`, or by the out-of-memory killer (chapter 1) |
| 143 | ended by signal 15 (TERM): a polite stop that the program obeyed |

Codes above 128 are always 128 plus the number of the signal that ended the program.
:::

:::step{type=predict title="Guess first"}
:::question
`board-broken-1` exited with code 127. Before you look at its logs: what kind of problem do you expect?
:::
- [ ] It used more memory than it was allowed, and was killed
- [ ] The port it wants on this machine is already taken
- [x] The command it was told to run was not found
:::explain
127 is the shell's "command not found". A typo in the command, a program the image does not have, or a start script that
is not where the command says all give 127. The logs will show which.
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

"Connection reset": something accepted the connection at port 8082 and then dropped it. (Or you see `curl: (52) Empty reply
from server`. It means the same, and which of the two comes is chance: run the line a few times.) **The logs:**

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
docker run --rm --network container:board-broken-2 busybox:1.38 netstat -tln
```

```text
Active Internet connections (only servers)
Proto Recv-Q Send-Q Local Address           Foreign Address         State
tcp        0      0 127.0.0.1:8080          0.0.0.0:*               LISTEN      
```

`netstat -tln` lists the TCP ports that something listens on. Port 8080, but only on **127.0.0.1**. Why, and why does
that matter? Inspect its environment:

```bash run
docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" board-broken-2
```

```text
BIND=127.0.0.1
HTTP_PROXY=http://10.88.92.114:8888
http_proxy=http://10.88.92.114:8888
HTTPS_PROXY=http://10.88.92.114:8888
https_proxy=http://10.88.92.114:8888
NO_PROXY=localhost,127.0.0.1,mirror
no_proxy=localhost,127.0.0.1,mirror
PATH=/usr/local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
LANG=C.UTF-8
PYTHON_VERSION=3.15.3
PYTHON_SHA256=56662f9aa410e0477977b21dcda5f81884e5e0083c915e7259d2f4ccde4fb1a8
```

(`{{range ...}}{{println .}}{{end}}` prints one setting per line.) Read it from the bottom: the last four lines come
from the image. The six `proxy` lines come from this lab machine: it has no open internet and downloads packages through
a helper called a proxy, so its Docker tells every container where that helper is. A Docker on your laptop does not add
them. Ignore them here, and wherever else you see them in this course.

One line is left, and it is the interesting one: `BIND=127.0.0.1`. (Here it stands at the top. Yours may stand between the
proxy lines, because Docker writes these seven in another order each time.) Whoever started this board set it with `-e`, and
`board.py` reads `BIND` (line 19) to choose its address.
:::

:::step{type=concept title="Whose 127.0.0.1?"}
`127.0.0.1` ("localhost", the **loopback** address) means "this machine, talking to itself". The catch: every network
namespace has its own loopback. Inside a container, 127.0.0.1 is **the container itself**, not the machine around it.

A published port does not arrive on the container's loopback. Docker forwards traffic for port 8082 of this machine
to the container's own network card, `eth0`, at the container's address. Find that address (in Docker 29 it is under
`Networks`; older guides use `.NetworkSettings.IPAddress`, which no longer exists):

```bash run
ip=$(docker inspect -f "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}" board-broken-2); echo $ip
curl --noproxy "*" -sS http://$ip:8080/health; echo "curl exit: $?"
```

```text
10.250.0.2
curl: (7) Failed to connect to 10.250.0.2 port 8080 after 0 ms: Couldn't connect to server
curl exit: 7
```

(`--noproxy "*"` makes `curl` go to that address directly. Without it, `curl` would ask the machine's download proxy to
fetch the page, and the proxy refuses addresses it does not know.)

Nothing listens on port 8080 of that address, so the traffic Docker forwards there finds no one.

| The program listens on | Reachable from | Through a published port? |
|---|---|---|
| `127.0.0.1` | only inside the same container | no |
| `0.0.0.0` (every address it has) | inside, and anything that reaches the container's address | **yes** |

This is one of the most common container bugs in the world, because `127.0.0.1` is the safe default for programs on a
laptop (Flask, Vite and Postgres all start that way). In a container, a server must listen on
`0.0.0.0`; the published port, not the program, decides who outside may connect.
:::

:::step{type=try title="A shell inside the container"}
Every `docker exec` so far sent one command into the container and came back with its output. When you do not know yet what to look for,
that is slow work. Then open a **shell** in there, and look around as on any Linux machine.

That takes two options, nearly always written together as `-it`: `-i` sends what you type to the program in the container, and `-t`
gives that program a terminal, so that it shows a prompt. The Run button cannot type for you. So this time click into the terminal and
type the first line yourself, and then the others, one by one, at the new prompt:

```bash
docker exec -it board-broken-2 bash
```

```text
root@f4aa6ab165c7:/app# whoami
root
root@f4aa6ab165c7:/app# ls
board.py  cause.txt  fix1.sh  fix2.sh  routes.json
root@f4aa6ab165c7:/app# env | grep BIND
BIND=127.0.0.1
root@f4aa6ab165c7:/app# touch /tmp/i-was-here
root@f4aa6ab165c7:/app# exit
exit
```

The prompt says where you are: you are `root`, on a machine that has the container's id as its name, in the folder `/app`. `exit` (or
Ctrl + D) ends the shell and brings you back to your own prompt.

Here is the same visit as one command, for the Run button. The second line looks for the file that the visit has left behind:

```bash run
docker exec board-broken-2 sh -c "whoami; ls; env | grep BIND; touch /tmp/i-was-here"
echo "left behind: $(docker exec board-broken-2 ls /tmp)"
docker ps --filter name=board-broken-2 --format "{{.Names}}: {{.Status}}"
```

```text
root
board.py
cause.txt
fix1.sh
fix2.sh
routes.json
BIND=127.0.0.1
left behind: i-was-here
board-broken-2: Up 9 seconds
```

The board did not notice you. Your shell was one more process in the container, not its process 1, so `exit` ended only the shell. And
the file is still there. It stays as long as this container exists. In a few minutes you replace the board with a new container, and
then the file is gone. That is why you look around in there and repair nothing: a change by hand stands in no script, and the next
container does not have it.

The other way in is a **new** container whose program is the shell itself. That is how you try out an image. Type this one too:

```bash
docker run -it --rm python:3.15-slim bash
```

```text
root@43beb613e533:/# python --version
Python 3.15.3
root@43beb613e533:/# which curl
root@43beb613e533:/# touch /tmp/i-was-here
root@43beb613e533:/# exit
exit
```

(`which curl` prints nothing: there is no `curl` in this image.) This time `exit` ended the whole container, because the shell was its
process 1, and `--rm` took it away. The next container from that image is new again, without your file:

```bash run
docker run --rm python:3.15-slim bash -c "python --version; touch /tmp/i-was-here; ls /tmp"
echo "in the next one: $(docker run --rm python:3.15-slim ls /tmp)"
```

```text
Python 3.15.3
i-was-here
in the next one:
```

| | `docker exec -it NAME bash` | `docker run -it --rm IMAGE bash` |
|---|---|---|
| The shell runs | in a container that runs already, as one more process | in a new container, as its process 1 |
| After `exit` | the container runs on, with everything you changed in it | the container is gone, with everything you changed in it |
| Good for | seeing what a running program sees | trying out an image |

Small images have no `bash`. Docker then says `exec: "bash": executable file not found in $PATH`, and you take `sh`. (Some images have no
shell at all. Chapter 9 comes to them.) And one command only looks similar: `docker attach NAME` opens no shell. It connects your terminal
to process 1 itself, and there your Ctrl + C can stop the program. To read what a program prints, `docker logs -f NAME` is the safe way.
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
Replace `board-broken-1` with a working board. Write the commands in `03-debugging/fix1.sh`, so that whoever is on call
next time can run the script again.

The new container keeps everything that was right about the old one: the name `board-broken-1`, port 8081 of this
machine leading to its port 8080, the folder `/workspace/03-debugging` at `/app`, the working folder `/app` and the image
`python:3.15-slim`. Only the command changes. (It does not need the `sh -c` around it.)

Then run the script and ask the board:

```bash run
cd /workspace/03-debugging && bash fix1.sh
curl -s --retry 5 --retry-all-errors localhost:8081/health; echo
```

```text
board-broken-1
a9baed61b9443fba883d5f9c6055cacb53742314f7bc775c7639a68fa650ec06
ok
```

The first line is the old container's name, from its removal; the second is the new container's id.

The usual slips:

- **The old container is still there.** A dead container keeps its name, and Docker answers
  `Conflict. The container name "/board-broken-1" is already in use`. The script removes it first.
- **`docker start board-broken-1`.** It starts the same broken container with the same broken command, and it dies
  again with 127. A container's command cannot be changed; make a new one.

Press **Check**.
:::

:::step{type=task task=fix_bind_address title="Your turn: fix board 2, and say why" file="03-debugging/fix2.sh" line="1-3"}
Replace `board-broken-2` with a board that answers on port 8082 of this machine. Write the commands in
`03-debugging/fix2.sh`, as you did for board 1: same name, same folder and image, port 8082 this time.

What has to change is the address `board.py` listens on. Read line 19 of `board.py`: where does the address come from,
and what is it when nobody sets it? There are two good ways to fix this. One is to say nothing; the other writes
the right address down, which is clearer for the next person.

Then write one line in `03-debugging/cause.txt`: on which address did the old board listen, and why could nothing reach it
from outside?

```bash run
cd /workspace/03-debugging && bash fix2.sh
curl -s --retry 5 --retry-all-errors localhost:8082/health; echo
docker run --rm --network container:board-broken-2 busybox:1.38 netstat -tln
```

```text
board-broken-2
bca2171cff74cc71eb215e61803d42c092cc7b8ec8b36614320235ac693c16c2
ok
Active Internet connections (only servers)
Proto Recv-Q Send-Q Local Address           Foreign Address         State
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
- [x] Its command finished at once: it did not start a server that keeps running
- [ ] It ran out of memory, and Docker stopped it before it could print anything
- [ ] Its port is not published, so Docker stopped a server that nobody can reach
:::explain
A container lives exactly as long as its main process. Exit code 0 means that process ended normally: for example, the
command only printed a version, or it started the server in the background and then had nothing left to do. A server
container needs a command that keeps running in the foreground; chapter 7 looks closely at the main process. Running
out of memory gives 137, and Docker never stops a container because of its ports.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why use `docker run --network container:board-broken-2 busybox ...` instead of installing tools in the broken
container?
:::
- [ ] Nothing can be installed in a container once it has been started
- [x] It sees the same network, and the broken container stays as it is
- [ ] The tools of busybox are newer than the ones in the broken container's image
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

**A container that never starts.** Board 1's typo was inside a `sh -c "..."`: the shell started, and then did not find the
program. Without that shell, Docker itself has to find the program, and cannot even start the container:

```bash run
docker rm -f typo
docker run -d --name typo python:3.15-slim pyhton board.py; echo "docker run exit: $?"
docker ps -a --filter name=typo --format "{{.Names}}: {{.Status}}"
docker rm typo
```

```text
1b6009af06a3c5875b5c4e699af4f6e1b6d5fb2dae1f930cee5b38cf1319ed93
docker: Error response from daemon: failed to create task for container: failed to create shim task: OCI runtime create failed: runc create failed: unable to start container process: error during container init: exec: "pyhton": executable file not found in $PATH

Run 'docker run --help' for more information
docker run exit: 127
typo: Created
typo
```

Read such a long error from its end: `exec: "pyhton": executable file not found in $PATH`. The same mistake, the same 127,
but the status is `Created` and `docker logs` stays empty, because no program ever ran.

**A container that dies too fast to exec into.** Start a copy of it with a different command, so it stays up and you
can look around: `docker run --rm -it --entrypoint sh python:3.15-slim` (chapter 7 explains entrypoints). Or run the
original command by hand inside that shell and watch it fail.

**Files.** `docker cp NAME:/path/in/container ./here` copies a file out of a container, even a stopped one, which
helps when a program writes its error to a file instead of to its output. `docker diff` (chapter 2) shows what it
changed.

**Logs that are too long.** `docker logs --tail 50 NAME`, `--since 10m`, and `-f` to follow new lines as they come.
Chapter 16 makes logs structured and keeps them from filling the disk.

**Docker Desktop's `docker debug`** attaches a toolbox shell to any container, even one built from an image with no
shell at all. It once needed a paid subscription; since Docker Desktop 4.50 (November 2025) it is free for everybody. It
still comes with Docker Desktop only, so it is not on this machine; the `--network container:` and `--pid container:`
helpers above do much the same with plain Docker.
:::

:::step{type=recap}
You can now:

- run the debugging routine: `docker ps -a`, `docker logs`, `docker inspect`, `docker exec`;
- open a shell in a running container (`docker exec -it`) or in a new one (`docker run -it --rm`), and say what is left after `exit`;
- read exit codes: 0, 1, 2, 126, 127, 137 and 143, and the 128 + signal rule;
- recognise "command not found" (127) and fix a container by replacing it;
- recognise "works inside, unreachable outside", and explain why a server in a container must listen on `0.0.0.0`;
- debug without changing the patient, with a tool container that shares its network namespace;
- find a container's address in Docker 29 (`.NetworkSettings.Networks`).

Next, chapter 4: data that survives. You will put Busboard's stops in Postgres, delete the container, and get them back.
:::
