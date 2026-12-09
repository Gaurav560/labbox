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

:::step{type=predict title="Guess first" file="06-layer-cache/Dockerfile" line="1-10"}
:::question
`06-layer-cache/Dockerfile` copies the whole folder (`COPY . .`), then runs `pip install`. You build it, change one
line in `app/main.py`, and build again. What does Docker reuse?
:::
- [ ] Everything except the line you changed
- [ ] Everything: pip's packages did not change
- [x] Only the steps before `COPY . .`; the copy and every step after it run again, pip included
:::explain
The cache works step by step, from the top. Once one step must run again (its files changed), every step after it
must run again too, because each step builds on the result of the one before. The next step shows it.
:::
:::

:::step{type=try title="The slow rebuild"}
Build version 0.2 once, change a line (a comment is enough), and build again, showing only the step lines:

```bash run
cd /workspace/06-layer-cache
docker build -q -t busboard-api:0.2 . >/dev/null
echo "# serve the night routes too" >> app/main.py
time docker build --progress=plain -t busboard-api:0.2 . 2>&1 | grep -E "^#[0-9]+ (\[|CACHED|DONE)"
```

```text
#1 [internal] load build definition from Dockerfile
#1 DONE 0.0s
#2 [internal] load metadata for docker.io/library/python:3.15-slim
#2 DONE 5.4s
#3 [internal] load .dockerignore
#3 DONE 0.0s
#4 [1/4] FROM docker.io/library/python:3.15-slim@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381
#4 DONE 0.0s
#5 [internal] load build context
#5 DONE 0.0s
#6 [2/4] WORKDIR /app
#6 CACHED
#7 [3/4] COPY . .
#7 DONE 0.0s
#8 [4/4] RUN pip install --no-cache-dir -r requirements.txt
#8 DONE 3.8s
#9 DONE 0.1s

real	0m9.477s
```

`WORKDIR` says **CACHED**: reused. `COPY . .` ran again, because one of the files it copies changed. And so pip ran
again (3.8 seconds), although `requirements.txt` was exactly the same.

(Step #2 took 5.4 seconds here: BuildKit asks the registry what `python:3.15-slim` points to now, on every build. It
is usually much faster; you will see 0.4 seconds below.)
:::

:::step{type=concept title="How the cache decides"}
For every instruction, BuildKit computes a **cache key** from everything that instruction depends on, and looks for a
stored result with the same key:

| Instruction | Its key includes |
|---|---|
| `FROM` | the base image's digest |
| `RUN` | the result of the step before it, and the exact text of the command |
| `COPY` / `ADD` | the result of the step before it, and a hash of **the contents of every file it copies** |
| `ENV`, `WORKDIR`, ... | the result of the step before it, and the instruction's text |

Two rules follow:

1. **A `COPY` is reused only if none of its files changed.** `COPY . .` copies everything, so any change anywhere
   in the context breaks it.
2. **Once a step is rebuilt, every step after it is rebuilt**, because its key includes the result of the step before.
   The cache is a chain, and a change breaks every link below it.

:::diagram{name="docker-cache"}
A one-line code change, with pip's step ordered before the code: only the last steps run again.
:::

`RUN` keys only on the command's text, not on what the command does. `RUN pip install -r requirements.txt` does not
know whether `requirements.txt` changed. That is decided by the `COPY` that put the file there. So the fix is to make
pip's step depend **only** on `requirements.txt`:

```dockerfile
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
```

Now a change to your code breaks only the last `COPY`. Order your Dockerfile from what changes least (the base, the
system packages, the dependencies) to what changes most (your code).
:::

:::step{type=history title="Rebuild only what changed"}
:::before{title="Rebuild everything, every time"}
In the early 1970s, building a program from many source files meant typing every compile command again, or keeping a
script that recompiled everything after every change, even files nobody had touched.
:::

In April 1976, **Stuart Feldman** at Bell Labs wrote **Make**: you describe which file is built from which, and Make
rebuilds only the files whose inputs are newer than their outputs. It is still on almost every Unix machine, including
this one (`make --version`).

:::solved
**Dependencies decide what to rebuild.** Docker's build cache is the same idea, with one improvement: Make compares
file times, which can lie (a copied file gets a new time; a clock can be wrong). BuildKit compares **hashes of the
contents**, so a file is "changed" only if its bytes changed.
:::
:::

:::step{type=task task=cache_order title="Your turn: put the slow step first" file="06-layer-cache/Dockerfile" line="4-8"}
Reorder `06-layer-cache/Dockerfile` so a change to the code no longer reinstalls the packages:

1. replace `COPY . .` (the line under the first TODO) with a `COPY` of `requirements.txt` alone;
2. keep the `RUN pip install ...` line after it;
3. add `COPY . .` after the `RUN` line;
4. delete the first TODO comment.

Build once, change a line, build again:

```bash run
cd /workspace/06-layer-cache
docker build -q -t busboard-api:0.2 . >/dev/null
echo "# and the airport route" >> app/main.py
time docker build --progress=plain -t busboard-api:0.2 . 2>&1 | grep -E "^#[0-9]+ (\[|CACHED|DONE)"
```

```text
...
#6 [2/5] WORKDIR /app
#6 CACHED
#7 [3/5] COPY requirements.txt .
#7 CACHED
#8 [4/5] RUN pip install --no-cache-dir -r requirements.txt
#8 CACHED
#9 [5/5] COPY . .
#9 DONE 0.0s
#10 DONE 0.0s

real	0m0.570s
```

**0.57 seconds** instead of 9.5, and pip says **CACHED**. Check does the same: it builds a copy of your folder,
changes a line of `app/main.py`, builds again, and reads whether the pip step was cached.

