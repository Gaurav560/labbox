:::step{type=story title="A 1.17 GB arrivals board"}
A new developer joined the Busboard team and changed the Dockerfile. A package would not install on the slim image,
an old guide said "use the full `python` image", and it worked. They also added the tests and their tools (pytest)
to the image, so the tests could run anywhere.

Version 0.5 now takes **1.17 GB** of disk, and more than 400 MB of it must be downloaded, on every display in the city,
to show six lines of arrivals. The image carries a C compiler that the board never uses, and test tools that have no
business on a railway station's screen. Every extra program in an image is also something an attacker can use, and
something a security scanner will flag (chapter 19).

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
`requirements-dev.txt` (pytest, and httpx2, the web client the tests use). Build it as `0.5-fat`. The full Python image is a
420 MB download, so the build takes about a minute the first time:

```bash run
cd /workspace/09-multi-stage
time docker build --progress=plain -t busboard-api:0.5-fat . 2>&1 | grep -E "^#[0-9]+ (\[stage|DONE)"
docker images --format "{{.Repository}}:{{.Tag}}  {{.Size}}" | grep 0.5-fat
```

```text
#1 DONE 0.1s
#2 DONE 0.8s
#3 DONE 0.1s
#4 [stage-0 1/5] FROM docker.io/library/python:3.15@sha256:df4a11766eb1fc814c2c6ee97f40f2b1344721187b8ba625cd4339577823c1c3
#5 DONE 0.5s
#4 [stage-0 1/5] FROM docker.io/library/python:3.15@sha256:df4a11766eb1fc814c2c6ee97f40f2b1344721187b8ba625cd4339577823c1c3
#4 DONE 19.0s
#6 [stage-0 2/5] WORKDIR /app
#6 DONE 0.2s
#7 [stage-0 3/5] COPY requirements.txt requirements-dev.txt ./
#7 DONE 0.3s
#8 [stage-0 4/5] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt -r requirements-dev.txt
#8 DONE 16.0s
#9 [stage-0 5/5] COPY . .
#9 DONE 0.3s
#10 DONE 7.8s

real    0m46.009s
user    0m0.148s
sys     0m0.070s
busboard-api:0.5-fat  1.17GB
```

**1.17 GB**, against 151 MB for chapter 8's image on the slim base. What is in it that the board does not need?

```bash run
docker run --rm busboard-api:0.5-fat sh -c "command -v gcc; command -v make; python -m pytest --version"
```

```text
/usr/bin/gcc
/usr/bin/make
pytest 9.2.0
```

A C compiler, `make`, and pytest 9.2.0. The full `python` image is Debian with the tools for building software: compilers,
headers for many libraries, version control. Those are exactly what you need to **build** some Python packages, and
nothing you need to **run** Busboard.
:::

:::step{type=concept title="Stages"}
A Dockerfile can have several `FROM` lines. Each one starts a new **stage**: a separate image being built, with its
own base. A stage can be named with `AS`, and a later stage can copy files out of an earlier one with
`COPY --from=NAME`.

Here is a small one. The first stage uses Python to write a timetable. The second stage is `busybox`, about 4 MB, and
takes only the finished file:

```bash run
mkdir -p /tmp/timetable && cd /tmp/timetable
cat > Dockerfile <<'END'
FROM python:3.15-slim AS printer
RUN python -c "for hour in range(6, 10): print(f'{hour:02}:15 Airport')" > /timetable.txt

FROM busybox:1.38
COPY --from=printer /timetable.txt /timetable.txt
CMD ["cat", "/timetable.txt"]
END
docker build -q -t timetable:1 .
docker run --rm timetable:1
docker images --format "{{.Repository}}:{{.Tag}}  {{.Size}}" | grep timetable
docker run --rm timetable:1 python --version
```

```text
sha256:b0597d33b7e3e6def98415ae96aec6ca4fd07d2c4fe721574649e8f8cf9dde02
06:15 Airport
07:15 Airport
08:15 Airport
09:15 Airport
timetable:1  4.44MB
docker: Error response from daemon: failed to create task for container: failed to create shim task: OCI runtime create failed: runc create failed: unable to start container process: error during container init: exec: "python": executable file not found in $PATH

Run 'docker run --help' for more information
```

The image you get is **the last stage**. Python wrote the file, and there is no Python in the image. Everything else stays
behind in the first stage and is never shipped. Only what you copy across arrives.

