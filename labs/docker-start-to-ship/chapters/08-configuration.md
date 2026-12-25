:::step{type=story title="One image, three places"}
Varunpur City Bus will run Busboard in three places: the railway station's big screen, the bus stand's small screen
(which should refresh less often, to save the old display), and a test machine in the office that pretends to be a
city called Testpur.

The wrong way is three images: one built for each place, with the settings written into the code. Then the image you
tested is never the image you run, and every new screen means a new build.

The right way is **one image**, built once, tested once, and **configured where it runs**. Today Busboard reads its
settings from environment variables, the image carries safe defaults, and the image also records which version it is,
so nobody has to guess what is running on the station's screen at midnight.

:::mission
Give the image defaults with `ENV` so it runs with no settings at all, override them per container with `-e`, then
stamp a version into the image with a build argument and a standard label.
:::
:::

:::step{type=try title="A setting with no default" file="08-configuration/app/main.py" line="23-25"}
Open `08-configuration/app/main.py`. Version 0.4 reads three settings from the environment (lines 23 to 25):

```python
CITY = os.environ.get("BOARD_CITY", "Varunpur")
REFRESH_S = int(os.environ["BOARD_REFRESH_S"])  # required: how often the board asks for arrivals
VERSION = os.environ.get("BUSBOARD_VERSION", "unknown")
```

`os.environ.get(name, default)` falls back to a default; `os.environ[name]` has none and fails if the variable is
missing. `REFRESH_S` is required on purpose: the program must not guess in silence how often a screen asks for new times.
Somebody decides it where everyone can see it: in the image's Dockerfile, or in the command that starts the container. Two
new addresses report the settings: `/api/config` and `/version`.

Build the image as it is and start it with no settings. (A container of an earlier chapter may still hold port 8080; the
first line removes it.)

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
cd /workspace/08-configuration
docker build -q -t busboard-api:0.4 .
docker run --rm busboard-api:0.4 2>&1 | tail -4
```

```text
sha256:7bf02ed0103a76a2ee05f490671b2696aff15c5f38ab919269e2423a71c160a4
    REFRESH_S = int(os.environ["BOARD_REFRESH_S"])  # required: how often the board asks for arrivals
                    ~~~~~~~~~~^^^^^^^^^^^^^^^^^^^
  File "<frozen os>", line 729, in __getitem__
