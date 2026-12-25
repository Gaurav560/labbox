:::step{type=story title="Why does a one-line change take so long?"}
Varunpur City Bus wants a small change: show the night routes on the board. One line of `app/main.py`. You make the
change, rebuild `busboard-api`, and wait while pip downloads FastAPI, uvicorn and twelve other packages again, exactly
the same versions as last time.

On your machine it is a few seconds. On a team's build server, with a bigger app and a few hundred packages, it is
minutes on every change, many times a day, for every developer.

Docker has a **build cache**: it can reuse the result of any instruction it has already run, if nothing that
instruction depends on has changed. Today you learn exactly what "depends on" means, and order the Dockerfile so that
a code change rebuilds only what it must.

:::mission
Watch a one-line change reinstall every package, fix the order so it takes half a second, then give pip a cache that
survives even a change to the requirements.
:::
:::

:::step{type=predict title="Guess first" file="06-layer-cache/Dockerfile" line="1-9"}
:::question
`06-layer-cache/Dockerfile` copies the whole folder (`COPY . .`), then runs `pip install`. You build it, change one
line in `app/main.py`, and build again. What does Docker reuse?
:::
- [ ] Everything except the one line you changed in `app/main.py`
- [x] Only the steps that come before `COPY . .`
- [ ] The pip step, because the list of packages did not change
:::explain
The cache works step by step, from the top. The copy has to run again, because one of its files changed. Every step after
it must run again too, pip included, because each step builds on the result of the one before. The next step shows it.
:::
:::

:::step{type=try title="The slow rebuild"}
Build version 0.2 once, change a line (a comment is enough), and build again, showing only the step lines. The first build
is quiet (`-q`) and may take half a minute; it prints only the image's ID at the end:

```bash run
cd /workspace/06-layer-cache
docker build -q -t busboard-api:0.2 .
echo "# serve the night routes too" >> app/main.py
time docker build --progress=plain -t busboard-api:0.2 . 2>&1 | grep -E "^#[0-9]+ (\[|CACHED|DONE)"
```

```text
sha256:2a5beda5eac386cb22f2ae39c1dc9b786b744aa2d7dde3bfabb2ef14167376e9
#1 [internal] load build definition from Dockerfile
#1 DONE 0.1s
#2 [internal] load metadata for docker.io/library/python:3.15-slim
#2 DONE 0.0s
#3 [internal] load .dockerignore
#3 DONE 0.0s
#4 [1/4] FROM docker.io/library/python:3.15-slim
#4 DONE 0.0s
#5 [internal] load build context
#5 DONE 0.0s
#6 [2/4] WORKDIR /app
#6 CACHED
#7 [3/4] COPY . .
#7 DONE 0.1s
#8 [4/4] RUN pip install --no-cache-dir -r requirements.txt
#8 DONE 6.7s
#9 DONE 0.8s

real    0m8.454s
user    0m0.085s
sys     0m0.040s
```

`WORKDIR` says **CACHED**: reused. `COPY . .` ran again, because one of the files it copies changed. And so pip ran
again (6.7 seconds), although `requirements.txt` was exactly the same.

:::

:::step{type=concept title="How the cache decides"}
For every instruction, BuildKit computes a **cache key** from everything that instruction depends on, and looks for a
stored result with the same key:

| Instruction | Its key includes |
|---|---|
| `FROM` | the base image's digest |
| `RUN` | the result of the step before it, and the exact text of the command |
| `COPY` / `ADD` | the result of the step before it, and a hash of **every file it copies**: its contents, name and permissions, not its date |
| `ENV`, `WORKDIR`, ... | the result of the step before it, and the instruction's text |

Two rules follow:

1. **A `COPY` is reused only if none of its files changed.** `COPY . .` copies everything, so any change anywhere
   in the context breaks it.
2. **Once a step is rebuilt, every step after it is rebuilt**, because its key includes the result of the step before.
   The cache is a chain, and a change breaks every link below it.

:::diagram{name="docker-cache"}
A one-line code change, with pip's step ordered before the code: only the last steps run again.
:::

`RUN` keys only on the command's text, not on what the command does. A `RUN` that reads a file does not know whether that
file changed. That is decided by the `COPY` that put the file there, one step earlier.
:::

