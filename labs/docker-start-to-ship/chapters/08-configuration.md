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
missing. `REFRESH_S` is required on purpose: a wrong refresh rate should not be guessed. Two new addresses report the
settings: `/api/config` and `/version`. Build it as it is and start it with no settings:

```bash run
cd /workspace/08-configuration
docker build -q -t busboard-api:0.4 . >/dev/null
docker run --name cfg-try busboard-api:0.4 2>&1 | tail -4; docker rm cfg-try >/dev/null
```

```text
    REFRESH_S = int(os.environ["BOARD_REFRESH_S"])  # required: how often the board asks for arrivals
                    ~~~~~~~~~~^^^^^^^^^^^^^^^^^^^
  File "<frozen os>", line 729, in __getitem__
KeyError: 'BOARD_REFRESH_S'
```

It stops at once: `KeyError`, the variable is not set. Give it settings with `-e NAME=value`, one per variable:

```bash run
docker run -d --name cfg-try -p 8080:8080 -e BOARD_REFRESH_S=5 -e BOARD_CITY=Testpur busboard-api:0.4 >/dev/null
sleep 2; curl -s localhost:8080/api/config; echo; curl -s localhost:8080/version; echo
```

```text
{"city":"Testpur","refresh_s":5}
{"version":"unknown"}
```

The same image, now pretending to be Testpur. Its version is `unknown`: nothing told it.
:::

:::step{type=concept title="Where a container's environment comes from"}
A city bus works this way too. The same bus runs different routes on different days: the driver only turns the destination blind to the route number and stops. The bus is the image; the blind is its configuration.