KeyError: 'BOARD_REFRESH_S'
```

It stops at once: `KeyError`, the variable is not set. Give it settings with `-e NAME=value`, one per variable:

```bash run
docker rm -f cfg-try
docker run -d --name cfg-try -p 8080:8080 -e BOARD_REFRESH_S=5 -e BOARD_CITY=Testpur busboard-api:0.4
curl -s --retry 5 --retry-all-errors localhost:8080/api/config; echo
curl -s localhost:8080/version; echo
```

```text
ad3ba03e8087831dd0f87eea2032e8638d46695c561fc5f9abb998c13e006141
{"city":"Testpur","refresh_s":5}
{"version":"unknown"}
```

The same image, now pretending to be Testpur. Its version is `unknown`: nothing told it.
:::

:::step{type=concept title="Where a container's environment comes from"}
A city bus works this way too. The same bus runs different routes on different days: the driver only turns the destination
blind to the route number and stops. The bus is the image; the blind is its configuration.

:::photo{src="/lesson-images/docker/bus-destination-blind-mumbai.webp" alt="A red bus destination display stand showing the route BKC 3 and two lit destination blinds with stop names in Marathi and English" credit="Rasik Tirodkar" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ABus_destination_blind_display_-_BEST_Museum%2C_Mumbai.jpg"}
A bus destination blind at the BEST Museum, Mumbai: one bus, set to whichever route it runs.
:::

A container's environment is built from three sources, later ones winning:

| Source | Set by | Example |
|---|---|---|
| the image's `ENV` instructions | the Dockerfile, at build time | `ENV LINE=4 COLOUR=green` |
| `--env-file FILE` | `docker run`, a file of `NAME=value` lines | `--env-file station.env` |
| `-e NAME=value` | `docker run`, one variable each | `-e BOARD_CITY=Testpur` |

So the image's `ENV` lines are **defaults**: present in every container, unless the person running it says otherwise.
Here is an image for a small sign, with two defaults, and two containers of it:

```bash run
mkdir -p /tmp/sign && cd /tmp/sign
cat > Dockerfile <<'END'
FROM busybox:1.38
ENV LINE=4 COLOUR=green
CMD echo "Line $LINE, the $COLOUR one"
END
docker build -q -t sign:1 .
docker run --rm sign:1
docker run --rm -e LINE=7 -e COLOUR=red sign:1
```

```text
sha256:74025bc6ef0180ea5a34345e66982fef2aaf18041d86384c47b7dc58e0e16756
Line 4, the green one
Line 7, the red one
```

One `ENV` line set both variables, with a space between them. The first container took the defaults, the second one its own
values. (The `CMD` is in the shell form on purpose: here a shell is needed, to put the values into the sentence.)

Docker shows a container's whole environment, one variable per line with this format:

```bash run
docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" cfg-try
```

```text
HTTPS_PROXY=http://10.88.212.178:8888
https_proxy=http://10.88.212.178:8888
NO_PROXY=localhost,127.0.0.1,mirror
no_proxy=localhost,127.0.0.1,mirror
BOARD_REFRESH_S=5
BOARD_CITY=Testpur
HTTP_PROXY=http://10.88.212.178:8888
http_proxy=http://10.88.212.178:8888
PATH=/usr/local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
LANG=C.UTF-8
PYTHON_VERSION=3.15.3
PYTHON_SHA256=56662f9aa410e0477977b21dcda5f81884e5e0083c915e7259d2f4ccde4fb1a8
```

Your two settings are there (the order means nothing). The six proxy lines belong to this lab machine, chapter 3 told you
why; on your own computer they are not there. The rest came from `python:3.15-slim`'s own `ENV` lines (you met
`PYTHON_VERSION` in chapter 2's history).

And an env file, for when there are many settings per place:

```bash run
cd /tmp
printf "BOARD_CITY=Varunpur\nBOARD_REFRESH_S=10\n" > board.env
docker rm -f cfg-try
docker run -d --name cfg-try -p 8080:8080 --env-file board.env busboard-api:0.4
curl -s --retry 5 --retry-all-errors localhost:8080/api/config; echo
docker rm -f cfg-try
```

```text
cfg-try
bc52792f7adda7b46c55a62a8f189d5f8004fb488ded3ee717b8c8727773efab
{"city":"Varunpur","refresh_s":10}
cfg-try
```

**What never goes in an environment variable baked into an image: secrets.** Anyone who can pull the image can read
its `ENV` lines (`docker image inspect`, `docker history`), and anyone who can inspect a container can read its
environment, as you just did. Passwords and tokens are passed at run time, and preferably not as variables at all
(chapter 18).
:::

:::step{type=history title="Config in the environment"}
:::before{title="Settings inside the code"}
For decades, a program's settings were written into its code or into a settings file shipped with it: the database
address, the city, the debug switch. Moving the program from a test server to production meant editing files on the
way, by hand, and every place ran a slightly different copy.
:::

In 2011, Adam Wiggins, a co-founder of the hosting platform **Heroku**, published **The Twelve-Factor App**: twelve
rules for building web services that run well on platforms that start and stop them at will. Factor III, "Config",
says: store config in the environment. The test it gives is still the best one: could you publish your code today
without exposing a single password? If yes, the configuration is truly separate from the code.

:::solved
**Build once, configure everywhere.** The same image, tested once, runs in every place, and only its environment
differs. Docker made this the normal way to ship software, and Kubernetes builds on it with ConfigMaps and Secrets.
:::
:::

:::step{type=task task=env_config title="Your turn: defaults in the image" file="08-configuration/Dockerfile" line="7"}
In `08-configuration/Dockerfile`, replace the `env_config` TODO line, so that the image carries two defaults of its own:
the city is `Varunpur`, and the board asks every `5` seconds. The names of the variables are the ones the program reads
(lines 23 and 24 of `app/main.py`). Rebuild, and run it with no settings:

```bash run
cd /workspace/08-configuration
docker build -q -t busboard-api:0.4 .
docker rm -f api-04
docker run -d --name api-04 -p 8080:8080 busboard-api:0.4
curl -s --retry 5 --retry-all-errors localhost:8080/api/config; echo
docker rm -f api-04
```

```text
sha256:998c99dcf9cb69a6dd58170ff80a4247701a72d9998aada76ce165dd5426640b
52c926d78feddf727a3b53ec729156b2051fd107d744e3b9a45a3cd9c38328e6
{"city":"Varunpur","refresh_s":5}
api-04
```

Check builds your folder and runs it twice: once with nothing (it must use your defaults), once with
`-e BOARD_CITY=Testpur -e BOARD_REFRESH_S=10` (it must use those).

The usual slip: **a space instead of `=`**, as in `ENV LINE 4`. Docker still accepts that old form for a single variable,
but it is deprecated. On a line with two variables the first one gets the whole rest of the line as its value:
`ENV LINE 4 COLOUR green` sets `LINE` to `4 COLOUR green`, and `COLOUR` not at all. Always write `NAME=value`.

Press **Check**.
:::

:::step{type=concept title="Build arguments and labels"}
Settings that differ **per place** belong in the environment at run time. Facts that differ **per build** (the version
number, the commit it was built from) belong in the image itself, and are passed in at build time with a **build
argument**. This image remembers the commit it was built from:

```bash run
mkdir -p /tmp/stamp && cd /tmp/stamp
cat > Dockerfile <<'END'
FROM busybox:1.38
ARG COMMIT=none
LABEL org.opencontainers.image.revision=$COMMIT
ENV BUILT_FROM=$COMMIT
CMD echo "I was built from commit $BUILT_FROM"
END
docker build -q --build-arg COMMIT=4f2a91c -t stamp:1 .
docker image inspect -f "{{json .Config.Labels}}" stamp:1
docker run --rm stamp:1
docker build -q -t stamp:2 .
docker run --rm stamp:2
```

```text
sha256:fd7400be63f9ae065b9b499e9c9b0504c81634c18a14c1f33373c81b4d96259b
{"org.opencontainers.image.revision":"4f2a91c"}
I was built from commit 4f2a91c
sha256:881b4f00f185cde0e84067e1fe57e08b0ad9fd0b338982ba01d0125b24432488
I was built from commit none
```

`ARG` declares the argument and its default, `--build-arg` gives it a value for one build, and `$COMMIT` puts that value into
the lines below. The second image was built without the option, so it says `none`: the default. Three instructions, three
different jobs:

| Instruction | Exists | Used for |
|---|---|---|
| `ARG NAME=default` | only while building, from its line onward | values the build needs: versions, the base image's tag |
| `ENV NAME=value` | in the image, in every container | settings the program reads |
| `LABEL key=value` | in the image's description, never in the container's environment | facts about the image, for people and tools |

An `ARG` is gone when the build is over. Copying it into an `ENV` is how a build-time value reaches the running program.

**Labels** are the image's own notes. The Open Container Initiative defines standard keys, so every tool reads them
the same way:

| Key | Means |
|---|---|
| `org.opencontainers.image.version` | the version of the software in the image |
| `org.opencontainers.image.revision` | the source control commit it was built from |
| `org.opencontainers.image.source` | where the source code lives |
| `org.opencontainers.image.title` | a human name |
| `org.opencontainers.image.created` | when it was built |

Two warnings. The first: a build argument's value is **recorded in the image's history**, so never pass a password as one.

The second: **the place of the `ARG` line matters for the cache.** `RUN` gets every argument declared above it, as an
environment variable. So when an argument changes, BuildKit runs every `RUN` below the `ARG` line again, also those that
never mention it. Here is the same slow step twice, once below the `ARG` line and once above it. Each file is built with one
value, then with a new one (`$(date +%s)` is the time in seconds, so it is new every time):

```bash run
cd /tmp/stamp
printf 'FROM busybox:1.38\nARG COMMIT=none\nRUN sleep 5; echo a slow step\n' > arg-early
printf 'FROM busybox:1.38\nRUN sleep 5; echo a slow step\nARG COMMIT=none\n' > arg-late
for file in arg-early arg-late; do
  echo "== $file"
  docker build -q --build-arg COMMIT=1111111 -f $file .
  docker build --progress=plain --build-arg COMMIT=$(date +%s) -f $file . 2>&1 | grep -A 2 "RUN sleep"