:::step{type=try title="A slow step that stays cached"}
Here is a tiny image with one slow step (`sleep 5` plays the part of a long job). It sorts the names of the stops, and it
also carries a notice that changes all the time:

```bash run
mkdir -p /tmp/print && cd /tmp/print
printf 'Old Fort\nClock Tower\nLake Road\n' > stops.txt; echo "No delays today." > notice.txt
cat > Dockerfile <<'END'
FROM busybox:1.38
WORKDIR /srv
COPY stops.txt .
RUN sleep 5; sort stops.txt > sorted.txt
COPY notice.txt .
END
docker build -q -t print:1 .
echo "Route 7 runs ten minutes late." > notice.txt
time docker build --progress=plain -t print:1 . 2>&1 | grep -E "^#[0-9]+ (\[[0-9]|CACHED|DONE)"
```

```text
sha256:d259e3cd1c30790665b9ddc09af8fb6c49b3c566db788ce79eb372e471955479
#1 DONE 0.1s
#2 DONE 0.0s
#3 DONE 0.1s
#4 [1/5] FROM docker.io/library/busybox:1.38
#4 DONE 0.0s
#5 DONE 0.1s
#6 [2/5] WORKDIR /srv
#6 CACHED
#7 [3/5] COPY stops.txt .
#7 CACHED
#8 [4/5] RUN sleep 5; sort stops.txt > sorted.txt
#8 CACHED
#9 [5/5] COPY notice.txt .
#9 DONE 0.5s
#10 DONE 0.2s

real    0m1.917s
user    0m0.071s
sys     0m0.037s
```

The notice changed, and the slow step stayed **CACHED**. The reason is the order: the slow step needs `stops.txt`, so that
file, **and nothing else**, is copied before it. The notice comes after it, where a change can do no harm.

Order every Dockerfile this way, from what changes least (the base, the system packages, the dependencies) to what changes
most (your code), and let each slow step see only the files it needs.
:::

:::step{type=history title="Rebuild only what changed"}
:::before{title="Rebuild everything, every time"}
In the early 1970s, building a program from many source files meant typing every compile command again, or keeping a
script that recompiled everything after every change, even files nobody had touched.
:::

In April 1976, **Stuart Feldman** at Bell Labs wrote **Make**: you describe which file is built from which, and Make
rebuilds only the files whose inputs are newer than their outputs. Fifty years later it is still in use everywhere: the
Linux kernel, for one, is built with `make`.

:::solved
**Dependencies decide what to rebuild.** Docker's build cache is the same idea, with one improvement: Make compares
file times, which can lie (a copied file gets a new time; a clock can be wrong). BuildKit compares **hashes**, so a file
is "changed" only if its bytes or its permissions changed.
:::
:::

:::step{type=task task=cache_order title="Your turn: a code change without pip" file="06-layer-cache/Dockerfile" line="4-6"}
Change `06-layer-cache/Dockerfile` so that a change to the code no longer installs every package again. The finished image
must hold the same files as before.

Ask about the pip step what you asked about the slow step above: which file does it need? That one may come before it.
Everything else comes after it. When it works, delete the first TODO.

Then build once, change a line, and build again:

```bash run
cd /workspace/06-layer-cache
docker build -q -t busboard-api:0.2 .
echo "# and the airport route" >> app/main.py
time docker build --progress=plain -t busboard-api:0.2 . 2>&1 | grep -E "^#[0-9]+ (\[|CACHED|DONE)"
```

```text
sha256:5e48a1579e1c4bec722d4963daded450b0dee43005c95b96b7f88e028bc307ea
#1 [internal] load build definition from Dockerfile
#1 DONE 0.1s
#2 [internal] load metadata for docker.io/library/python:3.15-slim
#2 DONE 0.0s
#3 [internal] load .dockerignore
#3 DONE 0.0s
#4 [1/5] FROM docker.io/library/python:3.15-slim
#4 DONE 0.0s
#5 [internal] load build context
#5 DONE 0.1s
#6 [2/5] WORKDIR /app
#6 CACHED
#7 [3/5] COPY requirements.txt .
#7 CACHED
#8 [4/5] RUN pip install --no-cache-dir -r requirements.txt
#8 CACHED
#9 [5/5] COPY . .
#9 DONE 0.8s
#10 DONE 0.6s

real    0m2.488s
user    0m0.082s
sys     0m0.050s
```

