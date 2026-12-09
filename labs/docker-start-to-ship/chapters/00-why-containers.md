:::step{type=story title="It works on my machine"}
Every software team has heard this sentence, usually late in the evening: "But it works on my machine."

A program never runs alone. It needs the right version of its language (Python 3.15, not 3.12), the right libraries
(at the right versions), some files in the right folders, some settings, and an operating system that has all the
small pieces those libraries expect. Your laptop has one mix of all that. The test server has another. The production
server has a third. Each time the program moves, something is different, and something breaks.

In this course you will see how the software world solved that problem, the way you will meet it at work: with
**containers**, and with **Docker**, the tool that made them easy.

You will do it with one running project. **Busboard** is the live arrivals board of Varunpur City Bus, a fictional
city's bus service with six routes. At every bus stop people ask one question: when is the next bus? Busboard answers
it on a screen. Today Busboard is one small Python file. By the last chapter it is five programs (a web front, an API,
a worker that tracks the buses, Postgres and Redis), each in its own container, built small, locked down, scanned for
known security holes, and shipped as release 1.0.

:::mission
Run your first containers, then run the Busboard prototype in a container, look at it in the Preview tab, and change
it while it runs.
:::
:::

:::step{type=concept title="What this machine is"}
Everything in this course happens on the machine behind your terminal. It is a real Linux machine, and it runs its
own **Docker Engine**: the program that builds and runs containers. Nothing here is a simulation, and nothing you
break here can hurt anything else, so break things freely.

Two words before we start:

| Word | Means |
|---|---|
| **image** | a packed, read-only bundle of files: a program plus everything it needs to run (its language, its libraries, its settings). Think of it as the recipe and all the ingredients, sealed in one box. |
| **container** | a running program started from an image. It sees the image's files as its whole world. You can start many containers from one image, just as you can start a program many times. |

The `docker` command in your terminal is only a **client**. It sends each request to the Docker Engine (a background
program, also called the **daemon**, `dockerd`), and the engine does the work. Ask both for their version:

```bash run
docker version --format "Client {{.Client.Version}}, Engine {{.Server.Version}}"
```

```text
Client 29.10.1, Engine 29.10.1
```

Docker Engine 29 is the current version (its first release, 29.0, came out on 10 November 2025). Everything in this
course works the same on a laptop with Docker installed, and on any Linux server.
:::

:::step{type=predict title="Guess first"}
:::question
You are about to run `docker run hello-world`. There is no image called `hello-world` on this machine yet. What will
Docker do?
:::
- [ ] Stop with an error: the image does not exist
- [x] Download the image from a registry, then start a container from it
- [ ] Ask you where to find the image
:::explain
When an image is missing, `docker run` downloads ("pulls") it from **Docker Hub**, the public registry of images,
then runs it. You will see every step in the next part.
:::
:::

:::step{type=try title="Your first container"}
Run it:

```bash run
docker run hello-world
```

```text
Unable to find image 'hello-world:latest' locally
latest: Pulling from library/hello-world
4f55086f7dd0: Pull complete
Digest: sha256:d773b3043ff195081ca084bcc8fa6864d64eb87ae53025ef26286eb397ef89f9
Status: Downloaded newer image for hello-world:latest

Hello from Docker!
This message shows that your installation appears to be working correctly.

To generate this message, Docker took the following steps:
 1. The Docker client contacted the Docker daemon.
 2. The Docker daemon pulled the "hello-world" image from the Docker Hub.
    (amd64)
 3. The Docker daemon created a new container from that image which runs the
    executable that produces the output you are currently reading.
 4. The Docker daemon streamed that output to the Docker client, which sent it
    to your terminal.
...
```

The output explains itself, and it is worth reading line by line, because these four steps happen on every
`docker run` you will ever type:

1. **`Unable to find image 'hello-world:latest' locally`.** You asked for `hello-world`. Docker added a **tag**,
   `latest`, because you gave none: an image name is `name:tag`, and `latest` is just the default tag.
2. **`Pulling from library/hello-world`.** `library/` is where Docker Hub keeps its official images. The image comes
   in **layers** (here one, `4f55086f7dd0`); chapter 2 opens them up.