done
```

```text
== arg-early
sha256:d9c8a6f67c31e50833a0f705832c3ff7a2c18f9dcf3f73a2f7842119ff9a441b
#5 [2/2] RUN sleep 5; echo a slow step
#5 5.518 a slow step
#5 DONE 5.6s
== arg-late
sha256:5dd2314bb386e326da060936eebc1ff3d63a85580ed7aa7b4eb4f94bab2c23ea
#5 [2/2] RUN sleep 5; echo a slow step
#5 CACHED
```

With `ARG` early, the slow step ran again for a value it does not use. With `ARG` late, it stayed **CACHED**. So put the
`ARG` line itself late, after the slow steps, and right before the lines that use it.
:::

:::step{type=task task=version_label title="Your turn: stamp the version" file="08-configuration/Dockerfile" line="8-9"}
In `08-configuration/Dockerfile`, replace the `version_label` TODO lines (after your `ENV` line, before `EXPOSE`)
with:

- a build argument `VERSION`, default `dev`;
- a label `org.opencontainers.image.version` set to it;
- an environment variable `BUSBOARD_VERSION` set to it, so `/version` can report it.

Build version 0.4.0 and ask the image and a container:

```bash run
cd /workspace/08-configuration
docker build -q --build-arg VERSION=0.4.0 -t busboard-api:0.4 .
docker image inspect -f "{{json .Config.Labels}}" busboard-api:0.4
docker rm -f api-04
docker run -d --name api-04 -p 8080:8080 busboard-api:0.4
curl -s --retry 5 --retry-all-errors localhost:8080/version; echo
docker rm -f api-04
```

```text
sha256:10190a06fc20ac2af267ed293e7763377b94ad8f557520c890cf1f8574955a38
{"org.opencontainers.image.version":"0.4.0"}
34ca8d89c62599243802b14204811cec2b3bd73f538a46677b7ad360315e2b4d
{"version":"0.4.0"}
api-04
```

Now see why an argument is no place for a secret: the image's history shows the value it was built with.

```bash run
docker history --format "{{.CreatedBy}}" busboard-api:0.4 | head -6
```

```text
CMD ["uvicorn" "app.main:app" "--host" "0.0.…
EXPOSE 8080/tcp
ENV BUSBOARD_VERSION=0.4.0
LABEL org.opencontainers.image.version=0.4.0
ARG VERSION=0.4.0
ENV BOARD_CITY=Varunpur BOARD_REFRESH_S=5
```

`ARG VERSION=0.4.0`: anyone with the image can read it. And the cache, with a new version number (and a tag of its own, so
that `busboard-api:0.4` stays what it is):

```bash run
cd /workspace/08-configuration
docker build --progress=plain --build-arg VERSION=0.4.1 -t busboard-api:0.4.1 . 2>&1 | grep -E "^#[0-9]+ (\[|CACHED)"
```

```text
#1 [internal] load build definition from Dockerfile
#2 [internal] load metadata for docker.io/library/python:3.15-slim
#3 [internal] load .dockerignore
#4 [stage-0 1/5] FROM docker.io/library/python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
#5 [internal] load build context
#6 [stage-0 4/5] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#6 CACHED
#7 [stage-0 2/5] WORKDIR /app
#7 CACHED
#8 [stage-0 3/5] COPY requirements.txt .
#8 CACHED
#9 [stage-0 5/5] COPY . .
#9 CACHED
```

Every file step is cached, pip's too, because your `ARG` line stands below them: a new version changes only the image's
description. (The step names now say `stage-0`: with a cache mount in the Dockerfile, BuildKit names the stage; chapter 9
explains stages.)

The usual slip: **the `ARG` before `FROM`.** An argument declared before `FROM` can be used only in `FROM` itself; after
`FROM` it is empty unless declared again. Nothing complains during the build. The label is there but empty, and the program
stops with `AssertionError: A version must be provided for OpenAPI`. Declare `ARG VERSION` after `FROM`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The image says `ENV BOARD_CITY=Varunpur`, and you run it with `-e BOARD_CITY=Testpur`. Which city does the board show?
:::
- [ ] Varunpur: what is built into an image cannot be changed later
- [x] Testpur
- [ ] Neither: Docker refuses to set the same variable twice
:::explain
`ENV` in the image is the default; `--env-file` overrides it; `-e` overrides both. That order is what makes one image
usable everywhere.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A teammate builds with `--build-arg DB_PASSWORD=...` so the program can reach the database. What is wrong?
:::
- [x] Anyone who can pull the image can read the password
- [ ] Docker refuses the build, because a build argument cannot hold a password
- [ ] Nothing, as long as the password is not written in the Dockerfile
:::explain
The value is stored in the image's history, where `docker history` shows it. It is also fixed at build time, instead of set
where the image runs. Secrets are run-time configuration, and they need more care than plain variables. Chapter 18 does it
properly: build secrets that never touch a layer, and run-time secrets mounted as files.
:::
:::

:::step{type=deep-dive title="Go deeper: proxies, predefined arguments and labels at run time"}
**This machine's proxy is configuration too.** Busboard's builds download from PyPI through this machine's package
proxy. Nothing in the Dockerfile says so: the Docker client reads `~/.docker/config.json` (look at yours with
`cat ~/.docker/config.json`), and passes its `proxies` setting to every build as the predefined build arguments
`HTTP_PROXY`, `HTTPS_PROXY` and `NO_PROXY`, and to every container as environment variables. Companies use exactly this for
their corporate proxies. Docker leaves the predefined proxy arguments out of `docker history`, because proxy addresses often
contain passwords.

**Other predefined arguments.** `TARGETPLATFORM`, `TARGETARCH` and friends tell a Dockerfile which kind of CPU it is
building for (chapter 21).

**Labels on containers.** `docker run --label team=transport` labels a single container, and
`docker ps --filter label=team=transport` finds every container with that label. Compose labels everything it
starts, which is how `docker compose ps` knows which containers are its own (chapter 11).

**Reading one label without starting anything.** Deployment tools, scanners and registries all read labels like this:

```bash run
docker image inspect -f '{{index .Config.Labels "org.opencontainers.image.version"}}' busboard-api:0.4
```

```text
0.4.0
```
:::

:::step{type=recap}
You can now:

- explain why one image should run everywhere, configured where it runs (the Twelve-Factor App, 2011);
- give an image defaults with `ENV`, and override them with `--env-file` and `-e`;
- read a container's whole environment with `docker inspect`;
- pass a value into a build with `ARG` and `--build-arg`, and copy it into `ENV`;
- put the `ARG` line below the slow steps, because every `RUN` under it depends on it;
- label an image with the standard OCI keys, and read labels back;
- explain why neither `ENV` nor `ARG` is a place for secrets.

Next, chapter 9: multi-stage builds. Busboard's image is 151 MB; it will lose a lot of weight, and its tests will run
inside the build.
:::
