:::step{type=story title="From a prototype to a product"}
So far, Busboard has run as a Python file mounted into someone else's image: `python:3.15-slim` plus your folder,
started with a long `docker run`. That works on your machine. It will not work on the railway station's display
computer, which does not have your folder.

What Varunpur City Bus needs is **Busboard's own image**: one named, versioned package that holds Busboard's code
and everything it needs, so any machine with Docker can run it with one short command. And Busboard has grown up: it
is now a small web API built with **FastAPI**, a popular Python framework, which needs packages installed from the
Python package index, PyPI.

Images are built from a **Dockerfile**: a short text file of instructions, read top to bottom. Today you write your
first one, build `busboard-api:0.1`, and find out the hard way what a careless build sends along.

:::mission
Write a six-line Dockerfile for Busboard's API, build and run its image, then discover that the build shipped a 120 MB
recording and a secret token, and fix it with a `.dockerignore`.
:::
:::

:::step{type=try title="Meet the API" file="05-first-dockerfile/app/main.py" line="21-40"}
Open `05-first-dockerfile/app/main.py`. It is the same board as before, rewritten with FastAPI:

- `app = FastAPI(...)` (line 21) creates the web application.
- `@app.get("/api/arrivals")` (line 28) says: when a request for `GET /api/arrivals` arrives, call the function below
  it, and send back what it returns as JSON. The timetable logic inside is the prototype's, unchanged.
- `@app.get("/health")` (line 38) answers `{"status": "ok"}`, so other programs can ask whether it is alive.

FastAPI does not serve requests by itself: a separate program, **uvicorn**, listens on a port and passes requests to
the app. Both are listed in `requirements.txt`, pinned to exact versions so every build gets the same ones:

```text
fastapi==0.168.4
uvicorn==0.58.0
```

Look at what else is in the folder:

```bash run
cd /workspace/05-first-dockerfile && ls -la && du -sh recordings
```

```text
total 32
drwxrwxr-x  4 learner learner 4096 Dec 25 00:29 .
drwxrwxr-x 26 learner learner 4096 Dec 23 20:03 ..
-rw-rw-r--  1 learner learner  183 Dec 23 21:39 .dockerignore
-rw-r--r--  1 learner learner   97 Dec 25 00:29 .env
-rw-rw-r--  1 learner learner  318 Dec 23 21:39 Dockerfile
drwxrwxr-x  2 learner learner 4096 Dec 23 20:03 app
drwxr-xr-x  2 learner learner 4096 Dec 25 00:29 recordings
-rw-rw-r--  1 learner learner   33 Dec 23 21:36 requirements.txt
121M    recordings
```

Besides the code there is a `.env` file with the GPS feed's token (the password Busboard will use to read the buses'
positions), and a `recordings/` folder with a month of recorded GPS pings, 120 MB, that someone left there for
testing. Real project folders always have files like these. Remember them.
:::

:::step{type=concept title="A Dockerfile, line by line"}
A Dockerfile is a list of **instructions**, one per line, each a keyword in capitals followed by its arguments. The
first six you need:

| Instruction | Example | What it does |
|---|---|---|
| `FROM` | `FROM busybox:1.38` | the base image to start from; every image starts from another (or from `scratch`, empty) |
| `WORKDIR` | `WORKDIR /srv` | the working folder for the next instructions and for the container; created if missing |
| `COPY` | `COPY notice.txt .` | copy files from the **build context** (your folder) into the image: first what, then where to (`.` is the working folder). `COPY . .` copies everything |
| `RUN` | `RUN date > built.txt` | run a command while building, and keep the files it changed as a new layer |
| `EXPOSE` | `EXPOSE 7000` | note which port the program listens on (documentation only: it publishes nothing) |
| `CMD` | `CMD cat notice.txt built.txt` | the default command a container from this image runs |

Like a production line, the instructions run one after another, each working on what the previous one left behind,
and each step's result is kept: every `COPY` and `RUN` becomes one layer of the finished image (chapter 2).

Workers at Ford's Highland Park plant in 1913 assembling magnetos on one of the first moving lines: every worker does
one step, always in the same order, on what the worker before them finished.