Big rockets work this way. A Saturn V's huge first stage burned for less than three minutes, did its job, and fell away;
only what sat on top went on to the Moon. The builder stage is your first stage.

:::photo{src="/lesson-images/docker/saturn-v-stage-separation.webp" alt="A Saturn V rocket high in a dark blue sky, its upper stages flying on with a bright flame while the spent first stage falls away below" credit="NASA" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AApollo_11_first_stage_separation.jpg"}
Apollo 11's Saturn V dropping its first stage, 16 July 1969, filmed from an aircraft.
:::

:::

:::step{type=try title="Carry installed packages across"}
A file is easy to copy. But what do you copy when `pip` has installed packages? They would lie in many places under
`/usr/local`. The answer is a **virtual environment**: a folder with its own `python` and its own `site-packages`, which
holds exactly the packages you install into it. Copy the folder, and the packages come with it.

`python -m venv FOLDER` makes one. Its programs are in `FOLDER/bin`; when that folder stands first on the `PATH`, `pip`
and `python` are the environment's own. Here is one with a single small package, `six`:

```bash run
mkdir -p /tmp/tools && cd /tmp/tools
cat > Dockerfile <<'END'
FROM python:3.15-slim AS maker
RUN python -m venv /opt/tools
ENV PATH=/opt/tools/bin:$PATH
RUN pip install -q six==1.17.0

FROM python:3.15-slim
COPY --from=maker /opt/tools /opt/tools
END
docker build -q -t tools:1 .
echo "the environment's python:"; docker run --rm tools:1 /opt/tools/bin/python -c "import six; print(six.__version__)"
echo "the image's python:";       docker run --rm tools:1 python -c "import six" 2>&1 | tail -1
```

```text
sha256:559667c68d58ebff617408ad8a10d2fbf79a6191ee09025a62ce759647da4932
the environment's python:
1.17.0
the image's python:
ModuleNotFoundError: No module named 'six'
```

The package arrived, but plain `python` does not see it. The reason is the `PATH`: an `ENV` line belongs to its own stage
and **does not carry over** to the next one. A final stage that should use the environment sets the `PATH` again.

Two rules for this trick:

- the environment must live at **the same path** in both stages, because it remembers its own path;
- both stages need the same Python. `python:3.15` and `python:3.15-slim` have the same official build in `/usr/local`, so
  an environment made in the full image works in the slim one.
:::

:::step{type=try title="A stage that only checks"}
A stage does not have to end up in the image at all. It can be there just to say no. This adds a stage `check` to the
timetable, between the two others, with one `RUN` line. It prints the number of buses, then tests that it is 4:

```bash run
cd /tmp/timetable
cat > Dockerfile <<'END'
FROM python:3.15-slim AS printer
RUN python -c "for hour in range(6, 10): print(f'{hour:02}:15 Airport')" > /timetable.txt

FROM printer AS check
RUN wc -l /timetable.txt; [ "$(wc -l < /timetable.txt)" = 4 ]

FROM busybox:1.38
COPY --from=printer /timetable.txt /timetable.txt
CMD ["cat", "/timetable.txt"]
END
docker build --progress=plain --target check . 2>&1 | grep -E "^#.* [0-9] /timetable.txt$|^ERROR"
sed -i "s/range(6, 10)/range(6, 9)/" Dockerfile
docker build --progress=plain --target check . 2>&1 | grep -E "^#.* [0-9] /timetable.txt$|^ERROR"
echo "and a normal build:"; docker build --progress=plain -t timetable:1 . 2>&1 | grep -E "^#[0-9]+ (\[[a-z0-9-]+ [1-9]|ERROR)"
```

```text
#6 1.129 4 /timetable.txt
#6 0.911 3 /timetable.txt
ERROR: failed to build: failed to solve: process "/bin/sh -c wc -l /timetable.txt; [ \"$(wc -l < /timetable.txt)\" = 4 ]" did not complete successfully: exit code: 1
and a normal build:
#5 [printer 1/2] FROM docker.io/library/python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
#6 [printer 2/2] RUN python -c "for hour in range(6, 9): print(f'{hour:02}:15 Airport')" > /timetable.txt
#7 [stage-2 1/2] FROM docker.io/library/busybox:1.38@sha256:850f8d5ddea5167d5818f023fbbf809d9dcffc9d3c844e597e26b27b401ab7d5
#8 [stage-2 2/2] COPY --from=printer /timetable.txt /timetable.txt
```

`--target check` builds that stage and what it needs, and stops there. The first time there were four buses. Then the
range was made one shorter: three buses, the command ended with exit code 1, and **a `RUN` line that fails stops the
build**. The last build is the normal one. It never ran the check, because BuildKit builds only the stages that the last
stage needs.

| Feature | Command | Use |
|---|---|---|
| build one stage | `docker build --target NAME .` | run the tests, or build a debug image, without building the rest |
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
Rewrite `09-multi-stage/Dockerfile` in two stages (the test stage comes in the next task):

1. **`builder`**, on the full `python:3.15`. It installs `requirements.txt`, and nothing else, into a virtual environment
   at `/opt/venv`. Keep the cache mount for pip from chapter 6.
2. **`runtime`**, on `python:3.15-slim`. It works in `/app`, as before. It gets the finished environment from the builder,
   and from your folder only `app/`: no tests, no requirement files. What describes the image stays as it was in chapter 8:
   the two defaults, the version in its label and its variable, `EXPOSE` and `CMD`. All of that belongs in this stage.

Delete the `small_image` TODO. Build version 0.5.0 and look at the result:

```bash run
cd /workspace/09-multi-stage
time docker build --progress=plain --build-arg VERSION=0.5.0 -t busboard-api:0.5 . 2>&1 | grep -E "^#[0-9]+ (\[[a-z]+ [1-9]|ERROR)"
docker images --format "{{.Repository}}:{{.Tag}}  {{.Size}}" | grep busboard-api:0.5
docker run --rm busboard-api:0.5 sh -c "command -v gcc || echo no gcc; ls /app; which python uvicorn; python -m pytest --version"
```

```text
#5 [builder 1/4] FROM docker.io/library/python:3.15@sha256:df4a11766eb1fc814c2c6ee97f40f2b1344721187b8ba625cd4339577823c1c3
#6 [runtime 1/4] FROM docker.io/library/python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
#8 [builder 2/4] RUN python -m venv /opt/venv
#9 [builder 3/4] COPY requirements.txt .
#10 [builder 4/4] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#11 [runtime 2/4] COPY --from=builder /opt/venv /opt/venv
#12 [runtime 3/4] WORKDIR /app
#13 [runtime 4/4] COPY app/ ./app/

real    0m18.398s
user    0m0.097s
sys     0m0.060s
busboard-api:0.5  154MB
busboard-api:0.5-fat  1.17GB
no gcc
app
/opt/venv/bin/python
/opt/venv/bin/uvicorn
/opt/venv/bin/python: No module named pytest
```

**154 MB instead of 1.17 GB**: 87% smaller, no compiler, no pytest, only `app/` in `/app`, and `python` and `uvicorn`
come from the virtual environment. Check that it still works. (The first line removes a container of an earlier chapter that
still holds port 8080.)

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker rm -f api-05
docker run -d --name api-05 -p 8080:8080 busboard-api:0.5
curl -s --retry 5 --retry-all-errors localhost:8080/health; echo
curl -s localhost:8080/version; echo
docker rm -f api-05
```

```text
66815171cd51472f3de9dca6485158f417aa4ab9bf8887885b8df112410f3522
{"status":"ok"}
{"version":"0.5.0"}
api-05
```

The usual slips:

- **`exec: "uvicorn": executable file not found in $PATH`** when the container starts: the last stage does not have the
  environment's `bin` folder on its `PATH`. The first stage's `ENV` does not count here.
- **The environment lands in another folder.** Then its programs do not start: the first line of `/opt/venv/bin/uvicorn`
  names the `python` of the folder where it was made.

Press **Check**.
:::

:::step{type=task task=test_stage title="Your turn: tests inside the build" file="09-multi-stage/tests/test_arrivals.py" line="1-20"}
Open `09-multi-stage/tests/test_arrivals.py`: three tests that start Busboard's API in memory with FastAPI's
`TestClient` and check `/health`, that all six routes are on the board, and that the next bus always comes before the
one after.

Add a stage named **`test`** between the builder and the runtime. It starts from the builder, because everything the program
needs is installed there already. Give it what is still missing:

- the packages of `requirements-dev.txt` (with the cache mount);
- the whole folder in `/app`, code and tests;
- a value for `BOARD_REFRESH_S`, `5` for example: without one the program refuses to start, and the builder has no defaults.

Its last line runs `pytest -q`. When a test fails, pytest ends with exit code 1, and you have just seen what a build does
then. Delete the `test_stage` TODO. Build only the test stage:

```bash run
cd /workspace/09-multi-stage
docker build --progress=plain --target test . 2>&1 | grep -E "^#[0-9]+ (\[[a-z]+ [1-9]|ERROR)|passed|failed"
```

```text
#4 [builder 1/4] FROM docker.io/library/python:3.15@sha256:df4a11766eb1fc814c2c6ee97f40f2b1344721187b8ba625cd4339577823c1c3
#6 [builder 3/4] COPY requirements.txt .
#7 [builder 2/4] RUN python -m venv /opt/venv
#8 [builder 4/4] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#9 [test 1/5] WORKDIR /app
#10 [test 2/5] COPY requirements-dev.txt .
#11 [test 3/5] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements-dev.txt
#12 [test 4/5] COPY . .
#13 [test 5/5] RUN pytest -q
#13 1.565 3 passed in 0.29s
```

Builder, then test; the runtime stage is not built at all. The step numbers count only what is needed. (Build it a second time
without a change, and the `passed` line is missing: the step comes from the cache, so pytest does not run.)

Now break something on purpose: take route 7 off the board and build the test stage again. The last line puts the route back:

```bash run
cd /workspace/09-multi-stage
cp app/routes.json /tmp/routes.json
sed -i '/"route": "7"/d' app/routes.json
docker build --progress=plain --target test . 2>&1 | grep -E "^#.*( E  |FAILED|passed)|^ERROR"
cp /tmp/routes.json app/routes.json
```

```text
#13 1.654 E       AssertionError: assert ['1', '4', '9', '12', '15'] == ['1', '4', '7...', '12', '15']
#13 1.654 E
#13 1.654 E         At index 2 diff: '9' != '7'
#13 1.654 E         Right contains one more item: '15'
#13 1.654 E         Use -v to get more diff
#13 1.654 FAILED tests/test_arrivals.py::test_every_route_is_on_the_board - AssertionEr...
#13 1.654 1 failed, 2 passed in 0.32s
ERROR: failed to build: failed to solve: process "/bin/sh -c pytest -q" did not complete successfully: exit code: 1
```

A failing test is now a failing build, so a broken Busboard cannot get past this stage. A normal build skips the tests
entirely, because the runtime stage does not need the test stage:

```bash run
cd /workspace/09-multi-stage
docker build --progress=plain --build-arg VERSION=0.5.0 -t busboard-api:0.5 . 2>&1 | grep -E "^#[0-9]+ \[[a-z]+ [1-9]"
```

```text
#5 [runtime 1/4] FROM docker.io/library/python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
#6 [builder 1/4] FROM docker.io/library/python:3.15@sha256:df4a11766eb1fc814c2c6ee97f40f2b1344721187b8ba625cd4339577823c1c3
#8 [builder 2/4] RUN python -m venv /opt/venv
#9 [builder 3/4] COPY requirements.txt .
#10 [builder 4/4] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#11 [runtime 2/4] COPY --from=builder /opt/venv /opt/venv
#12 [runtime 3/4] WORKDIR /app
#13 [runtime 4/4] COPY app/ ./app/
```

No `test` lines at all. (The lines come out of order because BuildKit runs the two stages at the same time.) So the tests
guard you only when somebody builds that stage: before every release, or by a build server on every change.

Check builds `--target test` on a copy of your folder, then plants a missing route and expects the build to fail.

Press **Check**.
:::

:::step{type=try title="Clean up"}
The big image has done its job. Remove it, and look at the disk before and after. Docker keeps every layer in the folder
`/var/lib/docker/overlay2`. You may not look in there yourself, so a small container gets the folder, read-only, and
measures it. The numbers here come from a machine that did only this chapter. After the earlier chapters yours are bigger,
because their images, containers and volumes count too. Look at how the numbers change:

```bash run
docker pull -q busybox:1.38
docker run --rm -v /var/lib/docker/overlay2:/layers:ro busybox:1.38 du -xsh /layers
docker rmi busboard-api:0.5-fat
docker run --rm -v /var/lib/docker/overlay2:/layers:ro busybox:1.38 du -xsh /layers
```

```text
docker.io/library/busybox:1.38
1.4G    /layers
Untagged: busboard-api:0.5-fat
Deleted: sha256:67ed2f709b886a2c3f9caa49a354f86a8aa5e499fdf6f6723c0565870ea94077
1.4G    /layers
```

The name is gone, and the disk is as full as before. Something else still holds those layers. First, there are images
without a name:

```bash run
docker images --filter dangling=true
```

```text
                                                                      i Info →   U  In Use
IMAGE        ID             DISK USAGE   CONTENT SIZE   EXTRA
<untagged>   912f51655290       1.18GB             0B
<untagged>   daa9bfb198d7        123MB             0B
<untagged>   b0597d33b7e3       4.44MB             0B
```

They are called **dangling** images (some versions of Docker print `<none>` for the missing name). Your list is longer if you
built images in earlier chapters. Each one was made on this machine: an older build, whose name moved on to the next build,
or a base image that a build took by its digest. Second,
there is the **build cache**: the layers BuildKit keeps so that the next build is fast. Each has its own command:

```bash run
docker image prune -f | tail -1
docker run --rm -v /var/lib/docker/overlay2:/layers:ro busybox:1.38 du -xsh /layers
docker builder prune -f | tail -1
docker run --rm -v /var/lib/docker/overlay2:/layers:ro busybox:1.38 du -xsh /layers
docker system df
```

```text
Total reclaimed space: 0B
1.4G    /layers
Total:  123.5MB
186.1M  /layers
TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
Images          4         0         171.2MB   43.43MB (25%)
Containers      0         0         0B        0B
Local Volumes   0         0         0B        0B
Build Cache     10        0         43.43MB   0B
```

Look at the `du` lines, not at what the commands say about themselves. Removing the images freed nothing you can see, because the
build cache still used the same layers. Only after `docker builder prune` was the space free. `docker system df` is the summary: what
images, containers, volumes and build cache take, and how much of that nothing uses.

The price is one slow build: the full Python image and the packages must be fetched once more. On build servers, where old
images and cache fill the disk week after week, cleaning up on a schedule is a real job.
:::

:::step{type=try title="Smaller bases: Alpine, distroless, scratch"}
The slim image is not the smallest base there is. At work you will hear three more names: **Alpine**, **distroless** and **scratch**.
What do they save, and what do they cost?

First the saving. How much of an image is the Linux under the program? The lowest layer tells (chapter 2):

```bash run
docker pull -q python:3.15-slim; docker pull -q postgres:19-alpine; docker pull -q hello-world
for i in python:3.15-slim postgres:19-alpine hello-world; do
  echo "$i: $(docker history --format '{{.Size}}' $i | tail -1) of $(docker images --format '{{.Size}}' $i)"
done
```

```text
docker.io/library/python:3.15-slim
docker.io/library/postgres:19-alpine
docker.io/library/hello-world:latest
python:3.15-slim: 79.1MB of 123MB
postgres:19-alpine: 8.46MB of 319MB
hello-world: 10.1kB of 10.1kB
```

- **Debian** lies under Python's slim image. It takes 79 MB.
- **Alpine**, a small Linux made for jobs like this, lies under the Postgres image of chapter 4. It takes 8.5 MB. (The other 310 MB are
  Postgres itself.)
- **Nothing** lies under `hello-world`. Its Dockerfile begins with `FROM scratch`, the empty image, and copies one file of 10 kB into it.
  That is the whole image.

Now the price. Alpine is another Linux, and not every program fits on it. Take a small one from Debian, `date`, and put it into an Alpine
image as a clock. (`COPY --from` takes files from any image, not only from a stage. `ENTRYPOINT []` switches off the start script of the
Postgres image.)

```bash run
mkdir -p /tmp/alpine-clock && cd /tmp/alpine-clock
cat > Dockerfile <<'END'
FROM postgres:19-alpine
COPY --from=python:3.15-slim /usr/bin/date /clock
ENTRYPOINT []
CMD ["/clock", "+%H:%M"]
END
docker build -q -t clock:alpine .
echo "on Debian:"; docker run --rm python:3.15-slim date +%H:%M
echo "on Alpine:"; docker run --rm clock:alpine
docker run --rm clock:alpine ls -l /clock /lib64/ld-linux-x86-64.so.2
```

```text
sha256:74c67c1fa12d1dee8022e5d11a4cb73034d1ec873a84a61e20317cfd5aa73144
on Debian:
16:12
on Alpine:
exec /clock: no such file or directory
ls: /lib64/ld-linux-x86-64.so.2: No such file or directory
-rwxr-xr-x    1 root     root        100808 Jun  4  2025 /clock
```

`no such file or directory`, although `/clock` is there. What is missing is another file. Nearly every program uses the system's **C
library**, the code that opens files, prints text and looks up names. Debian, Ubuntu and Fedora have **glibc**. Alpine has a much smaller
one, **musl**. When a program that was built for glibc starts, it asks for glibc's loader, `ld-linux-x86-64.so.2`. Alpine does not have
it, and Linux says that a file is missing, but not which one. Remember this message. It sends many people the wrong way.

So everything must be built for Alpine. With Python that means the packages: `pip` needs a wheel made for musl. Busboard's packages have
one. PyTorch, TensorFlow and ONNX Runtime had none when this lesson was written (December 2026).

And what does an empty image cost? Try to look inside `hello-world`:

```bash run
docker run --rm --entrypoint sh hello-world
```

```text
docker: Error response from daemon: failed to create task for container: failed to create shim task: OCI runtime create failed: runc create failed: unable to start container process: error during container init: exec: "sh": executable file not found in $PATH

Run 'docker run --help' for more information
```

There is no shell, no `ls`, no package manager, no certificates for HTTPS. The program has to bring everything along in its one file. Go,
Rust and C can build such a program. Python cannot: it needs its interpreter and hundreds of files around it.

**Distroless** images lie in between. They hold only what a program needs around it: certificates, time zones, Debian's C library, and if you
like Python, Java or Node as well. No shell and no package manager. Google publishes them (the smallest, `gcr.io/distroless/static-debian13`,
is about 2 MB), and Docker's Hardened Images, free since December 2025, follow the same idea. Less in the image is less to repair
(chapter 19 counts it) and less for an intruder to use. To look inside such a container you bring your own tools, as in chapter 3: a busybox
container with `--network container:NAME` or `--pid container:NAME`. (This machine reaches only Docker Hub, so try Google's images on your
own computer.)

| Base | Its own size | What it costs you | Good for |
|---|---|---|---|
| Debian slim | 79 MB | the size | your own programs, as long as you have no reason for another one: everything fits |
| Alpine | 8.5 MB | musl: programs and packages must be made for it | ready images that their makers build and test on it, like the Postgres, Redis and nginx of this course |
| distroless | from 2 MB | no shell, no package manager | the image you ship, when the team can work without a shell |
| scratch | nothing | everything is missing, even the C library | one program that carries all it needs in one file |

Busboard stays on slim. Alpine would save about 70 MB on each server, and only once, because all images on the same base share its layer
(chapter 2). For that, nobody at Varunpur City Bus wants to read `no such file or directory` at night.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In a multi-stage Dockerfile, which stage becomes the image when you run `docker build -t busboard-api:0.5 .`?
:::
- [ ] The first stage, because the others are built on it
- [ ] All stages, joined together
- [x] The last stage
:::explain
Earlier stages are tools for building the last one. Only what the last stage copies from them ends up in the image. With
`--target NAME` you can ask for another stage.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the runtime stage copy only `app/` instead of `COPY . .`?
:::
- [x] The image should hold only what runs
- [ ] `COPY . .` is not allowed in a stage that has a base image of its own
- [ ] The builder has copied everything else already
:::explain
Ship what runs, nothing more: the image is smaller, and there is less in it that can go wrong or be attacked. The test stage
gets the whole folder because it needs the tests; the runtime gets only the program.
:::
:::

:::step{type=deep-dive title="Go deeper: wheels, compiled languages and debug images"}
**Building wheels.** When a package really must be compiled, the builder stage is where it happens: the full image has
the compiler, and `pip wheel` or `pip install` into the virtual environment produces the compiled result, which the
runtime stage copies. The compiler never ships.

**Compiled languages gain most.** A Go program can be built in a `golang` stage and copied, as one file, into an image
`FROM scratch`: published examples go from over 800 MB to under 10 MB. Java builds with Maven in one stage and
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
- find dangling images, and free the disk with `docker image prune` and `docker builder prune`;
- choose between slim, Alpine, distroless and scratch, and say what each of them costs.

Part 2 is done: Busboard has a small, tested, versioned image that stops cleanly. Next, Part 3 and chapter 10: more
than one container. Busboard's API meets Postgres and Redis on a network of their own.
:::