The usual slip: **`COPY requirements.txt .` added but `COPY . .` left above it.** The early `COPY . .` still breaks the
cache for everything below it. There must be no copy of the code before pip.

Press **Check**.
:::

:::step{type=predict title="Guess first"}
:::question
Your Dockerfile is now in the right order. A colleague adds one package to `requirements.txt` (the small `six`) and
builds. What does pip do?
:::
- [ ] Downloads only `six`: the others are cached
- [x] Downloads all fifteen packages again: the `COPY requirements.txt` changed, so the pip step runs from scratch, and `--no-cache-dir` left no cache behind
- [ ] Nothing: the step is cached
:::explain
The layer cache is all or nothing for a step. When the step must run, it runs in a fresh copy of the layer below,
with nothing from its last run. The next step shows the fix: a cache that lives outside the image.
:::
:::

:::step{type=try title="A cache that is not in the image"}
Here is that rebuild, after adding `six`, with the Dockerfile you just fixed (the first lines of pip's output):

```text
#8 1.406   Downloading fastapi-0.166.0-py3-none-any.whl.metadata (27 kB)
#8 1.486   Downloading uvicorn-0.56.0-py3-none-any.whl.metadata (6.8 kB)
#8 1.530   Downloading six-1.17.0-py2.py3-none-any.whl.metadata (1.7 kB)
#8 1.580   Downloading starlette-1.10.0-py3-none-any.whl.metadata (6.6 kB)
#8 1.625   Downloading anyio-4.16.0-py3-none-any.whl.metadata (4.7 kB)
```

Everything downloaded again. BuildKit has an answer: a **cache mount**. Written on the `RUN` line itself:

```dockerfile
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
```

`--mount=type=cache,target=/root/.cache/pip` gives the command a folder at `/root/.cache/pip` (where pip keeps its
downloads, since the build runs as root) that BuildKit keeps **between builds**, outside every image. pip fills it the
first time and reads from it every time after. Two details:

- `--no-cache-dir` must go: it tells pip not to use any cache, so the mount would stay empty.
- The mount is not part of any layer. Nothing in it reaches the image, so the image is exactly as small as with
  `--no-cache-dir`.
:::

:::step{type=task task=cache_mount title="Your turn: a cache mount for pip" file="06-layer-cache/Dockerfile" line="5-8"}
In `06-layer-cache/Dockerfile`, change the `RUN pip install ...` line to use a cache mount at `/root/.cache/pip`, and
remove `--no-cache-dir` from it. Delete the second TODO. Build once, then add `six` and build again:

```bash run
cd /workspace/06-layer-cache
docker build -q -t busboard-api:0.2 . >/dev/null
echo "six==1.17.0" >> requirements.txt
time docker build --progress=plain -t busboard-api:0.2 . 2>&1 | grep -E "Downloading [a-z_-]+-[0-9.]+-py|Using cached" | head -6
sed -i "/six==/d" requirements.txt
```

```text
#8 1.190   Using cached fastapi-0.166.0-py3-none-any.whl.metadata (27 kB)
#8 1.221   Using cached uvicorn-0.56.0-py3-none-any.whl.metadata (6.8 kB)
#8 1.402   Downloading six-1.17.0-py2.py3-none-any.whl.metadata (1.7 kB)
#8 1.413   Using cached starlette-1.10.0-py3-none-any.whl.metadata (6.6 kB)
#8 1.422   Using cached anyio-4.16.0-py3-none-any.whl.metadata (4.7 kB)
#8 1.467   Using cached pydantic-2.14.4-py3-none-any.whl.metadata (143 kB)
```

**Using cached** for everything pip had before; **Downloading** only for `six`. (The last line takes `six` out again.)
And the image has no trace of the cache:

```bash run
docker run --rm busboard-api:0.2 sh -c "ls /root/.cache 2>&1"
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
- [ ] Today's version: apt-get always fetches the newest
- [x] The one cached months ago: the command's text did not change, so BuildKit reuses the old result without running it
- [ ] The build fails because the cache is too old
:::explain
`RUN` keys on its text, not on the world outside. To get fresh packages on purpose, build with `--no-cache` (or
`--no-cache-filter` for one stage), or pin versions and change the pin. Build servers often rebuild without the cache
on a schedule for exactly this reason.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which order of instructions gives the fastest rebuilds for a typical app?
:::
- [ ] `COPY . .`, then install dependencies, then `FROM`
- [x] `FROM`, system packages, `COPY` the dependency list, install dependencies, `COPY` the code
- [ ] Install dependencies, `FROM`, `COPY` the code
:::explain
From what changes least to what changes most. `FROM` is always first; it is the base everything stands on.
:::
:::

:::step{type=deep-dive title="Go deeper: sharing the cache, and what --no-cache does"}
**The cache lives with the builder.** This machine's cache is in its Docker Engine; `docker builder du` shows how big
it is and `docker builder prune` empties it. A new CI runner starts with an empty cache, so the first build there is
slow every time. BuildKit can export and import the cache to a registry or another store
(`--cache-to type=registry,...` and `--cache-from`), so a team's builds share it; cache mounts are not included.

**Forcing a fresh build.** `docker build --no-cache` runs every step again (useful for fresh security updates);
`--pull` checks for a newer base image even if one is cached.

**`COPY --link`** (Dockerfile syntax 1.4 and later) copies files into an independent layer that does not depend on the
layers below it, so a changed base image does not force the copy to run again. It matters most for big multi-stage
builds (chapter 9).

**Other languages, same pattern.** Node copies `package.json` and `package-lock.json`, runs `npm ci`, then copies the
code; Go copies `go.mod` and `go.sum`, runs `go mod download`, then copies the code; Java with Maven copies `pom.xml`
first. Every one has a cache folder worth a cache mount (`/root/.npm`, `/root/go/pkg/mod`, `/root/.m2`).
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
