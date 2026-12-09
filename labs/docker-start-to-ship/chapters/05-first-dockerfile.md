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
fastapi==0.166.0
uvicorn==0.56.0
```

Look at what else is in the folder:

```bash run
cd /workspace/05-first-dockerfile && ls -la && du -sh recordings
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
| `FROM` | `FROM python:3.15-slim` | the base image to start from; every image starts from another (or from `scratch`, empty) |
| `WORKDIR` | `WORKDIR /app` | the working folder for the next instructions and for the container; created if missing |
| `COPY` | `COPY . .` | copy files from the **build context** (your folder) into the image (here into `/app`) |
| `RUN` | `RUN pip install --no-cache-dir -r requirements.txt` | run a command while building, and keep the files it changed as a new layer |
| `EXPOSE` | `EXPOSE 8080` | note which port the program listens on (documentation only: it publishes nothing) |
| `CMD` | `CMD uvicorn app.main:app --host 0.0.0.0 --port 8080` | the default command a container from this image runs |

Like a production line, the instructions run one after another, each working on what the previous one left behind,
and each step's result is kept: every `COPY` and `RUN` becomes one layer of the finished image (chapter 2).

Workers at Ford's Highland Park plant in 1913 assembling magnetos on one of the first moving lines: every worker does
one step, always in the same order, on what the worker before them finished.