:::photo{src="/lesson-images/docker/bus-destination-blind-mumbai.webp" alt="A red bus destination display stand showing the route BKC 3 and two lit destination blinds with stop names in Marathi and English" credit="Rasik Tirodkar" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ABus_destination_blind_display_-_BEST_Museum%2C_Mumbai.jpg"}
A bus destination blind at the BEST Museum, Mumbai: one bus, set to whichever route it runs.
:::

A container's environment is built from three sources, later ones winning:

| Source | Set by | Example |
|---|---|---|
| the image's `ENV` instructions | the Dockerfile, at build time | `ENV BOARD_CITY=Varunpur BOARD_REFRESH_S=5` |
| `--env-file FILE` | `docker run`, a file of `NAME=value` lines | `--env-file station.env` |
| `-e NAME=value` | `docker run`, one variable each | `-e BOARD_CITY=Testpur` |

So the image's `ENV` lines are **defaults**: present in every container, unless the person running it says otherwise.
Docker shows the result:

```bash run
docker inspect -f "{{json .Config.Env}}" cfg-try; docker rm -f cfg-try >/dev/null
```

```text
["BOARD_REFRESH_S=5","BOARD_CITY=Testpur","PATH=/usr/local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","LANG=C.UTF-8","PYTHON_VERSION=3.15.3","PYTHON_SHA256=56662f9aa410e0477977b21dcda5f81884e5e0083c915e7259d2f4ccde4fb1a8"]
```

Your two settings, then the ones that came from `python:3.15-slim`'s own `ENV` lines (you met `PYTHON_VERSION` in
chapter 2's history). And an env file, for when there are many settings per place:

```bash run
printf "BOARD_CITY=Varunpur\nBOARD_REFRESH_S=10\n" > board.env
docker run -d --name cfg-try -p 8080:8080 --env-file board.env busboard-api:0.4 >/dev/null
sleep 2; curl -s localhost:8080/api/config; echo; docker rm -f cfg-try >/dev/null; rm board.env
```

```text
{"city":"Varunpur","refresh_s":10}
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
In `08-configuration/Dockerfile`, replace the `env_config` TODO line with one `ENV` instruction that sets
`BOARD_CITY` to `Varunpur` and `BOARD_REFRESH_S` to `5` (one `ENV` line can set several, separated by spaces). Rebuild,
and run it with no settings, then with two:

```bash run
cd /workspace/08-configuration
docker build -q -t busboard-api:0.4 . >/dev/null
docker run -d --name api-04 -p 8080:8080 busboard-api:0.4 >/dev/null; sleep 2
curl -s localhost:8080/api/config; echo; docker rm -f api-04 >/dev/null
```

```text
{"city":"Varunpur","refresh_s":5}
```

Check builds your folder and runs it twice: once with nothing (it must use your defaults), once with
`-e BOARD_CITY=Testpur -e BOARD_REFRESH_S=10` (it must use those).

The usual slip: **`ENV BOARD_REFRESH_S 5`** (a space instead of `=`). Docker still accepts that old form for a single
variable, but it is deprecated, and on a line with two variables it sets one variable to the rest of the line. Always
write `NAME=value`.

Press **Check**.
:::

:::step{type=concept title="Build arguments and labels"}
Settings that differ **per place** belong in the environment at run time. Facts that differ **per build** (the version
number, the commit it was built from) belong in the image itself, and are passed in at build time with a **build
argument**:

```dockerfile
ARG VERSION=dev
LABEL org.opencontainers.image.version=$VERSION
ENV BUSBOARD_VERSION=$VERSION
```

```bash
docker build --build-arg VERSION=0.4.0 -t busboard-api:0.4 .
```

| Instruction | Exists | Used for |
|---|---|---|
| `ARG NAME=default` | only while building, from its line onward | values the build needs: versions, the base image's tag |
| `ENV NAME=value` | in the image, in every container | settings the program reads |
| `LABEL key=value` | in the image's description, never in the container's environment | facts about the image, for people and tools |

`$VERSION` inside a Dockerfile is replaced by the argument's value. Copying an `ARG` into an `ENV` is how a build-time
value reaches the running program.

**Labels** are the image's own notes. The Open Container Initiative defines standard keys, so every tool reads them
the same way:

| Key | Means |
|---|---|
| `org.opencontainers.image.version` | the version of the software in the image |
| `org.opencontainers.image.revision` | the source control commit it was built from |
| `org.opencontainers.image.source` | where the source code lives |
| `org.opencontainers.image.title` | a human name |
| `org.opencontainers.image.created` | when it was built |

Two warnings. A build argument's value is **recorded in the image's history**, so never pass a password as one. And
where you use an argument matters for the cache: BuildKit rebuilds from the first instruction that uses a changed
argument, so put those instructions late, after the slow steps.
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
docker build -q --build-arg VERSION=0.4.0 -t busboard-api:0.4 . >/dev/null
docker image inspect -f "{{json .Config.Labels}}" busboard-api:0.4
docker run -d --name api-04 -p 8080:8080 busboard-api:0.4 >/dev/null; sleep 2
curl -s localhost:8080/version; echo; docker rm -f api-04 >/dev/null
```

```text
{"org.opencontainers.image.version":"0.4.0"}
{"version":"0.4.0"}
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

`ARG VERSION=0.4.0`: anyone with the image can read it. And the cache, with a new version number:

```bash run
docker build --progress=plain --build-arg VERSION=0.4.1 -t busboard-api:0.4 . 2>&1 | grep -E "^#[0-9]+ (\[|CACHED)"
```

```text
#1 [internal] load build definition from Dockerfile
#2 [internal] load metadata for docker.io/library/python:3.15-slim
#3 [internal] load .dockerignore
#4 [stage-0 1/5] FROM docker.io/library/python:3.15-slim@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381
#5 [internal] load build context
#6 [stage-0 2/5] WORKDIR /app
#6 CACHED
#7 [stage-0 3/5] COPY requirements.txt .
#7 CACHED
#8 [stage-0 4/5] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#8 CACHED
#9 [stage-0 5/5] COPY . .
#9 CACHED
```

Every file step is cached: a new version changes only the image's description. (The step names now say `stage-0`:
with an `ARG` in the Dockerfile, BuildKit names the stage; chapter 9 explains stages.) Build it as 0.4.0 again
before you press Check.

The usual slip: **the `ARG` before `FROM`.** An argument declared before `FROM` can be used only in `FROM` itself;
after `FROM` it is empty unless declared again. Declare `ARG VERSION` after `FROM`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
The image says `ENV BOARD_CITY=Varunpur`, and you run it with `-e BOARD_CITY=Testpur`. Which city does the board show?
:::
- [ ] Varunpur: the image always wins
- [x] Testpur: `-e` at run time overrides the image's default
- [ ] Neither: Docker refuses two values
:::explain
`ENV` in the image is the default; `--env-file` overrides it; `-e` overrides both. That order is what makes one image
usable everywhere.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A teammate builds with `--build-arg DB_PASSWORD=...` so the program can reach the database. What is wrong?
:::
- [ ] Nothing: build arguments are secret
- [x] The password is stored in the image's history, readable by anyone who can pull the image, and it is fixed at build time instead of set where the image runs
- [ ] Build arguments only work with numbers
:::explain
Secrets are run-time configuration, and they need more care than plain variables. Chapter 18 does it properly: build
secrets that never touch a layer, and run-time secrets mounted as files.
:::
:::

:::step{type=deep-dive title="Go deeper: proxies, predefined arguments and labels at run time"}
**This machine's proxy is configuration too.** Busboard's builds download from PyPI through this machine's package
proxy. Nothing in the Dockerfile says so: the Docker client reads `~/.docker/config.json` (look at yours with `cat`),
and passes its `proxies` setting to every build as the predefined build arguments `HTTP_PROXY` and `HTTPS_PROXY`, and
to every container as environment variables. Companies use exactly this for their corporate proxies. Docker
leaves the predefined proxy arguments out of `docker history`, because proxy addresses often contain passwords.

**Other predefined arguments.** `TARGETPLATFORM`, `TARGETARCH` and friends tell a Dockerfile which kind of CPU it is
building for (chapter 21).

**Labels on containers.** `docker run --label team=transport` labels a single container, and
`docker ps --filter label=team=transport` finds every container with that label. Compose labels everything it
starts, which is how `docker compose ps` knows which containers are its own (chapter 11).

**Reading a label without starting anything.** `docker image inspect -f '{{index .Config.Labels
"org.opencontainers.image.version"}}' IMAGE`: deployment tools, scanners and registries all read these.
:::

:::step{type=recap}
You can now:

- explain why one image should run everywhere, configured where it runs (the Twelve-Factor App, 2011);
- give an image defaults with `ENV`, and override them with `--env-file` and `-e`;
- read a container's whole environment with `docker inspect`;
- pass a value into a build with `ARG` and `--build-arg`, and copy it into `ENV`;
- label an image with the standard OCI keys, and read labels back;
- explain why neither `ENV` nor `ARG` is a place for secrets, and where an argument belongs for the cache.

Next, chapter 9: multi-stage builds. Busboard's image is 175 MB; it will lose a lot of weight, and its tests will run
inside the build.
:::