:::photo{src="/lesson-images/docker/assembly-line-1913.webp" alt="A long row of men in caps and aprons standing at a waist-high moving line, each fitting parts onto round metal flywheels that pass in front of them, with bins of small parts below" credit="Unknown author, Ford Motor Company" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AFord_assembly_line_-_1913_%28restored%29.jpg"}
The flywheel magneto line at Ford's Highland Park plant, 1913.
:::

Two words you will see everywhere:

- The **build context** is the folder you give `docker build` (usually `.`, the current folder). `COPY` can only copy
  from it. What the `COPY` lines ask for is sent to the builder at the start of the build; with `COPY . .` that is the
  whole folder.
- **BuildKit** is Docker's builder. It became the default in Docker Engine 23.0 (2023); the older builder is
  deprecated. Its output is the numbered steps (`#1`, `#2`, ...) you are about to read.

:::

:::step{type=try title="A small image of your own"}
Before Busboard's API, build something tiny: a notice for the night buses. This makes a folder with one text file and a
Dockerfile of five instructions, builds an image from it, and runs it twice. (`cat > Dockerfile <<'END'` writes the lines
up to `END` into the file.)

```bash run
mkdir -p /tmp/notice && cd /tmp/notice
echo "Night buses run every 30 minutes." > notice.txt
cat > Dockerfile <<'END'
FROM busybox:1.38
WORKDIR /srv
COPY notice.txt .
RUN date > built.txt
CMD cat notice.txt built.txt
END
docker build -q -t notice:1 .
docker run --rm notice:1; sleep 3; docker run --rm notice:1
```

```text
sha256:894e92028549774cde9db59d53ea600f9d1d79b130c17105d7ed7f4de13ac5b3
Night buses run every 30 minutes.
Wed Dec 23 21:38:12 UTC 2026
Night buses run every 30 minutes.
Wed Dec 23 21:38:12 UTC 2026
```

`docker build` read the Dockerfile in this folder. `-t notice:1` gives the image its name and tag, and the dot at the end is
the build context. (`-q` is quiet: it prints only the new image's ID.)

Look at the two dates: they are the same, although three seconds passed. **`RUN` happens once, while the image is built.
`CMD` happens every time a container starts.** That is why programs are installed with `RUN` and started with `CMD`.

One more thing you need for a Python program. `pip install -r requirements.txt` installs everything the file lists, and
`--no-cache-dir` tells pip not to keep its downloads: that cache is useless in a finished image and only makes it bigger.
:::

:::step{type=predict title="Guess first"}
:::question
The folder has a 120 MB `recordings/` folder and a `.env` file, and the Dockerfile says `COPY . .`. You build the
image. Where do the recordings and the token end up?
:::
- [x] Inside the image
- [ ] Nowhere: Docker copies the source code and leaves the rest
- [ ] In the build cache on this machine, but not in the image
:::explain
Docker has no idea which files are code. `COPY . .` copies everything in the build context, and the context is the whole
folder. The next steps show the cost in seconds, megabytes and one leaked secret.
:::
:::

:::step{type=task task=build_api title="Your turn: write the Dockerfile and build it" file="05-first-dockerfile/Dockerfile" line="1-4"}
In `05-first-dockerfile/Dockerfile`, write the six instructions that turn this folder into an image, in this order:

1. start from `python:3.15-slim`;
2. work in `/app`;
3. copy the whole build context into it;
4. install the packages of `requirements.txt` with pip, without keeping its cache;
5. note that the program listens on 8080;
6. start it with `uvicorn app.main:app --host 0.0.0.0 --port 8080`.

You know every instruction from the table. Then build the image, and give it the name `busboard-api` and the tag `0.1`:

```bash run
cd /workspace/05-first-dockerfile
time docker build -t busboard-api:0.1 .
```

```text
[+] Building 22.7s (9/9) FINISHED                                                                                  docker:default
 => [internal] load build definition from Dockerfile                                                                         0.7s
 => => transferring dockerfile: 237B                                                                                         0.0s
 => [internal] load metadata for docker.io/library/python:3.15-slim                                                          1.8s
 => [internal] load .dockerignore                                                                                            0.4s
 => => transferring context: 176B                                                                                            0.0s
 => [1/4] FROM docker.io/library/python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a    5.6s
...
 => [internal] load build context                                                                                            3.0s
 => => transferring context: 125.86MB                                                                                        2.6s
 => [2/4] WORKDIR /app                                                                                                       0.8s
 => [3/4] COPY . .                                                                                                           2.7s
 => [4/4] RUN pip install --no-cache-dir -r requirements.txt                                                                 8.2s
 => exporting to image                                                                                                       1.4s
 => => exporting layers                                                                                                      1.1s
 => => writing image sha256:84db17c572e93bc44f736b84459724ce824acc820f9e574d8375ce4288851846                                 0.0s
 => => naming to docker.io/library/busboard-api:0.1                                                                          0.0s

 1 warning found (use docker --debug to expand):
 - JSONArgsRecommended: JSON arguments recommended for CMD to prevent unintended behavior related to OS signals (line 7)

real	0m23.813s
user	0m0.600s
sys	0m0.261s
```

(The `...` stands for the lines that download the base image. Leave `.dockerignore` as it is for now, and ignore the
warning too: chapter 7 is about it.)

Before you run the image, retire the prototype. `board-proto` from chapter 0 may still hold port 8080, and two containers
cannot publish the same port. The API takes over the board from now on:

```bash run
docker rm -f board-proto
```

Then run the image you made, with nothing but its name:

```bash run
docker rm -f api-try
docker run -d --name api-try -p 8080:8080 busboard-api:0.1
curl -s --retry 5 --retry-all-errors localhost:8080/health; echo
curl -s localhost:8080/api/arrivals | head -c 90; echo
docker logs api-try
docker rm -f api-try
```

```text
2c8a44db6a8f19afa30bf45435591b4023559eeb14e3be0cd665b034fd38237c
{"status":"ok"}
{"city":"Varunpur","updated":"21:38:55","served_by":"2c8a44db6a8f","routes":[{"route":"1",
INFO:     Started server process [68]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
INFO:     10.250.0.1:38448 - "GET /health HTTP/1.1" 200 OK
INFO:     10.250.0.1:38456 - "GET /api/arrivals HTTP/1.1" 200 OK
api-try
```

No mounted folder, no long command: the image carries Busboard. Keep `Started server process [68]` in mind; chapter 7
asks why it is not process 1.

The usual slips:

- **`ERROR: failed to solve: ... "/requirements.txt": not found`**: you ran `docker build` from another folder, so
  the context did not contain it. Run it from `05-first-dockerfile`, or give the folder as the last argument.
- **`--host 127.0.0.1`** (or no `--host`, which means the same for uvicorn): the container runs but nobody outside
  can reach it, exactly board-broken-2 from chapter 3.
- **`Bind for 0.0.0.0:8080 failed: port is already allocated`**: another container still publishes 8080. `docker ps`
  shows which one; remove it with `docker rm -f` and its name.

Press **Check**.
:::

:::step{type=try title="Read the build"}
The build ran past quickly. Let it run once more, slowly enough to read. `--progress=plain` prints every step in full, and
`--no-cache` makes the builder do every step again. The first line makes it forget the copy of your folder that it kept
from the first build, so that you see that step too:

```bash run
cd /workspace/05-first-dockerfile
docker builder prune -f --filter type=source.local | tail -1
docker build --no-cache --progress=plain -t busboard-api:0.1 .
```

```text
Total:	125.8MB
#0 building with "default" instance using docker driver

#1 [internal] load build definition from Dockerfile
#1 transferring dockerfile: 237B done
#1 DONE 0.4s

#2 [internal] load metadata for docker.io/library/python:3.15-slim
#2 DONE 0.9s

#3 [internal] load .dockerignore
#3 transferring context: 176B done
#3 DONE 0.1s

#4 [1/4] FROM docker.io/library/python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
#4 DONE 0.0s

#5 [2/4] WORKDIR /app
#5 CACHED

#6 [internal] load build context
#6 transferring context: 125.86MB 0.6s done
#6 DONE 1.0s

#7 [3/4] COPY . .
#7 DONE 2.0s

#8 [4/4] RUN pip install --no-cache-dir -r requirements.txt
#8 2.072 Collecting fastapi==0.168.4 (from -r requirements.txt (line 1))
#8 2.225   Downloading fastapi-0.168.4-py3-none-any.whl.metadata (27 kB)
#8 2.335 Collecting uvicorn==0.58.0 (from -r requirements.txt (line 2))
...
#8 5.491 Successfully installed annotated-doc-0.0.7 annotated-types-0.8.0 anyio-4.16.0 click-8.5.1 fastapi-0.168.4 h11-0.16.0 idna-3.22 opentelemetry-api-1.46.2 pydantic-2.14.4 pydantic-core-2.50.5 starlette-1.11.2 typing-extensions-4.16.0 typing-inspection-0.4.5 uvicorn-0.58.0
#8 5.491 WARNING: Running pip as the 'root' user can result in broken permissions and conflicting behaviour with the system package manager, possibly rendering your system unusable. It is recommended to use a virtual environment instead: https://pip.pypa.io/warnings/venv. Use the --root-user-action option if you know what you are doing and want to suppress this warning.
...
#8 DONE 5.6s

#9 exporting to image
#9 exporting layers 0.3s done
#9 writing image sha256:8f3f801da7f908244400c9c39e8c32529abd7ecbdf4c259302b8e5cb73a24e84 done
#9 naming to docker.io/library/busboard-api:0.1 done
#9 DONE 0.3s

 1 warning found (use docker --debug to expand):
 - JSONArgsRecommended: JSON arguments recommended for CMD to prevent unintended behavior related to OS signals (line 7)
```

(The `...` stands for pip's long list of downloads. The steps may come in a slightly different order for you: the builder
does several things at once.)

What each step tells you:

- **`load metadata`** looks up which image `python:3.15-slim` means. If the machine already has an image with that name,
  the builder takes it. If not, it asks the registry, and **`[1/4] FROM`** shows the answer as a digest (chapter 2).
- **`load .dockerignore`** reads that file, and **`load build context`** sends your folder to the builder. Look at its
  size; the next step is about it.
- **`[1/4]` to `[4/4]`** are your instructions. `EXPOSE` and `CMD` change only the description, so they are not steps.
  `CACHED` means that the builder already had the result (chapter 6). Lines in the pip step start with the seconds since
  that step began.
- pip was asked for two packages and installed fourteen: FastAPI's and uvicorn's own dependencies, at whatever versions
  were newest that day. The same Dockerfile may install others next month. A team that wants to rule that out writes all
  fourteen into the file, each with its version: `docker run --rm busboard-api:0.1 pip freeze` prints that list.
- Two warnings: pip runs as **root** (chapter 17 changes that), and BuildKit's own **build check** `JSONArgsRecommended`
  is about the `CMD` line (chapter 7 explains the signals it means).
:::

:::step{type=try title="What did the build ship?"}
Look again at one step of that build:

```text
#6 [internal] load build context
#6 transferring context: 125.86MB 0.6s done
```

**126 MB** sent to the builder for a program of a few kilobytes. Here the builder is on the same machine, so it took
0.6 seconds; when the builder is on another machine (a build service, a CI runner, a remote Docker), all of it goes over
the network. And because of `COPY . .`, it did not stay in the context:

```bash run
docker run --rm busboard-api:0.1 cat .env
docker run --rm busboard-api:0.1 du -sh /app/recordings
docker images busboard-api
```

```text
# The live GPS feed's token. Never ship this file inside an image.
FEED_TOKEN=vcb-feed-7Qm2x9Lp4
121M    /app/recordings
                                                                                                              i Info →   U  In Use
IMAGE              ID             DISK USAGE   CONTENT SIZE   EXTRA
busboard-api:0.1   8f3f801da7f9        277MB             0B
```

The feed token is in the image. Anyone who can pull `busboard-api:0.1` (a colleague, a contractor, an attacker who
reads your registry) can read it. And the image is 277 MB instead of 151, because it carries a month of GPS pings to
every display in the city.
:::

:::step{type=concept title=".dockerignore"}
A `.dockerignore` file in the build context lists what **never** goes to the builder, one pattern per line, much like a
`.gitignore`. This one belongs to a website written in JavaScript:

```text
# Never sent to the build: installed packages, build results, logs, git.
node_modules/
dist/
**/*.log
.git
```

| Pattern | Matches |
|---|---|
| `dist/` | that folder at the top of the context, and everything in it |
| `notes.txt` | that file at the top of the context, and nowhere else |
| `*.log` | every file ending in `.log`, at the top only |
| `**/*.log` | the same, in every folder (`**` stands for any number of folders) |
| `**/cache/` | every folder named `cache`, however deep |
| `!keep.txt` | an exception: send this even if a rule above excluded it |

One difference from `.gitignore` catches many people: a name without a path matches **only at the top of the context**.
A `cache/` rule does nothing for `app/cache/`; that needs `**/cache/`.

Because the ignored files never reach the builder, no instruction can copy them by accident, and the context stays
small. Think of it as the guest list for the build: everything else waits outside.

It is a safety net, not the only safeguard. A `.env` file should still never be in a project folder that is shared,
and a real token belongs in a secret store (chapter 18).
:::

:::step{type=task task=dockerignore title="Your turn: a .dockerignore" file="05-first-dockerfile/.dockerignore" line="1-2"}
In `05-first-dockerfile/.dockerignore`, write rules that keep three things out of every build:

- the GPS recordings;
- the `.env` file;
- what Python leaves behind when it runs: `__pycache__` folders and `.pyc` files. They appear next to the code, so in
  `app/` too.

Then **build `busboard-api:0.1` again**, so that the image no longer contains them:

```bash run
cd /workspace/05-first-dockerfile
docker build --progress=plain -t busboard-api:0.1 . 2>&1 | grep "transferring context"
docker run --rm busboard-api:0.1 ls -a /app
docker images busboard-api
```

```text
#3 transferring context: 87B done
#5 transferring context: 241B done
.
..
.dockerignore
Dockerfile
app
requirements.txt
                                                                                                              i Info →   U  In Use
IMAGE              ID             DISK USAGE   CONTENT SIZE   EXTRA
busboard-api:0.1   c003793cba34        151MB             0B
```

No `.env`, no recordings, 151 MB instead of 277. (`Dockerfile` and `.dockerignore` are small and harmless in the
image; you may ignore them too.)

Why only **241 bytes** of context? BuildKit remembers the context of the previous build and sends only the files that changed
since; here that was the new `.dockerignore`. So the size a rebuild prints is not a fair measure of what you ignore.
Check measures it properly: it sends your folder to a fresh build and looks at what arrives. It also tries your rules on a folder of
its own that has all three things in it, and next month's recording too.

The usual slips:

- **Not building again.** `.dockerignore` affects the next build, not images already built. Check builds your folder
  to measure the context, and then looks inside `busboard-api:0.1` itself.
- **`__pycache__/` alone.** It matches only at the top of the folder, and Python's cache is in `app/`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `EXPOSE 8080` do?
:::
- [ ] It publishes port 8080 as soon as a container of the image runs
- [ ] It opens port 8080 in the firewall of the machine that runs it
- [x] It only records that the program listens on 8080
:::explain
`EXPOSE` is documentation stored in the image (`docker image inspect` shows it as `ExposedPorts`). You still publish the
port with `-p` when you run the container. Tools can read the note, and `docker run -P` publishes every exposed port on
random ports, but nothing is published unless you ask.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your folder has a 2 GB `data/` folder. The Dockerfile never copies it: it has only `COPY app/ app/` and
`COPY requirements.txt .`. What does a rule for `data/` in `.dockerignore` still give you?
:::
- [ ] Speed: without the rule, the 2 GB are sent to the builder every time
- [x] Safety: a `COPY . .` that somebody writes later cannot take it along
- [ ] Nothing at all: a rule only works for files that a `COPY` line names
:::explain
BuildKit looks at the `COPY` lines first and sends only what they ask for, so today `data/` stays where it is. (Docker's
old builder, before 2023, did send the whole folder.) The rule protects you from tomorrow's change: one careless `COPY . .`,
and 2 GB would be in the image.
:::
:::

:::step{type=deep-dive title="Go deeper: build options and docker init"}
**Choosing the Dockerfile and context.** `docker build -f other.Dockerfile path/` reads the instructions from another
file and uses `path/` as the context. The context can even be a Git repository's address.

**`--progress=plain`** prints every step's full output (as above); the default is a compact live view that hides
finished steps. When a build fails, the plain output is what you want to read.

**Build checks.** `docker build --check .` runs only BuildKit's checks (like `JSONArgsRecommended`) without building.
A line `# check=error=true` at the top of a Dockerfile makes any warning fail the build, a good rule for a team's CI.

**`docker init`.** On Docker Desktop, `docker init` asks a few questions and writes a Dockerfile, a `.dockerignore`
and a Compose file for you, from templates for Python, Node, Go, Java and others. It is part of Docker Desktop, not
of the open-source engine on this machine, and it is only a starting point: you still need to understand every line,
which is what Part 2 of this course is for.

**Where did the version come from?** `busboard-api:0.1` is only a name. Nothing stops you building a different image
with the same tag tomorrow. Chapter 8 records the real version inside the image, and chapter 20 gives every build a
tag nobody can reuse.
:::

:::step{type=recap}
You can now:

- explain what a Dockerfile, the build context and BuildKit are;
- write a Dockerfile with `FROM`, `WORKDIR`, `COPY`, `RUN`, `EXPOSE` and `CMD`, and build it with `docker build -t`;
- run your own image with nothing but its name;
- read BuildKit's plain output: the context, the steps, the warnings;
- see what a careless `COPY . .` ships (a 120 MB recording and a secret), and keep it out with `.dockerignore`.

Next, chapter 6: change one line of `main.py`, rebuild, and watch pip download every package again. Then make it
take a fraction of a second.
:::
