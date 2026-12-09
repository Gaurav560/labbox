:::step{type=story title="A 1.18 GB arrivals board"}
A new developer joined the Busboard team and changed the Dockerfile. A package would not install on the slim image,
an old guide said "use the full `python` image", and it worked. They also added the tests and their tools (pytest)
to the image, so the tests could run anywhere.

Version 0.5 now weighs **1.18 GB**. Every display in the city downloads 1.18 GB to show six lines of arrivals. The
image carries a C compiler that the board never uses, and test tools that have no business on a railway station's
screen. Every extra program in an image is also something an attacker can use, and something a security scanner
will flag (chapter 19).

The developer had two good reasons (a compiler to build packages, tests to check every build) and one bad result.
**Multi-stage builds** keep both reasons and drop the result: build with every tool you need, test, and ship only
what the program needs to run.

:::mission
Measure the single-stage image, then split it into three stages: a builder with the full Python image, a test stage
that runs the tests inside the build, and a slim runtime that ships only what runs.
:::
:::

:::step{type=try title="Weigh the single-stage image" file="09-multi-stage/Dockerfile" line="6-16"}
Open `09-multi-stage/Dockerfile`: one stage on `python:3.15`, installing both `requirements.txt` and
`requirements-dev.txt` (pytest and httpx, which the tests need). Build it as `0.5-fat`. The full Python image is a 405
MB download, so this takes a minute the first time:

```bash run
cd /workspace/09-multi-stage
time docker build -q -t busboard-api:0.5-fat . >/dev/null
docker images --format "table {{.Repository}}:{{.Tag}}\t{{.Size}}" | grep -E "python|busboard"
```

```text
real	0m50.477s
busboard-api:0.5-fat   1.18GB
```

**1.18 GB**, against 175 MB for chapter 5's image on the slim base. What is in it that the board does not need?

```bash run
docker run --rm busboard-api:0.5-fat sh -c "command -v gcc make; python -c \"import pytest; print(pytest.__version__)\""
```

```text
/usr/bin/gcc
9.2.0
```

A C compiler, and pytest 9.2.0. The full `python` image is Debian with the tools for building software: compilers,
headers for many libraries, version control. Those are exactly what you need to **build** some Python packages, and
nothing you need to **run** Busboard.
:::

:::step{type=concept title="Stages"}
A Dockerfile can have several `FROM` lines. Each one starts a new **stage**: a separate image being built, with its
own base. A stage can be named with `AS`, and a later stage can copy files out of an earlier one with
`COPY --from=NAME`:

```dockerfile
FROM python:3.15 AS builder          # stage 1: every tool
RUN python -m venv /opt/venv
...

FROM python:3.15-slim AS runtime     # stage 2: a fresh, small base
COPY --from=builder /opt/venv /opt/venv
```