3. **`Digest: sha256:d773...`** is the image's fingerprint: a hash of its exact contents. A tag can later point to a
   newer image; a digest always means these exact bytes.
4. **`Hello from Docker!`** is printed by the program inside the container. When the program ended, the container
   stopped.

:::diagram{name="docker-run"}
The same steps, in order, behind every docker run.
:::

The download came from Docker Hub through this machine's shared image cache, so the next learner who asks for
`hello-world` gets it at once. Chapter 20 shows how that cache works.
:::

:::step{type=try title="The second time is different" file="00-why-containers/board.py" line="1-8"}
Now a container that runs Python. Time it with `time`:

```bash run
time docker run --rm python:3.15-slim python -c "print('hello from a container')"
```

```text
Unable to find image 'python:3.15-slim' locally
3.15-slim: Pulling from library/python
40748add9f4f: Pull complete
63a24e37032a: Pull complete
15bd0a17d3ab: Pull complete
0d036bf243e7: Pull complete
Digest: sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381
Status: Downloaded newer image for python:3.15-slim
hello from a container

real	0m8.009s
```

Eight seconds, almost all of it downloading four layers. `python:3.15-slim` is the official Python image, tag
`3.15-slim`: Python 3.15 on a small Debian Linux. `--rm` removes the container when it ends, so stopped containers do
not pile up. Run the same command again:

```bash run
time docker run --rm python:3.15-slim python -c "print('hello from a container')"
```

```text
hello from a container

real	0m0.359s
```

**A third of a second.** The image is on the machine now, and starting a container from it takes about as long as
starting the program itself. This is the first surprise of Docker: a container is not a small computer that has to
boot. It is a program, started with its own view of the files. The next chapter shows exactly how.

Now compare two Pythons:

```bash run
python3 --version
```

```text
Python 3.12.3
```

This machine has Python 3.12. The container ran Python 3.15, which was never installed here. It came inside the
image. That is the answer to "works on my machine": the program and everything it needs travel together, and the
machine only needs Docker.
:::

:::step{type=concept title="Containers and virtual machines"}
Before containers, the usual way to give each program its own clean world was a **virtual machine** (VM): a whole
computer imitated in software, with its own operating system that has to start up, its own memory and its own disk.
VMs are strong walls, and clouds still run on them, but each one carries a complete operating system.

A container takes a different path. All containers on a machine share that machine's Linux **kernel** (the core of the
operating system, which runs every program). The kernel simply shows each container its own files, its own list of
processes and its own network, and limits how much memory and CPU it may use.

| | Virtual machine | Container |
|---|---|---|
| What starts | a whole operating system, then your program | only your program |
| Start time | tens of seconds to minutes | well under a second once the image is here |
| Size on disk | gigabytes (a full OS) | megabytes (only what the program needs) |
| Its own kernel | yes | no, it shares the machine's |
| How strong the wall is | very strong | strong, but one kernel is shared (chapter 17) |

Researchers at IBM measured this in 2014: in their tests containers started in less than one second, while virtual
machines took 11 seconds, and containers ran as fast as programs without any wall in almost every test. In February
2026 a study of Docker 28 found the whole `docker run` of a small image took about 0.56 seconds on a cloud machine,
and that creating the container's isolation itself took only 7.9 milliseconds of it.

That is why a team can run dozens of containers on one laptop, and why companies pack many containers onto each
server. The two are not rivals: in clouds, containers usually run inside virtual machines.

The name comes from shipping, as the next step tells. A port stacks thousands of identical steel boxes, each holding
something different, and one ship carries them all: in the same way, one machine runs many containers, each with
different contents, on one shared kernel.

