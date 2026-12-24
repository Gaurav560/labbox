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
Client 29.10.2, Engine 29.10.2
```

Docker Engine 29 is the current version (its first release, 29.0, came out on 10 November 2025). Everything in this
course works the same on a laptop with Docker installed, and on any Linux server. (You need not install anything for the course. How
to get Docker on your own computer stands near the end of this chapter.)

**When you come back another day**, this machine has been asleep. Your files and the images you downloaded are still
here, but most containers are stopped, just as they would be after a server restarts. That is normal. `docker start NAME` starts
one again as it was, and from chapter 11 on, `docker compose up -d` in the chapter's folder starts them all. Or run the chapter's
start command once more, and carry on.
:::

:::step{type=predict title="Guess first"}
:::question
You are about to run `docker run hello-world`. There is no image called `hello-world` on this machine yet. What will
Docker do?
:::
- [x] Download it, then start a container from it
- [ ] Stop with an error, because the image does not exist here
- [ ] Ask you which registry it should download the image from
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
Digest: sha256:8c1bdbe92e92a6c632bd8ece95b3547a40c7607df1e44fd91f649a030a4abdd1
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
3. **`Digest: sha256:8c1b...`** is the image's fingerprint: a hash of its exact contents. A tag can later point to a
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
95e67d9a68c4: Pull complete
e3c946af71e0: Pull complete
3d3ade54257f: Pull complete
88dca29f05d3: Pull complete
Digest: sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
Status: Downloaded newer image for python:3.15-slim
hello from a container

real	0m7.019s
```

Seven seconds, almost all of it downloading four layers. `python:3.15-slim` is the official Python image, tag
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
2026 a study of Docker 28 found that the whole `docker run` took about 0.56 seconds on a cloud machine, for images from
3 to 155 MB alike, and that creating the container's isolation itself took only 7.9 milliseconds of it.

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
time. Loose cargo was moved like this in every port, piece by piece.