The image you get is **the last stage**. Everything else (the full Python image, the compiler, pip's work) stays
behind in the builder stage and is never shipped. Only what you copy across arrives.

Rockets have worked this way since the 1960s. A Saturn V's huge first stage burned for less than three minutes, did its job, and fell away; only what sat on top went on to the Moon. The builder stage is your first stage.

:::photo{src="/lesson-images/docker/saturn-v-stage-separation.webp" alt="A Saturn V rocket high in a dark blue sky, its upper stages flying on with a bright flame while the spent first stage falls away below" credit="NASA" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AApollo_11_first_stage_separation.jpg"}
Apollo 11's Saturn V dropping its first stage, 16 July 1969, filmed from an aircraft.
:::

What to copy across: a **virtual environment** (`python -m venv /opt/venv`) is a folder with its own `python` and
`site-packages`, holding exactly the installed packages. Put `/opt/venv/bin` first on the `PATH` (`ENV
PATH=/opt/venv/bin:$PATH`) and `pip install` fills it; copy the folder and the packages come with it. Both stages use
the official Python 3.15 build in `/usr/local`, so the environment works in either.

Two more things make stages powerful:

| Feature | Command | Use |
|---|---|---|
| build one stage | `docker build --target test .` | run the tests, or build a debug image, without building the rest |
| BuildKit skips unused stages | a plain `docker build .` builds only the stages the last stage needs | the test stage costs nothing in a normal build |

So a single Dockerfile can describe how to build, how to test and how to run, and each command builds only what it
asks for.
:::

:::step{type=history title="Before multi-stage builds"}
:::before{title="Two Dockerfiles and a script"}
Until 2017, teams that wanted small images used the "builder pattern": one Dockerfile with every tool built the
program, a shell script copied the result out of a container onto the build machine, and a second Dockerfile copied
it into a small image. Three files to keep in step, and plenty of ways to get them out of step.
:::

Docker 17.05, released in May 2017, added multi-stage builds: several `FROM` lines in one file and `COPY --from`.
BuildKit, which became the default builder in 2023, added the part that makes stages cheap: it works out which
stages the target needs and builds only those, independent stages at the same time.

:::solved
**One file, every stage.** The build machine needs every tool; the running image needs none of them. Multi-stage
builds let one Dockerfile say both.
:::
:::

:::step{type=task task=small_image title="Your turn: a builder and a slim runtime" file="09-multi-stage/Dockerfile" line="1-16"}
Rewrite `09-multi-stage/Dockerfile` into two stages (the test stage comes in the next task):

1. **builder**, `FROM python:3.15 AS builder`: create a virtual environment at `/opt/venv`, put `/opt/venv/bin` first
   on the `PATH`, copy `requirements.txt` and install it (keep the pip cache mount from chapter 6).
2. **runtime**, `FROM python:3.15-slim AS runtime`: copy `/opt/venv` from the builder, put it on the `PATH` again (an
   `ENV` does not carry over between stages), work in `/app`, copy only the `app/` folder, then the `ENV` defaults,
   the `ARG VERSION`, `LABEL` and `ENV BUSBOARD_VERSION`, `EXPOSE` and `CMD` from chapter 8.

Delete the `small_image` TODO. Build version 0.5.0 and compare:

```bash run
cd /workspace/09-multi-stage
time docker build -q --build-arg VERSION=0.5.0 -t busboard-api:0.5 . >/dev/null
docker images --format "table {{.Repository}}:{{.Tag}}\t{{.Size}}" | grep busboard-api:0.5
docker run --rm busboard-api:0.5 sh -c "command -v gcc || echo no gcc; python -c \"import pytest\" 2>&1 | tail -1; ls /app; which python uvicorn"
```

```text
real	0m8.292s
busboard-api:0.5       178MB
busboard-api:0.5-fat   1.18GB
no gcc
ModuleNotFoundError: No module named 'pytest'
app
/opt/venv/bin/python
/opt/venv/bin/uvicorn
```

**178 MB instead of 1.18 GB**: 85% smaller, no compiler, no pytest, only `app/` in `/app`, and `python` and `uvicorn`
come from the virtual environment. Check that it still works:

```bash run
docker run -d --name api-05 -p 8080:8080 busboard-api:0.5 >/dev/null; sleep 2
curl -s localhost:8080/health; echo; curl -s localhost:8080/version; echo; docker rm -f api-05 >/dev/null
```

```text
{"status":"ok"}
{"version":"0.5.0"}
```

The usual slips:

- **`uvicorn: executable file not found`** when the container starts: the runtime stage has no `ENV
  PATH=/opt/venv/bin:$PATH`, so it looks for `uvicorn` in the wrong places.
- **`COPY --from=builder`** to a different path than `/opt/venv`. A virtual environment remembers its own path; it
  must live at the same path in both stages.

Press **Check**.
:::

:::step{type=task task=test_stage title="Your turn: tests inside the build" file="09-multi-stage/tests/test_arrivals.py" line="1-20"}
Open `09-multi-stage/tests/test_arrivals.py`: three tests that start Busboard's API in memory with FastAPI's
`TestClient` and check `/health`, that all six routes are on the board, and that the next bus always comes before the
one after.

Add a **test** stage between the builder and the runtime:

1. `FROM builder AS test` (it starts from everything the builder made);
2. work in `/app`, copy `requirements-dev.txt` and install it (with the cache mount);
3. copy the whole folder (code and tests);
4. set `BOARD_REFRESH_S=5` (the app needs it to start, and the builder stage has no `ENV` defaults);
5. `RUN pytest -q`.

Delete the `test_stage` TODO. Run only the test stage:

```bash run
cd /workspace/09-multi-stage
docker build --progress=plain --target test . 2>&1 | grep -E "^#[0-9]+ \[|pytest -q|passed|failed" | grep -v "^#[0-9]* \[internal\]"
```

```text
#4 [builder 1/4] FROM docker.io/library/python:3.15@sha256:53c23e1694e2079144ccbbf3906a1a0738c9ee86afbd16cf82196aa4275f2a5e
#6 [builder 2/4] RUN python -m venv /opt/venv
#7 [builder 3/4] COPY requirements.txt .
#8 [builder 4/4] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#9 [test 1/5] WORKDIR /app
#10 [test 2/5] COPY requirements-dev.txt .
#11 [test 3/5] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements-dev.txt
#12 [test 4/5] COPY . .
#13 [test 5/5] RUN pytest -q
#13 0.777 3 passed, 1 warning in 0.16s
```

Builder, then test; the runtime stage is not built at all. Now break something on purpose: remove route 15 from
`app/routes.json` and build the test stage again. The build stops:

```text
#13 0.784 E       AssertionError: assert ['1', '4', '7', '9', '12'] == ['1', '4', '7...', '12', '15']
#13 0.784 E         
#13 0.784 E         Right contains one more item: '15'
#13 0.784 E         Use -v to get more diff
#13 0.784 FAILED tests/test_arrivals.py::test_every_route_is_on_the_board - AssertionEr...
#13 0.784 1 failed, 2 passed, 1 warning in 0.17s
ERROR: failed to build: failed to solve: process "/bin/sh -c pytest -q" did not complete successfully: exit code: 1
```

A failing test is now a failing build, so a broken Busboard can never become an image. Put the route back. And a
normal build skips the tests entirely, because the runtime stage does not need the test stage:

```bash run
docker build --progress=plain -t busboard-api:0.5 . 2>&1 | grep -E "^#[0-9]+ \[(builder|test|runtime)"
```

```text
#5 [builder 1/4] FROM docker.io/library/python:3.15@sha256:53c23e1694e2079144ccbbf3906a1a0738c9ee86afbd16cf82196aa4275f2a5e
#6 [runtime 1/4] FROM docker.io/library/python:3.15-slim@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381
#8 [builder 2/4] RUN python -m venv /opt/venv
#9 [builder 4/4] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#10 [runtime 3/4] WORKDIR /app
#11 [runtime 2/4] COPY --from=builder /opt/venv /opt/venv
#12 [builder 3/4] COPY requirements.txt .
#13 [runtime 4/4] COPY app/ ./app/
```

No `test` lines at all. (The lines come out of order because BuildKit runs the two stages at the same time.) Check
builds `--target test` on a copy of your folder, then plants a missing route and expects the build to fail.

Press **Check**.
:::

:::step{type=try title="Clean up"}
The full Python image and the 1.18 GB build are still on this machine. `docker system df` shows what Docker's
images, containers, volumes and build cache take:

```bash run
docker rmi busboard-api:0.5-fat >/dev/null
docker images -a --format "table {{.Repository}}:{{.Tag}}\t{{.ID}}\t{{.Size}}"
```

```text
REPOSITORY:TAG     IMAGE ID       SIZE
busboard-api:0.5   54ed830ba64b   178MB
<none>:<none>      c0005104ef71   178MB
<none>:<none>      fc49884259dd   1.19GB
```

`<none>:<none>` images have no name: older builds whose tag moved on to a newer image, and the base the builder stage
pulled by digest. They are called **dangling** images, and `docker image prune` removes them:

```bash run
docker image prune -f | tail -1; docker system df | head -2
```

```text
Total reclaimed space: 0B
TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
Images          1         0         177.9MB   177.9MB (100%)
```

One image left, 178 MB. (prune printed 0B here, but `docker system df` shows what it freed: images went from about
1.4 GB to 178 MB. Trust `docker system df`.) The full Python image comes back from the shared cache in seconds the next time the builder stage
needs it. On build servers, cleaning up on a schedule is a real job: unused images and build cache fill disks.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In a multi-stage Dockerfile, which stage becomes the image when you run `docker build -t busboard-api:0.5 .`?
:::
- [ ] The first stage
- [ ] All stages, joined together
- [x] The last stage, unless `--target` names another one
:::explain
Earlier stages are tools for building the last one. Only what the last stage copies from them ends up in the image.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the runtime stage copy only `app/` instead of `COPY . .`?
:::
- [ ] `COPY . .` is not allowed in a runtime stage
- [x] The tests and their requirements are not needed to run, so they stay out of the shipped image; the image is smaller and has less in it to go wrong
- [ ] It makes the build faster
:::explain
Ship what runs, nothing more. The test stage gets the whole folder because it needs the tests; the runtime gets only
the program.
:::
:::

:::step{type=deep-dive title="Go deeper: wheels, distroless and other languages"}
**Building wheels.** When a package really must be compiled, the builder stage is where it happens: the full image has
the compiler, and `pip wheel` or `pip install` into the virtual environment produces the compiled result, which the
runtime stage copies. The compiler never ships.

**Even smaller bases.** "Distroless" images (Google's, published on its own registry) and Docker Hardened Images
(free since December 2025) contain the language runtime and almost nothing else: no shell, no package manager. They
shrink the image and the list of known vulnerabilities further, at the cost of having no shell to debug with (the
chapter 3 sidecar tricks still work). Chapter 19 measures what a smaller base does to a vulnerability scan.

**Compiled languages gain most.** A Go program can be built in a `golang` stage and copied, as one file, into an image
`FROM scratch` (empty): published examples go from over 800 MB to under 10 MB. Java builds with Maven in one stage and
runs on a JRE-only image in the next.

**Debug images.** A stage named `debug`, built on the runtime with a few tools added, gives you `docker build --target
debug` when you need it, from the same Dockerfile, without putting the tools in the image you ship.
:::

:::step{type=recap}
You can now:

- explain why an image built with every tool is too big and has too much in it;
- write a multi-stage Dockerfile with named stages and `COPY --from`;
- move installed Python packages between stages with a virtual environment;
- run tests inside the build with a test stage and `--target`, so a failing test fails the build;
- explain why a normal build skips stages it does not need;
- find and remove dangling images with `docker images -a` and `docker image prune`.

Part 2 is done: Busboard has a small, tested, versioned image that stops cleanly. Next, Part 3 and chapter 10: more
than one container. Busboard's API meets Postgres and Redis on a network of their own.
:::