:::photo{src="/lesson-images/docker/container-stacks.webp" alt="White refrigerated shipping containers stacked five and six high on a quay at the water's edge, all the same size and shape" credit="AgainErick" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3AShipping_container_stacks_-_Port_of_Rotterdam_-_2017_-_5.jpg"}
Stacked containers at the Port of Rotterdam, 2017: one shape for every load.
:::
:::

:::step{type=history title="Before containers: ships loaded by hand"}
:::before{title="Loading a ship by hand"}
Before the 1950s, a cargo ship was loaded one sack, barrel and crate at a time. Dock workers (in English, also called
**dockers** or longshoremen) carried every piece from a truck or train into the ship, and out again at the other end.
A ship could spend more time in port being loaded than at sea, and cargo was often lost or stolen on the way.
:::

Dock workers in Seattle around 1920, moving sacks of cargo from a warehouse into a railway wagon, two hand trucks at a
time. Every piece of cargo in the world was moved like this.

:::photo{src="/lesson-images/docker/longshoremen.webp" alt="Six men in hats and work clothes on a wooden platform beside a railway wagon, pushing two hand trucks stacked high with cloth sacks, more sacks piled behind them" credit="Unknown author, Museum of History and Industry (MOHAI)" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ALongshoremen_loading_cargo_into_railroad_car%2C_Seattle%2C_ca_1920_%28MOHAI_3340%29.jpg"}
Longshoremen loading cargo into a railway wagon, Seattle, around 1920.
:::

In 1956 **Malcom McLean**, an American trucking businessman, tried something else: put the cargo in a standard steel
box once, at the factory, and move the box, never the cargo. On 26 April 1956 his ship, the Ideal X, sailed from
Newark to Houston carrying 58 such boxes. Cranes lifted the whole box between truck and ship. In Marc Levinson's
history of the container, *The Box*, loading loose cargo then cost about 5.86 dollars a ton; loading the Ideal X cost
about 16 cents a ton.

Malcom McLean above rows of his company's containers at the port of Newark and Elizabeth, New Jersey: every box the
same shape, so every crane, ship, train and truck in the world can carry any of them.

:::photo{src="/lesson-images/docker/mclean.webp" alt="An older man in a hat and coat smiling at the camera from a railing, above long rows of identical shipping containers and a huge crane at a port" credit="Maersk Line" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3AMalcolm_McLean_at_railing%2C_Port_Newark%2C_1957_%287312751706%29.jpg"}
Malcom McLean at the port of Newark and Elizabeth, New Jersey.
:::

:::solved
**One standard box.** The port does not need to know what is inside. Software containers copied the idea, and the
name: pack the program and everything it needs once, into one standard image, and every machine with Docker can run
it without knowing what is inside.
:::

Docker's name means a dock worker, and its logo is a whale carrying containers.
:::

:::step{type=history title="The story of Docker"}
The software idea took decades of small steps inside operating systems:

- **1979.** Unix gets `chroot`: start a program with a different folder as its "root", so it sees only the files
  under it. The first small wall.
- **2000.** FreeBSD **jails**: a chroot that also has its own users and network address.
- **2002 to 2013.** Linux grows **namespaces** one by one (files 2002, processes 2008, network 2009, users 2013):
  each gives a program its own private view of one kind of thing.
- **2006 to 2008.** Two Google engineers, Paul Menage and Rohit Seth, write what became **control groups** (cgroups),
  merged into Linux in January 2008: limits on how much memory and CPU a group of processes may use.
- **2008.** **LXC** (Linux Containers) puts namespaces and cgroups together into containers you can start by hand.

All the parts existed, but using them took expert knowledge, and there was no easy way to pack a program and its
files and send them somewhere else. **Solomon Hykes** and his team at dotCloud, a small hosting company founded in
Paris, built Docker inside the company to run their customers' programs. In March 2013 he showed it in a five-minute
lightning talk at the PyCon conference in California, "The future of Linux Containers", and Docker was released as
open source the same month. The company renamed itself Docker, Inc. that October.

Solomon Hykes, who created Docker, a year and a half later, when Docker was used by companies around the world.

:::photo{src="/lesson-images/docker/solomon-hykes.webp" alt="Solomon Hykes, a bearded man in a dark polo-neck jumper, sitting in a white armchair on a stage and raising one hand as he speaks" credit="TechCrunch" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3A518392245AG185_TechCrunch_D_-_Solomon_Hykes.jpg"}
Solomon Hykes at TechCrunch Disrupt Europe, London, 2014.
:::

:::timeline
- **1956** The Ideal X sails from Newark with 58 containers (26 April).
- **1979** `chroot` in Unix.
- **2000** FreeBSD jails.
- **2008** Control groups merged into Linux (January); LXC.
- **2013** Docker shown at PyCon and released as open source (March).
- **2014** Docker 1.0 and Docker Hub (9 June).
- **2015** The Open Container Initiative (OCI) is founded, so images and runtimes follow one open standard (22 June).
- **2025** Docker Engine 29.0 (10 November), the line used in this lab.
:::

:::usedby{title="Used for"}
- Running the same program on a laptop, a test server and production
- Packing web apps, APIs, workers and databases for the cloud
- Build and test pipelines (every change built and tested in a clean container)
- Running many programs on one server without them getting in each other's way
:::

:::funfact
The container names Docker invents for you (when you do not give one) join an adjective to the surname of a famous
scientist or engineer. When this lesson was written, the `hello-world` container was named `bold_visvesvaraya`,
after M. Visvesvaraya, the Indian engineer who designed the Krishna Raja Sagara dam in Mysore. Type `docker ps -a` and see
whose name yours got.
:::
:::

:::step{type=try title="Busboard in a container" file="00-why-containers/board.py" line="17-70"}
Now the real project. Open `00-why-containers/board.py`. It is the first prototype of Busboard: one Python file that
uses only Python's standard library, so it needs nothing installed. Read it:

- `load_routes()` (line 23) reads the six routes from `routes.json`, **again on every request**: change the file and
  the next answer changes.
- `arrivals()` (line 27) works out when the next two buses come on every route. Buses leave every `every_min`
  minutes, each route at its own offset, so the board changes as the clock moves (a real board would use the buses'
  GPS positions; chapter 11 adds that).
- `Board.do_GET` answers three addresses: `/` (the board page), `/api/arrivals` (the arrivals as JSON) and `/health`.
- The last lines start a web server on `BIND` and `PORT`: `0.0.0.0` and `8080` unless the environment says otherwise.

Run it in a container. Read the command first; each part is explained below it:

```bash run
cd /workspace/00-why-containers
docker run -d --name board-proto -p 8080:8080 -v "$PWD":/app -w /app python:3.15-slim python board.py
```

```text
225dcc5dd54873103bcecb6aa40c90568302970def31c4bd60d961ba58068686
```

| Part | Means |
|---|---|
| `-d` | detached: run in the background and give the terminal back. Docker prints the new container's full id. |
| `--name board-proto` | a name of your choice, so you can refer to it. Without one Docker invents a name. |
| `-p 8080:8080` | **publish** a port: requests to port 8080 of this machine go to port 8080 inside the container. Without it, the board would be unreachable from outside its container. |
| `-v "$PWD":/app` | **mount** this folder (`$PWD` is the folder you are in) into the container at `/app`. The container sees your real files, live. |
| `-w /app` | the working folder inside the container, where the command runs. |
| `python:3.15-slim` | the image. |
| `python board.py` | the command to run inside it. Everything after the image name is the command. |

See what runs with `docker ps` (processes, like the `ps` command of Linux):

```bash run
docker ps
```

```text
CONTAINER ID   IMAGE              COMMAND             CREATED                  STATUS                  PORTS                                         NAMES
225dcc5dd548   python:3.15-slim   "python board.py"   Less than a second ago   Up Less than a second   0.0.0.0:8080->8080/tcp, [::]:8080->8080/tcp   board-proto
```

`PORTS` shows the publishing: `0.0.0.0:8080->8080/tcp` means "every address of this machine, port 8080, goes to port
8080 of the container". Ask the board for its arrivals:

```bash run
curl -s localhost:8080/api/arrivals | python3 -m json.tool | head -20
```

```text
{
    "city": "Varunpur",
    "updated": "02:58:19",
    "served_by": "e5231833d467",
    "routes": [
        {
            "route": "1",
            "name": "Railway Station to Old Fort",
            "next_min": 5,
            "then_min": 13
        },
        {
            "route": "4",
            "name": "Bus Stand to University Gate",
            "next_min": 4,
            "then_min": 16
        },
        {
            "route": "7",
            "name": "Lake Road to Textile Market",
```

`served_by` is the **hostname** the program sees: inside a container it is the container's short id, not this
machine's name. Open the **Preview** tab: it shows the board itself, amber on black like a real one, refreshing every
five seconds. Your numbers will differ: they follow the clock.

What the program printed went to the container's log:

```bash run
docker logs board-proto
```

```text
Busboard for Varunpur listening on 0.0.0.0:8080
```
:::

:::step{type=predict title="Guess first"}
:::question
You run `docker stop board-proto`, then `docker start board-proto`. When it starts again, is it a fresh copy of the
image, or the same container?
:::
- [ ] A fresh copy: stopping a container deletes it
- [x] The same container: stopping only ends its program; `docker start` runs the same container again
- [ ] Neither: a stopped container cannot be started again
:::explain
A container has a life: created, running, stopped, and finally removed. `stop` ends its program; the container
itself, its settings and any files it changed stay until you remove it with `docker rm`. `--rm` (earlier) does that
removal for you when the program ends.
:::
:::

:::step{type=try title="Stop, start, remove"}
Stop it, and time it:

```bash run
time docker stop board-proto
```

```text
board-proto

real	0m10.163s
```

**Ten seconds** to stop a tiny program. Hold on to that number: `docker stop` asks the program to end politely, waits
ten seconds, then kills it. This program did not answer the polite request, so it was killed. Chapter 7 explains why
and makes it stop in a fraction of a second.

The stopped container is still there, with its exit code:

```bash run
docker ps -a --format "table {{.Names}}\t{{.Status}}"
```

```text
NAMES               STATUS
board-proto         Exited (137) Less than a second ago
bold_visvesvaraya   Exited (0) 25 seconds ago
```

`docker ps` shows only running containers; `-a` shows all of them. The second line is your `hello-world` from
earlier (yours has another invented name), `Exited (0)`: it ended by itself, successfully. `Exited (137)` means it was killed (137 is 128 + 9, and 9 is
the number of the KILL signal). Start it again and it carries on, the same container:

```bash run
docker start board-proto
```

To get rid of a container, remove it. `-f` (force) stops it first if it still runs:

```bash run
docker rm -f board-proto
```

One more thing a container remembers is its **restart policy**: what Docker should do when its program ends. The
default is `no`: never restart it. `--restart unless-stopped` restarts it whenever it ends, and when the machine
starts, unless you stopped it yourself. Like the name and the ports, the restart policy is set when the container is
created, which is why the next task makes the container again.
:::

:::step{type=task task=run_board_proto title="Your turn: run the board in a container" file="00-why-containers/run.sh" line="1-3"}
The command that starts a container is worth keeping, so the next person (or you, next week) can start it the same
way. Write it in `run.sh` and run that file.

1. Open `00-why-containers/run.sh` and replace the TODO lines with the `docker run` command from the previous step:
   in the background, named `board-proto`, publishing port 8080, this folder mounted at `/app`, working folder `/app`,
   image `python:3.15-slim`, command `python board.py`.
2. In the terminal, from this chapter's folder: `bash run.sh`.
3. Check the board answers and look at the Preview tab:

```bash run
cd /workspace/00-why-containers && bash run.sh && sleep 1 && curl -s localhost:8080/api/arrivals | head -c 120
```

The usual slips:

- **`docker: Error response from daemon: Conflict. The container name "/board-proto" is already in use`.** A
  container with that name exists (perhaps stopped). Remove it with `docker rm -f board-proto` and run again. A good
  `run.sh` starts with that line, so it works every time.
- **No `-p 8080:8080`.** The container runs, but nothing outside it can reach the board, and Check says the port is
  not published.
- **`python: can't open file '/app/board.py'`** in `docker logs board-proto`: the folder was not mounted, or you ran
  `run.sh` from another folder, so `$PWD` was the wrong one.

Press **Check**.
:::

:::step{type=task task=restart_and_edit title="Your turn: a restart policy and a seventh route" file="00-why-containers/routes.json" line="2-9"}
Varunpur City Bus opens a night route next week, and the board must never stay down after a crash. Two changes:

1. **Restart policy.** In `run.sh`, add `--restart unless-stopped` to the `docker run` command (before the image
   name), and make sure the file starts with `docker rm -f board-proto 2>/dev/null` so it replaces the old container.
   Run `bash run.sh` again.
2. **A seventh route.** In `routes.json`, add one more route to the list: copy the last line, put a comma after the
   line before it, and change the route number, the name and the times. For example:

```json
    {"route": "21", "name": "Night Market to Bus Depot", "every_min": 30, "offset_min": 14}
```

Do **not** restart anything after editing `routes.json`. Just ask the board again:

```bash run
curl -s localhost:8080/api/arrivals | python3 -c "import sys,json; d=json.load(sys.stdin); print(len(d['routes']), 'routes, last:', d['routes'][-1])"
```

```text
7 routes, last: {'route': '21', 'name': 'Night Market to Bus Depot', 'next_min': 15, 'then_min': 45}
```

Your edit reached the running program at once, because the container sees your folder through the mount, and
`board.py` reads the file on every request. Confirm the policy too:

```bash run
docker inspect -f '{{.HostConfig.RestartPolicy.Name}}' board-proto
```

```text
unless-stopped
```

`docker inspect` prints everything Docker knows about a container, as JSON; `-f` picks one field. You will use it in
every chapter.

The usual slip: **a missing comma** between two routes. `routes.json` is no longer valid JSON, the board answers with
an error, and Check says so. Python's own checker shows the line: `python3 -m json.tool routes.json`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is the difference between an image and a container?
:::
- [ ] None: they are two words for the same thing
- [x] An image is a packed, read-only bundle of files; a container is a program running from an image, and one image can start many containers
- [ ] A container is an image that has been downloaded
:::explain
`python:3.15-slim` is one image on this machine. You started several containers from it today, each with its own
name, its own command and its own life.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The board answered with seven routes without a restart. Why?
:::
- [ ] Docker watches files and restarts containers when they change
- [x] The folder is mounted into the container with -v, and board.py reads routes.json on every request
- [ ] curl asks the file directly, not the program
:::explain
A mount shows the container your real files. The image's files never changed; the program read a new file through
the mount. Chapter 4 compares mounts with volumes, and chapter 14 makes the whole Busboard reload by itself.
:::
:::

:::step{type=deep-dive title="Go deeper: what docker run really did"}
**Four steps, every time.** `docker run` is short for: pull the image if it is missing (`docker pull`), create a
container from it with your settings (`docker create`), start it (`docker start`) and, without `-d`, attach your
terminal to its output. You can type those steps one by one, and later chapters do.

**The client and the engine talk over a socket.** The `docker` command sends HTTP requests to the engine through the
file `/var/run/docker.sock`. Anyone who can write to that socket can tell the engine to do anything, which is why
chapter 17 calls membership of the `docker` group "being root".

**Docker is a set of parts.** Under the engine, **containerd** looks after images and containers, and **runc** does
the actual starting, using the Linux features from the history above. Docker gave containerd to the Cloud Native
Computing Foundation in 2017 and runc to the Open Container Initiative in 2015, so Kubernetes and other tools run the
same kind of containers with the same parts. An image built with Docker runs anywhere those standards are followed.

**Docker Desktop and Docker Engine.** On Windows and macOS, people install Docker Desktop, which runs the same engine
inside a small Linux virtual machine (containers need a Linux kernel). Since 31 August 2021 Docker Desktop needs a
paid subscription in companies with 250 or more employees or more than 10 million dollars a year in revenue. Docker
Engine on Linux, the one on this machine and on most servers, is open source and free.
:::

:::step{type=recap}
You can now:

- explain why containers exist ("it works on my machine"), and how they differ from virtual machines;
- tell the story from Malcom McLean's boxes (1956) through chroot, jails, namespaces and cgroups to Docker (2013);
- read `docker run`'s four steps: pull, create, start, attach;
- run a container in the background with a name, a published port, a mounted folder and a working folder;
- list containers with `docker ps` and `docker ps -a`, read their logs, stop, start and remove them;
- set a restart policy, and read any setting with `docker inspect -f`.

Next, chapter 1: what a container really is inside. You will look at its processes, its hostname and its limits, and
watch a program that uses too much memory get killed.
:::