:::photo{src="/lesson-images/docker/longshoremen.webp" alt="Six men in hats and work clothes on a wooden platform beside a railway wagon, pushing two hand trucks stacked high with cloth sacks, more sacks piled behind them" credit="Unknown author, Museum of History and Industry (MOHAI)" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ALongshoremen_loading_cargo_into_railroad_car%2C_Seattle%2C_ca_1920_%28MOHAI_3340%29.jpg"}
Longshoremen loading cargo into a railway wagon, Seattle, around 1920.
:::

In 1956 **Malcom McLean**, an American trucking businessman, tried something else: put the cargo in a standard steel
box once, at the factory, and move the box, never the cargo. On 26 April 1956 his ship, the Ideal X, sailed from
Newark to Houston carrying 58 such boxes. Cranes lifted the whole box between truck and ship. In Marc Levinson's
history of the container, *The Box*, loading loose cargo then cost nearly six dollars a ton; loading the Ideal X cost
about 16 cents a ton.

Malcom McLean above rows of his company's containers at the port of Newark and Elizabeth, New Jersey: every box the
same shape, so any crane, ship, train or truck built for one of them can carry all of them.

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
docker run -d --name first-board -p 9000:8080 -v "$PWD":/app -w /app python:3.15-slim python board.py
```

```text
508d6fdb6e3c1965db0fb791239948ff3100700c67a40b0b77aaa79c15a32d7d
```

| Part | Means |
|---|---|
| `-d` | detached: run in the background and give the terminal back. Docker prints the new container's full id. |
| `--name first-board` | a name of your choice, so you can refer to it. Without one Docker invents a name. |
| `-p 9000:8080` | **publish** a port: requests to port 9000 of this machine go to port 8080 inside the container. The machine's port is on the left, the container's on the right. Without `-p`, the board would be unreachable from outside its container. |
| `-v "$PWD":/app` | **mount** this folder (`$PWD` is the folder you are in) into the container at `/app`. The container sees your real files, live. |
| `-w /app` | the working folder inside the container, where the command runs. |
| `python:3.15-slim` | the image. |
| `python board.py` | the command to run inside it. Everything after the image name is the command. |

Did you press Run twice? Then Docker answered `Conflict. The container name "/first-board" is already in use`: two
containers cannot have the same name. Remove the first one with `docker rm -f first-board` and run the command again.
You will meet this message all your working life, and that is always the way out.

See what runs with `docker ps` (processes, like the `ps` command of Linux):

```bash run
docker ps
```

```text
CONTAINER ID   IMAGE              COMMAND             CREATED         STATUS        PORTS                                         NAMES
508d6fdb6e3c   python:3.15-slim   "python board.py"   2 seconds ago   Up 1 second   0.0.0.0:9000->8080/tcp, [::]:9000->8080/tcp   first-board
```

`PORTS` shows the publishing: `0.0.0.0:9000->8080/tcp` means "every address of this machine, port 9000, goes to port
8080 of the container". Ask the board for its arrivals:

```bash run
curl -s localhost:9000/api/arrivals | python3 -m json.tool | head -20
```

```text
{
    "city": "Varunpur",
    "updated": "20:54:40",
    "served_by": "508d6fdb6e3c",
    "routes": [
        {
            "route": "1",
            "name": "Railway Station to Old Fort",
            "next_min": 1,
            "then_min": 9
        },
        {
            "route": "4",
            "name": "Bus Stand to University Gate",
            "next_min": 8,
            "then_min": 20
        },
        {
            "route": "7",
            "name": "Lake Road to Textile Market",
```

`served_by` is the **hostname** the program sees: inside a container it is the container's short id, the same one
`docker ps` just showed you, not this machine's name. Your numbers will differ: they follow the clock.

What the program printed went to the container's log:

```bash run
docker logs first-board
```

```text
Busboard for Varunpur listening on 0.0.0.0:8080
10.250.0.1 "GET /api/arrivals HTTP/1.1" 200 -
```

The first line is what `board.py` prints when it starts. The second is your own `curl`: the board prints one line for
every request it answers, with the address it came from and the answer's code, 200 for "fine".
:::

:::step{type=predict title="Guess first"}
:::question
You run `docker stop first-board`, then `docker start first-board`. When it starts again, is it a fresh copy of the
image, or the same container?
:::
- [ ] A fresh copy of the image: stopping a container deletes it
- [ ] Neither: a stopped container can only be removed, never started again
- [x] The same container, with its settings and its files
:::explain
A container has a life: created, running, stopped, and finally removed. `stop` ends its program; the container
itself, its settings and any files it changed stay until you remove it with `docker rm`. `--rm` (earlier) does that
removal for you when the program ends.
:::
:::

:::step{type=try title="Stop, start, remove"}
Stop it, and time it:

```bash run
time docker stop first-board
```

```text
first-board

real	0m10.500s
```

**Ten seconds** to stop a tiny program. Hold on to that number: `docker stop` asks the program to end politely, waits
ten seconds, then kills it. This program did not answer the polite request, so it was killed. Chapter 7 explains why
and makes it stop in a fraction of a second.

The stopped container is still there, with its exit code:

```bash run
docker ps -a --format "table {{.Names}}\t{{.Status}}"
```

```text
NAMES                  STATUS
first-board            Exited (137) Less than a second ago
musing_chandrasekhar   Exited (0) 23 seconds ago
```

`docker ps` shows only running containers; `-a` shows all of them. The second line is your `hello-world` from
earlier (yours has another invented name), `Exited (0)`: it ended by itself, successfully. `Exited (137)` means it was killed (137 is 128 + 9, and 9 is
the number of the KILL signal). Start it again and it carries on, the same container:

```bash run
docker start first-board
```

To get rid of a container, remove it. `-f` (force) stops it first if it still runs:

```bash run
docker rm -f first-board
```
:::

:::step{type=task task=run_board_proto title="Your turn: run the board in a container" file="00-why-containers/run.sh" line="1-3"}
The command that starts a container is worth keeping, so the next person (or you, next week) can start it the same
way. So this time the command goes into a file, `run.sh`, and you run the file.

Write in `00-why-containers/run.sh` a script that:

- starts the board in the background, in a container named **`board-proto`**, from `python:3.15-slim`;
- makes it answer on port **8080** of this machine (the Preview tab shows whatever answers there);
- mounts this chapter's folder, so the board reads your own `routes.json`;
- works every time you run it, also when a `board-proto` from an earlier try is still there.

You have run such a container once, under another name and on another port. For the last point, think of the command
that removes a container, running or not: a good `run.sh` starts with it. When there is nothing to remove yet, that
command simply does nothing.

Then run the script from this chapter's folder and ask the board:

```bash run
cd /workspace/00-why-containers && bash run.sh
curl -s --retry 5 --retry-all-errors localhost:8080/api/arrivals | head -c 120; echo
```

A server that was started a moment ago does not answer yet. `--retry 5 --retry-all-errors` tells `curl` to ask again a
second later, then after two seconds, four, eight and sixteen, until an answer comes. You will see these two options in many
commands of this course.

Now open the **Preview** tab: there is the board itself, amber on black like a real one, refreshing every five seconds.

The usual slips:

- **`Conflict. The container name "/board-proto" is already in use`.** The script does not remove the old container
  before it starts the new one.
- **The two ports the wrong way round, or no `-p` at all.** The container runs, but nothing answers on port 8080 of
  this machine. The machine's port is on the left.
- **`python: can't open file '/app/board.py'`** in `docker logs board-proto`: the folder was not mounted, or you ran
  `run.sh` from another folder, so `$PWD` was the wrong one.

Press **Check**.
:::

:::step{type=history title="The story of Docker"}
What you just did with one command took the software world decades of small steps inside operating systems:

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
scientist or engineer. When this lesson was written, the `hello-world` container was named `musing_chandrasekhar`,
after Subrahmanyan Chandrasekhar, the astrophysicist who worked out how heavy a dead star can be before it collapses,
and who won the Nobel Prize in 1983. Type `docker ps -a` and see whose name yours got.
:::
:::

:::step{type=try title="A container that comes back by itself"}
Your board runs. What if its program crashes at two in the morning? By default nothing happens: the container stays
stopped until somebody notices and starts it.

A container can remember what Docker should do when its program ends. This is its **restart policy**. The default is
`no`: never start it again. With `--restart unless-stopped`, Docker starts the container again whenever its program
ends, and also when the machine starts, unless you stopped it yourself.

See it with a program that lives for only two seconds:

```bash run
docker run -d --name blinker --restart unless-stopped busybox:1.38 sh -c "echo lights on; sleep 2"
sleep 10; docker logs blinker
docker inspect -f "started again {{.RestartCount}} times" blinker
docker rm -f blinker
```

```text
98d1f30e8a83905d6d7bd7ecf3dc66844a0e0e74b1b5ef144a89aaefbc259d74
lights on
lights on
lights on
lights on
started again 3 times
blinker
```

(`busybox` is a tiny image, a few megabytes, with small versions of the usual Linux commands. It is handy for
experiments, and you will see it often. The first time, Docker downloads it.)

The program ended every two seconds, and each time Docker started it again: one container, one name, and one log that
goes on. Yours may count one more or one less. `docker inspect` prints everything Docker knows about a container, as
JSON, and `-f` picks one field, here the number of restarts. You will use it in every chapter.

Can you change the policy of a container that already runs? Yes, with `docker update`:

```bash run
docker run -d --name steady busybox:1.38 sleep 600
docker inspect -f "{{.HostConfig.RestartPolicy.Name}}" steady
docker update --restart unless-stopped steady
docker inspect -f "{{.HostConfig.RestartPolicy.Name}}" steady
docker rm -f steady
```

```text
46a92e53b1880b44ad40019baa8452d3596818e1f038fba475746b6f95ac4f7a
no
steady
unless-stopped
steady
```

`no` before, `unless-stopped` after, and the container never stopped. (`docker update` and `docker rm` answer with the
container's name.)

So some settings can be changed later: the restart policy with `docker update`, the name with `docker rename`. Others
are fixed for the container's whole life: its image, its command, its published ports and its mounted folders. To
change those you make a new container.

And one warning about `docker update`: it changes **this one container**, not the script that made it. Next month
somebody runs `run.sh` again, and the policy is gone. The script should hold the whole truth, so that is where you
write it next.
:::

:::step{type=task task=restart_and_edit title="Your turn: a restart policy and a seventh route" file="00-why-containers/routes.json" line="2-9"}
Varunpur City Bus opens a night route next week, and the board must never stay down after a crash. Two changes:

1. **A restart policy.** Change `run.sh` so that `board-proto` comes back by itself after a crash and after a restart
   of the machine, but stays down when you stop it yourself. Then run `bash run.sh` again, from this chapter's folder.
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

The usual slips:

- **`--restart` after the image name.** Everything after the image name belongs to the program, so Docker hands
  `--restart unless-stopped` to Python and the container gets no policy. The board runs as if nothing were wrong.
- **A missing comma** between two routes. `routes.json` is no longer valid JSON, and the board stops answering. Python's
  own checker shows the line: `python3 -m json.tool routes.json`.

Press **Check**.
:::

:::step{type=concept title="Docker on your own computer"}
The course needs nothing but this page: the machine behind your terminal has everything. But one day you will want Docker on your own
computer too. These are Docker's own ways, as its documentation gives them in December 2026. Type the commands there, not here.

**Linux: Docker Engine.** It is the same program as on this machine, open source and free. For Ubuntu 22.04 or newer, first tell `apt`
about Docker's own package source, then install from it:

```bash
sudo apt update
sudo apt install ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
sudo tee /etc/apt/sources.list.d/docker.sources <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
sudo apt update
sudo apt install docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
```

The last line lets you use `docker` without `sudo`, once you have signed out and in again. (It also gives you the power of root on that
computer. Chapter 17 shows how.) If Ubuntu's own packages `docker.io` or `docker-compose` are installed, remove them before you begin: they
get in the way. For Debian, Fedora and the others, [docs.docker.com/engine/install](https://docs.docker.com/engine/install/) has the same steps with
other names.

**Mac: Docker Desktop.** Take the download for your kind of Mac, Apple silicon or Intel, from
[Docker's page for the Mac](https://docs.docker.com/desktop/setup/install/mac-install/). Open `Docker.dmg`, pull Docker into Applications, and start it
from there. It needs one of the three newest versions of macOS, and 4 GB of memory.

**Windows: Docker Desktop.** The installer is on [Docker's page for Windows](https://docs.docker.com/desktop/setup/install/windows-install/). It needs
**WSL 2**, the part of Windows that runs Linux. If you do not have that yet, open PowerShell as administrator, type `wsl --install`, and restart
the computer. In Docker's installer choose the installation for yourself only (per user), which needs no administrator. The computer needs 8 GB
of memory, and Windows 11 23H2 or newer, or Windows 10 22H2.

Why another program on Mac and Windows? Containers need a Linux kernel, and there is none. So Docker Desktop brings a small virtual machine
with Linux, and runs the same engine inside it. It is free for yourself, for learning and for small companies. Since 31 August 2021 a company
with 250 or more employees, or more than 10 million dollars a year in revenue, needs a paid subscription.

**Does it work?** On every system the same two commands tell you:

```bash
docker run hello-world
docker compose version
```

`Hello from Docker!` means that all three are there: the client, the engine, and the way to Docker Hub.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What is the difference between an image and a container?
:::
- [ ] A container is an image that has been downloaded and unpacked on your machine
- [x] An image is a packed bundle of files; a container is a program running from it
- [ ] An image is for one program; a container holds several images that work together
:::explain
`python:3.15-slim` is one image on this machine. You started several containers from it today, each with its own
name, its own command and its own life.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The board answered with seven routes without a restart. Why?
:::
- [ ] Docker watches the mounted files and restarts the container when one of them changes
- [ ] `curl` read `routes.json` itself, so the program in the container was not involved
- [x] The folder is mounted, and `board.py` reads the file on every request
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
:::

:::step{type=recap}
You can now:

- explain why containers exist ("it works on my machine"), and how they differ from virtual machines;
- tell the story from Malcom McLean's boxes (1956) through chroot, jails, namespaces and cgroups to Docker (2013);
- read `docker run`'s four steps: pull, create, start, attach;
- run a container in the background with a name, a published port, a mounted folder and a working folder;
- list containers with `docker ps` and `docker ps -a`, read their logs, stop, start and remove them;
- say which settings of a container can be changed later (name, restart policy) and which need a new one (ports, mounts);
- set a restart policy, and read any setting with `docker inspect -f`;
- install Docker on your own computer (Engine on Linux, Desktop on Mac and Windows), and check that it works.

Next, chapter 1: what a container really is inside. You will look at its processes, its hostname and its limits, and
watch a program that uses too much memory get killed.
:::