**2.5 seconds** instead of 8.5, and pip says **CACHED**. Check does the same: it builds a copy of your folder, changes a
line of `app/main.py`, builds again, and looks whether the pip step was cached and the change arrived in the image.

The usual slips:

- **The old copy is still there.** A line that copies the whole folder above pip breaks the cache for everything below it,
  whatever else you add.
- **The code is never copied.** Then the pip step is cached, but a container of the image stops at once with
  `ModuleNotFoundError: No module named 'app'`.

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
Your Dockerfile is now in the right order. A colleague adds one package to `requirements.txt` (the small `six`) and
builds. What does pip do?
:::
- [x] It downloads every package again, not only the new one
- [ ] It downloads only `six`, and takes the others from the last build
- [ ] It does nothing, because the pip step is still in the cache
:::explain
The layer cache is all or nothing for a step. The file with the list changed, so the pip step must run, and it runs in a
fresh copy of the layer below, with nothing from its last run. The next step shows the fix: a cache that lives outside the
image.
:::
:::

:::step{type=try title="A cache that is not in the image"}
Here is that rebuild, after adding `six`, with the Dockerfile you just fixed (the first lines of pip's output):

```text
#8 2.689   Downloading fastapi-0.168.4-py3-none-any.whl.metadata (27 kB)
#8 2.810   Downloading uvicorn-0.58.0-py3-none-any.whl.metadata (6.8 kB)
#8 2.855   Downloading six-1.17.0-py2.py3-none-any.whl.metadata (1.7 kB)
#8 2.945   Downloading starlette-1.11.2-py3-none-any.whl.metadata (6.8 kB)
#8 3.030   Downloading anyio-4.16.0-py3-none-any.whl.metadata (4.7 kB)
```

Everything downloaded again. BuildKit has an answer: a **cache mount**, a folder that it keeps **between builds**, outside
every image. It is written on the `RUN` line itself. Watch one work. This image writes a line about the day into a diary in
such a folder, and is built twice:

```bash run
mkdir -p /tmp/diary && cd /tmp/diary
cat > Dockerfile <<'END'
FROM busybox:1.38
COPY today.txt .
RUN --mount=type=cache,target=/diary cat today.txt >> /diary/all.txt; cat /diary/all.txt
END
for day in Monday Tuesday; do
  echo "$day: 40 buses out" > today.txt; echo "build of $day"
  docker build --progress=plain -t diary:1 . 2>&1 | grep "buses out$"
done
docker run --rm diary:1 ls /diary
```

```text
build of Monday
#7 0.697 Monday: 40 buses out
build of Tuesday
#7 0.842 Monday: 40 buses out
#7 0.842 Tuesday: 40 buses out
ls: /diary: No such file or directory
```

`--mount=type=cache,target=/diary` gives this one command a folder at `/diary`. On Tuesday the step ran again, because
`today.txt` had changed, and it found Monday's line still there. The finished image has no `/diary` at all: what is in a
cache mount belongs to the builder, never to a layer. (Run the block a second time and only the two "build of" lines
appear: every step now comes from the layer cache, so nothing runs.)

That is exactly what a package manager needs. pip keeps everything it downloads in a folder of its own, for user root
`/root/.cache/pip` (the build runs as root). With a cache mount there, pip fills the folder the first time and reads from
it every time after. One thing has to go: `--no-cache-dir` tells pip not to use any cache, so the folder would stay empty.
The image stays as small as before, because the folder is not part of it.
:::

:::step{type=task task=cache_mount title="Your turn: a cache mount for pip" file="06-layer-cache/Dockerfile" line="6-7"}
Give the pip step in `06-layer-cache/Dockerfile` a cache mount for pip's downloads, and let pip use it. Delete the second
TODO. Then build once, add `six`, and build again:

```bash run
cd /workspace/06-layer-cache
docker build -q -t busboard-api:0.2 .
echo "six==1.17.0" >> requirements.txt
time docker build --progress=plain -t busboard-api:0.2 . 2>&1 | grep -E "Downloading [a-z_-]+-[0-9.]+-py|Using cached" | head -6
sed -i "/six==/d" requirements.txt
```

```text
sha256:f7cc5f9541ba15ca3f881bdc12a1b0e0e52f77b71446e511b70c351b43009fcd
#8 1.914   Using cached fastapi-0.168.4-py3-none-any.whl.metadata (27 kB)
#8 1.951   Using cached uvicorn-0.58.0-py3-none-any.whl.metadata (6.8 kB)
#8 2.364   Downloading six-1.17.0-py2.py3-none-any.whl.metadata (1.7 kB)
#8 2.398   Using cached starlette-1.11.2-py3-none-any.whl.metadata (6.8 kB)
#8 2.408   Using cached anyio-4.16.0-py3-none-any.whl.metadata (4.7 kB)
#8 2.454   Using cached pydantic-2.14.4-py3-none-any.whl.metadata (143 kB)

real    0m6.444s
user    0m0.088s
sys     0m0.041s
```

**Using cached** for everything pip had before; **Downloading** only for `six`. (The last line takes `six` out again.)
And the image has no trace of the cache:

```bash run
docker run --rm busboard-api:0.2 ls -a /root/.cache
```

```text
ls: cannot access '/root/.cache': No such file or directory
```

The usual slip: **keeping `--no-cache-dir`.** The build works, but pip downloads everything every time, and Check says
so.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A Dockerfile runs `RUN apt-get update && apt-get install -y curl` near the top. Months later you rebuild on a machine
that still has the cache. Which `curl` do you get?
:::
- [ ] Today's version, because `apt-get` always asks for the newest one
- [ ] None: the build fails, because the cached step is too old
- [x] The one from months ago
:::explain
`RUN` keys on its text, not on the world outside. The text did not change, so BuildKit takes the old result without running
the command. To get fresh packages on purpose, build with `--no-cache` (or
`--no-cache-filter` for one stage), or pin versions and change the pin. Build servers often rebuild without the cache
on a schedule for exactly this reason.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which order of instructions gives the fastest rebuilds for a typical app?
:::
- [ ] `FROM`, `COPY` the code and the dependency list, install the dependencies, system packages
- [x] `FROM`, system packages, `COPY` the dependency list, install the dependencies, `COPY` the code
- [ ] `FROM`, `COPY` the code, system packages, `COPY` the dependency list, install the dependencies
:::explain
From what changes least to what changes most. `FROM` is always first; it is the base everything stands on.
:::
:::

:::step{type=deep-dive title="Go deeper: sharing the cache, and what --no-cache does"}
**The cache lives with the builder.** This machine's cache is in its Docker Engine; `docker builder du` shows how big
it is and `docker builder prune` empties it. A new CI runner starts with an empty cache, so the first build there is
slow every time. BuildKit can export and import the cache to a registry or another store
(`--cache-to type=registry,...` and `--cache-from`), so a team's builds share it; cache mounts are not included.

**Forcing a fresh build.** `docker build --no-cache` runs every step again, and with empty cache mounts (useful for fresh
security updates); `--pull` asks the registry for a newer base image even if this machine has one.

**`COPY --link`** (Dockerfile syntax 1.4 and later) copies files into an independent layer that does not depend on the
layers below it, so a changed base image does not force the copy to run again. It matters most for big multi-stage
builds (chapter 9).

**Other languages, same pattern.** Node copies `package.json` and `package-lock.json`, runs `npm ci`, then copies the
code; Go copies `go.mod` and `go.sum`, runs `go mod download`, then copies the code; Java with Maven copies `pom.xml`
first. Every one has a cache folder worth a cache mount: `/root/.npm`, `/go/pkg/mod` (in the official Go image), `/root/.m2`.
:::

:::step{type=recap}
You can now:

- read BuildKit's `CACHED` and explain why a step ran or was reused;
- explain the cache key: the previous step, the instruction's text, and the contents of copied files;
- order a Dockerfile from what changes least to what changes most, with the dependency list copied before the code;
- give a package manager a cache mount that speeds up rebuilds without growing the image;
- tell Make's idea (1976) from BuildKit's: times against content hashes.

Next, chapter 7: Busboard takes ten seconds to stop, and its feed worker leaves zombie processes behind. PID 1 and
signals.
:::