:::photo{src="/lesson-images/docker/assembly-line-1913.webp" alt="A long row of men in caps and aprons standing at a waist-high moving line, each fitting parts onto round metal flywheels that pass in front of them, with bins of small parts below" credit="Unknown author, Ford Motor Company" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AFord_assembly_line_-_1913_%28restored%29.jpg"}
The flywheel magneto line at Ford's Highland Park plant, 1913.
:::

Two words you will see everywhere:

- The **build context** is the folder you give `docker build` (usually `.`, the current folder). The whole folder is
  sent to the builder before any instruction runs, and `COPY` can only copy from it.
- **BuildKit** is Docker's builder. It became the default in Docker Engine 23.0 (2023); the older builder is
  deprecated. Its output is the numbered steps (`#1`, `#2`, ...) you are about to read.

`pip install --no-cache-dir` tells pip not to keep its download cache inside the image: the cache is useless in a
finished image and only makes it bigger.
:::

:::step{type=predict title="Guess first"}
:::question
The folder has a 120 MB `recordings/` folder and a `.env` file, and the Dockerfile says `COPY . .`. You build the
image. Where do the recordings and the token end up?
:::
- [ ] Nowhere: Docker only copies source code
- [x] Inside the image: `COPY . .` copies everything in the build context, and the context is the whole folder
- [ ] Only in the build cache, never in the image
:::explain
Docker has no idea which files are code. `.` means everything. The next steps show the cost in seconds, megabytes and
one leaked secret.
:::
:::

:::step{type=task task=build_api title="Your turn: write the Dockerfile and build it" file="05-first-dockerfile/Dockerfile" line="1-4"}
In `05-first-dockerfile/Dockerfile`, replace the TODO lines with six instructions, in this order:

1. start from `python:3.15-slim`;
2. work in `/app`;
3. copy the whole build context into it;
4. install the requirements with pip, without its cache;
5. note that the program listens on 8080;
6. start it with `uvicorn app.main:app --host 0.0.0.0 --port 8080`.

Every line is in the table above. Build it with `docker build`: `-t` gives the image a name and tag, and the last
argument is the build context:

```bash run
cd /workspace/05-first-dockerfile
time docker build -t busboard-api:0.1 .
```

Leave `.dockerignore` as it is for now. Before running it, retire the prototype: `board-proto` from chapter 0 still
holds port 8080 (its restart policy even brings it back when the machine restarts), and two containers cannot publish
the same port. The API takes over the board from now on:

```bash run
docker rm -f board-proto
```

Then run the image you made, with nothing but its name:

```bash run
docker run -d --name api-try -p 8080:8080 busboard-api:0.1 >/dev/null
sleep 2; curl -s localhost:8080/health; echo
curl -s localhost:8080/api/arrivals | head -c 90; echo
docker logs api-try
docker rm -f api-try >/dev/null
```

```text
{"status":"ok"}
{"city":"Varunpur","updated":"03:31:34","served_by":"1370fd326d4d","routes":[{"route":"1",
INFO:     Started server process [67]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
INFO:     10.250.0.1:52878 - "GET /health HTTP/1.1" 200 OK
INFO:     10.250.0.1:52888 - "GET /api/arrivals HTTP/1.1" 200 OK
```

No mounted folder, no long command: the image carries Busboard. Keep `Started server process [67]` in mind; chapter 7
asks why it is not process 1.

The usual slips:

- **`ERROR: failed to solve: ... "/requirements.txt": not found`**: you ran `docker build` from another folder, so
  the context did not contain it. Run it from `05-first-dockerfile`, or give the folder as the last argument.
- **`--host 127.0.0.1`** (or no `--host`, which means the same for uvicorn): the container runs but nobody outside
  can reach it, exactly board-broken-2 from chapter 3.
- **`Bind for 0.0.0.0:8080 failed: port is already allocated`**: another container (the old `board-proto`) still
  publishes 8080. `docker ps` shows which; remove it.

Press **Check**.
:::

:::step{type=try title="Read the build"}
Read what BuildKit printed. This is the build with a small context (the next task's result), with the progress lines
of the download cut:

```text
#0 building with "default" instance using docker driver

#1 [internal] load build definition from Dockerfile
#1 transferring dockerfile: 237B done
#1 DONE 0.0s

#2 [internal] load metadata for docker.io/library/python:3.15-slim
#2 DONE 1.5s

#3 [internal] load .dockerignore
#3 transferring context: 148B done
#3 DONE 0.0s

#4 [internal] load build context
#4 transferring context: 3.37kB done
#4 DONE 0.0s

#5 [1/4] FROM docker.io/library/python:3.15-slim@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381
...
#5 DONE 12.7s

#6 [2/4] WORKDIR /app
#6 DONE 0.1s

#7 [3/4] COPY . .
#7 DONE 0.0s

#8 [4/4] RUN pip install --no-cache-dir -r requirements.txt
#8 1.308 Collecting fastapi==0.166.0 (from -r requirements.txt (line 1))
...
#8 3.504 Successfully installed annotated-doc-0.0.7 annotated-types-0.8.0 anyio-4.16.0 click-8.5.1 fastapi-0.166.0 h11-0.16.0 idna-3.21 opentelemetry-api-1.46.1 pydantic-2.14.4 pydantic-core-2.50.5 starlette-1.10.0 typing-extensions-4.16.0 typing-inspection-0.4.5 uvicorn-0.56.0
#8 3.504 WARNING: Running pip as the 'root' user can result in broken permissions and conflicting behaviour with the system package manager, possibly rendering your system unusable. It is recommended to use a virtual environment instead: https://pip.pypa.io/warnings/venv. Use the --root-user-action option if you know what you are doing and want to suppress this warning.
#8 DONE 3.6s

#9 exporting to image
#9 exporting layers 0.1s done
#9 writing image sha256:1fe578f7bb3817a358fbb6375b459ef9a44544267bfd27afd26d5dbaa39410bc done
#9 naming to docker.io/library/busboard-api:0.1 done
#9 DONE 0.1s

 1 warning found (use docker --debug to expand):
 - JSONArgsRecommended: JSON arguments recommended for CMD to prevent unintended behavior related to OS signals (line 7)
```

What each step tells you:

- **#2** looks up which image `python:3.15-slim` means right now, and **#5** shows the answer as a digest: BuildKit
  pins the base for you during each build (chapter 2).
- **#3 and #4** send the `.dockerignore` file and then the **build context** to the builder. Watch #4's size.
- **#6 to #8** are your instructions, numbered `[2/4]` to `[4/4]` (`EXPOSE` and `CMD` change only the description, so
  they are not steps). Lines in `#8` start with the seconds since that step began.
- pip asked for two packages and installed fourteen: FastAPI's and uvicorn's own dependencies, at whatever versions
  were newest that day. Chapter 9 pins all of them.
- Two warnings: pip runs as **root** (chapter 17 fixes that), and BuildKit's own **build check** `JSONArgsRecommended`
  about the `CMD` line (chapter 7 explains the signals it means).
:::

:::step{type=try title="What did the build ship?"}
Now the price of `COPY . .` with no `.dockerignore`. Build output, the two context lines only (with no `.dockerignore`
rules yet):

```bash run
cd /workspace/05-first-dockerfile
time docker build --progress=plain -t busboard-api:0.1 . 2>&1 | grep -E "transferring context|naming to"
```

```text
#3 transferring context: 176B done
#4 transferring context: 125.86MB 0.3s done
#9 naming to docker.io/library/busboard-api:0.1 done
```

**126 MB** sent to the builder for a program of a few kilobytes. Here the builder is on the same machine, so it took
0.3 seconds; when the builder is on another machine (a build service, a CI runner, a remote Docker), every build sends
it all over the network. And because of `COPY . .`, it did not stay in the context:

```bash run
docker run --rm busboard-api:0.1 cat .env
docker run --rm busboard-api:0.1 du -sh /app/recordings
docker images busboard-api
```

```text
# The live GPS feed's token. Never ship this file inside an image.
FEED_TOKEN=vcb-feed-7Qm2x9Lp4
121M	/app/recordings
IMAGE              ID             DISK USAGE   CONTENT SIZE   EXTRA
busboard-api:0.1   8d19909e928d        301MB             0B
```

The feed token is in the image. Anyone who can pull `busboard-api:0.1` (a colleague, a contractor, an attacker who
reads your registry) can read it. And the image is 301 MB instead of 175, because it carries a month of GPS pings to
every display in the city.
:::

:::step{type=concept title=".dockerignore"}
A `.dockerignore` file in the build context lists what **never** goes to the builder, one pattern per line, the same
style as `.gitignore`:

```text
# Never sent to the build: big data, secrets, Python's cache, git.
recordings/
.env
__pycache__/
*.pyc
.git
```

| Pattern | Matches |
|---|---|
| `recordings/` | the folder and everything in it |
| `.env` | that file at the top of the context |
| `*.pyc` | every file ending in `.pyc` at the top level |
| `**/*.pyc` | the same, in any folder (`**` matches any number of folders) |
| `!keep.txt` | an exception: send this even if a rule above excluded it |

Because the ignored files never reach the builder, no instruction can copy them by accident, and the context stays
small. Think of it as the guest list for the build: everything else waits outside.

It is a safety net, not the only safeguard. A `.env` file should still never be in a project folder that is shared,
and a real token belongs in a secret store (chapter 18).
:::

:::step{type=task task=dockerignore title="Your turn: a .dockerignore" file="05-first-dockerfile/.dockerignore" line="1-2"}
In `05-first-dockerfile/.dockerignore`, replace the TODO lines with rules that keep out the GPS recordings, the
`.env` file and Python's cache folders and files. Then **build `busboard-api:0.1` again**, so the image no longer
contains them:

```bash run
cd /workspace/05-first-dockerfile
docker build --progress=plain -t busboard-api:0.1 . 2>&1 | grep "transferring context"
docker run --rm busboard-api:0.1 ls -a /app
docker images busboard-api
```

```text
#3 transferring context: 148B done
#5 transferring context: 188B done
.
..
.dockerignore
Dockerfile
app
requirements.txt
IMAGE              ID             DISK USAGE   CONTENT SIZE   EXTRA
busboard-api:0.1   799c18d961e2        175MB             0B
```

No `.env`, no recordings, 175 MB instead of 301. (`Dockerfile` and `.dockerignore` are small and harmless in the
image; you may ignore them too.)

Why only **188 bytes** of context? BuildKit remembers the context of the previous build and sends only the files
that changed since; here that was the new `.dockerignore`. The very first build of this folder with these rules
sends the whole (now small) context: 3.37 kB, as in "Read the build" above. So the context size a rebuild prints is
not a fair measure of what you ignore. Check measures it properly: it sends your folder to a fresh build and looks
at what arrives.

The usual slips:

- **Not building again.** `.dockerignore` affects the next build, not images already built. Check builds your folder
  to measure the context, and then looks inside `busboard-api:0.1` itself.
- **`/recordings`** with a leading slash works too (patterns are relative to the context); `recordings` without a
  slash also matches a file of that name. Both are fine here.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
What does `EXPOSE 8080` do?
:::
- [ ] It publishes port 8080 when the container runs
- [x] It only records that the program listens on 8080; you still publish it with `-p` when you run the container
- [ ] It opens port 8080 in the firewall
:::explain
`EXPOSE` is documentation stored in the image (`docker image inspect` shows it as `ExposedPorts`). Tools can read it,
and `docker run -P` publishes every exposed port on random ports, but nothing is published unless you ask.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your folder has a 2 GB `data/` folder that the Dockerfile never copies (it copies only `app/` and
`requirements.txt`). Is a `.dockerignore` rule for `data/` still useful?
:::
- [ ] No: files that are not copied cost nothing
- [x] Yes: without it, the whole 2 GB is sent as build context on every build, even though no instruction uses it
- [ ] Only on Windows
:::explain
The context is sent before the first instruction runs, so the builder cannot know what you will copy. Ignoring
`data/` makes every build start faster, and keeps it out of any future `COPY . .`.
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
