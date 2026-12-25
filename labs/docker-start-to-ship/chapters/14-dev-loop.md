:::step{type=story title="Build, wait, look, repeat"}
The station master asks for one small thing: the API's settings should say whether night routes are on. You change one
line of `main.py`. Then: rebuild the image, recreate the container, wait for the healthcheck, ask the API. Half a
minute for one line. The next line, the same again. By lunchtime, a developer has spent an hour waiting for builds.

Containers made running software predictable. They must not make **writing** software slow. Today you set up the
loop that teams use every day: edit a file, and see the change in the running system in a second or two, while the
production setup stays exactly as it was. Three Compose features do it:

- **Compose Watch** copies your edits into the running container (or rebuilds it when a rebuild is really needed);
- an **override file** holds development-only settings, kept apart from the production ones;
- **include** and **profiles** keep tools for people (a database browser) in their own file, started only on request.

:::mission
Set up Compose Watch so an edit to the API is live in a second or two, then move a database tool into its own included
file behind a profile.
:::
:::

:::step{type=concept title="Two files, merged" file="14-dev-loop/compose.override.yaml" line="1-7"}
Open `14-dev-loop/compose.override.yaml`. When you run `docker compose` in a folder, Compose reads `compose.yaml`
**and**, if it exists, `compose.override.yaml` next to it, and merges the second over the first. This one changes a
single thing about `api`: its command, adding uvicorn's `--reload`, which makes uvicorn restart its Python process
whenever a `.py` file changes. Development only: in production you want no surprise restarts.

Start this chapter's Busboard and look at the merged result:

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
cd /workspace/14-dev-loop
docker compose up -d --build --wait 2>&1 | grep -E "Image|Healthy|rror|failed|yaml|invalid"
docker compose config --format json | python3 -c "import sys,json; print(json.load(sys.stdin)['services']['api']['command'])"
```

```text
7cd321388eb9
 Image busboard-api:0.8 Building
 Image busboard-feed:2.0 Building
 Image busboard-api:0.8 Built
 Image busboard-feed:2.0 Built
 Container busboard-db-1 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-feed-1 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-web-1 Healthy
['uvicorn', 'app.main:app', '--host', '0.0.0.0', '--port', '8080', '--reload']
```

| Command | Reads |
|---|---|
| `docker compose up` | `compose.yaml` + `compose.override.yaml` (development, on your machine) |
| `docker compose -f compose.yaml up` | only `compose.yaml` (what production runs) |
| `docker compose -f compose.yaml -f compose.prod.yaml up` | the files you name, merged in order (chapter 22) |

Merging rules are simple: a later file's single values (`command`, `image`) replace earlier ones; lists like `ports`
and `environment` are combined.

But `--reload` alone does nothing useful yet: it watches the files **inside** the container, and your edits are made
in your workspace. Something has to carry them across.
:::

:::step{type=concept title="Compose Watch"}
A Formula One pit crew changes all four tyres in a few seconds, with the car still in the race: nobody builds a new car.
Compose Watch changes the files inside a running container the same way, instead of rebuilding the image.

:::photo{src="/lesson-images/docker/formula-one-pit-stop.webp" alt="A Formula One car stopped in the pit lane, surrounded by about twenty mechanics in red overalls changing its tyres" credit="eskandar" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3APit_stop_raikkonen.jpg"}
A pit stop at the Malaysian Grand Prix, 2009: the car stays in the race.
:::

**Compose Watch** watches files in your workspace and, when they change, does something to a service. These are the three
actions you will use most:

| Action | Does | For |
|---|---|---|
| `sync` | copies the changed files into the running container, at `target` | code that the program reloads by itself |
| `rebuild` | builds the image again and replaces the container | changes that need a build (new packages) |
| `sync+restart` | copies the files, then restarts the container | configuration a program reads only at start |

Rules live under each service, in `develop.watch`. Here is a notice page that is copied into its image, with two rules:

```bash run
mkdir -p /tmp/notice/html && cd /tmp/notice
echo "Route 4 runs late" > html/index.html
printf 'FROM nginxinc/nginx-unprivileged:1.30-alpine\nCOPY html/ /usr/share/nginx/html/\n' > Dockerfile
cat > compose.yaml <<'END'
name: notice
services:
  page:
    build: .
    ports: ["8091:8080"]
    develop:
      watch:
        - action: sync
          path: ./html
          target: /usr/share/nginx/html
        - action: rebuild
          path: ./Dockerfile
END
docker compose up -d --build 2>&1 | grep -E "Started|rror"
nohup docker compose watch --no-up > watch.log 2>&1 & echo $! > watch.pid
for i in $(seq 30); do grep "Watch enabled" watch.log && break; sleep 1; done
curl -s --retry 5 --retry-all-errors localhost:8091
echo "Route 4 is on time again" > html/index.html; sleep 3
curl -s localhost:8091; tail -1 watch.log
```

```text
 Container notice-page-1 Started
Watch enabled
Route 4 runs late
Route 4 is on time again
Syncing service "page" after 1 changes were detected
```

`path` is in your workspace, relative to the Compose file; `target` is inside the container. The first rule copies every
change in `html/` to the folder nginx serves: the new text was there without a new image. The second rule builds the image
again when the `Dockerfile` changes, because no copying can replace a build.

`docker compose watch` starts the project if needed and keeps watching until you stop it. `--no-up` watches only. In a
terminal of its own you stop it with Ctrl + C. Here the `&` behind the command put it in the background. (Your terminal answers
such a line with something like `[1] 4711`, the number of the new process.) That number is also in `watch.pid`, to stop it:

```bash run
cd /tmp/notice && kill $(cat watch.pid); docker compose down 2>&1 | grep Removed
```

```text
 Container notice-page-1 Removed
 Network notice_default Removed
```

Why not just bind-mount a folder (`-v ./html:/usr/share/nginx/html`), as in chapter 0? It works on Linux, and many teams do it.
Watch copies files instead of sharing a folder, which behaves the same on Docker Desktop for Windows and macOS (where
shared folders are slow and their file events unreliable), never lets the container change your files, and knows when
a rebuild is needed.
:::

:::step{type=task task=watch_rules title="Your turn: an edit, live in a second" file="14-dev-loop/compose.override.yaml" line="6-7"}
In `14-dev-loop/compose.override.yaml`, replace the TODO under `api` with two watch rules (a new key of `api`, at the same
level as `command:`):

- a change in the code, `api/app`, is **copied** to the place where the image keeps the code, and nothing starts again: uvicorn loads
  changed code by itself. Look into `api/Dockerfile` for that place: `WORKDIR` and the last `COPY` tell you;
- a change in `api/requirements.txt` **rebuilds** the image, because new packages have to be installed.

Then start watching, in the background as before. The loop shows the first thing that Watch says: `Watch enabled`, or what is
wrong with your rules:

```bash run
cd /workspace/14-dev-loop
nohup docker compose watch --no-up > /tmp/watch.log 2>&1 & echo $! > /tmp/watch.pid
for i in $(seq 30); do grep -v nohup /tmp/watch.log && break; sleep 1; done
```

```text
Watch enabled
```

Now the station master's wish: `/api/config` should also say whether night routes are on. `sed` makes that change in
`api/app/main.py` (in the function `config()`), and the loop asks the API until the answer has it:

```bash run
cd /workspace/14-dev-loop
sed -i 's/"refresh_s": REFRESH_S}/"refresh_s": REFRESH_S, "night_routes": True}/' api/app/main.py
start=$(date +%s%N)
for i in $(seq 100); do curl -s localhost:8080/api/config | grep night && break; sleep 0.2; done
echo; echo "live after $(( ($(date +%s%N) - start) / 1000000 )) ms"
tail -1 /tmp/watch.log; docker compose logs api 2>&1 | grep -i "detected changes" | tail -1
```

```text
{"city":"Varunpur","refresh_s":5,"night_routes":true}

live after 2292 ms
Syncing service "api" after 2 changes were detected
api-1  | WARNING:  StatReload detected changes in 'app/main.py'. Reloading...
```

**2.3 seconds** from saving the file to the running API answering with the change, on a very busy machine: Watch synced the file,
uvicorn reloaded. No image was built. (Watch counts every file event it sees; one save can be more than one.) Try it by hand as
well: open `api/app/main.py` in the editor, change `True` to `False`, save, and ask with
`curl -s localhost:8080/api/config`.

If you save a file with a mistake in it, the program behind uvicorn's reloader is down, and `curl` does not say so: it waits, without
a word, until you save a better file (Ctrl + C ends the wait). `docker compose logs api` shows what is wrong. After a forgotten `}`
its last lines are:

```text
api-1  |   File "/app/app/main.py", line 87
api-1  |     return {"city": CITY, "refresh_s": REFRESH_S, "night_routes": True
api-1  |            ^
api-1  | SyntaxError: '{' was never closed
```

The rebuild rule works too. Add a package, and watch the container being replaced:

```bash run
cd /workspace/14-dev-loop
echo "six==1.17.0" >> api/requirements.txt
for i in $(seq 90); do docker compose exec api pip list 2>&1 | grep "^six" && break; sleep 1; done
grep -E "Rebuilding|Recreated|Started" /tmp/watch.log
```

```text
six               1.17.0
Rebuilding service(s) ["api"] after changes were detected...
 Container busboard-api-1 Recreated
 Container busboard-api-1 Started
```

When you have seen enough, stop watching, and then take the package out again. In that order: otherwise Watch would build once more.

```bash run
kill $(cat /tmp/watch.pid); sleep 1; ps -o cmd= -p $(cat /tmp/watch.pid) || echo "nobody watches any more"
sed -i "/six==/d" /workspace/14-dev-loop/api/requirements.txt
```

```text
nobody watches any more
```

Check runs its own watch, writes a small file into `api/app/`, and expects it inside the container.

The usual slip: **the target one folder too high.** `COPY app/ ./app/` in `/app` puts the code at `/app/app`. With `/app` as
the target, the files land beside the code instead of in it, and uvicorn never uses the new ones.

Press **Check**.
:::

:::step{type=concept title="Profiles and include"}
Some containers help **people** but are not part of the system: a database browser, a mail catcher, a load generator.
They should be one command away, and never started by accident in production.

**Profiles** do that. A service with a `profiles:` list is left out of every command unless you ask for one of its profiles.
**Include** keeps such services in a file of their own: `include:` at the top level of `compose.yaml` lists other Compose
files, and their services join the project as if they were written there.

The small shop has a cleaner who comes only at night. Nothing has to run to see how this works; `docker compose config`
only reads the files:

```bash run
mkdir -p /tmp/shop && cd /tmp/shop
cat > cleaning.yaml <<'END'
services:
  cleaner:
    image: busybox:1.38
    command: echo "sweeping"
    profiles: [night]
END
cat > compose.yaml <<'END'
name: shop
include:
  - cleaning.yaml
services:
  door:
    image: busybox:1.38
    command: echo "the shop is open"
END
echo "by day:";   docker compose config --services
echo "by night:"; docker compose --profile night config --services
```

```text
by day:
door
by night:
cleaner
door
```

The option `--profile NAME` stands between `docker compose` and the command, and works with every command: `up`, `ps`,
`logs`, `down`. Included services can reach the others by name. A team can share one such file across many projects,
maintained in one place.

Busboard's tool is **Adminer**, a database browser in one image (167 MB): a web page that logs in to Postgres and shows its tables. Its environment variable `ADMINER_DEFAULT_SERVER` fills in the server name for you.
:::

:::step{type=task task=profiles_include title="Your turn: tools behind a profile" file="14-dev-loop/compose.yaml" line="1-6"}
1. Create `14-dev-loop/tools.yaml` with one service, **`adminer`**: the image `adminer:6.3.2`, the default server `db`, and
   its port 8080 published as `8090`. It belongs to a profile named `tools`.
2. In `compose.yaml`, replace the TODO near the top, so that `tools.yaml` is part of the project.

Compare the two views:

```bash run
cd /workspace/14-dev-loop
echo "without:"; docker compose config --services
echo "with the profile:"; docker compose --profile tools config --services
docker compose --profile tools up -d adminer 2>&1 | grep -E "Image|Started|rror|failed|yaml|invalid"
curl -s --retry 5 --retry-all-errors -o /dev/null -w "adminer answers %{http_code}\n" localhost:8090/
```

```text
without:
cache
db
migrate
api
feed
web
with the profile:
cache
db
migrate
api
web
adminer
feed
 Image adminer:6.3.2 Pulling
 Image adminer:6.3.2 Pulled
 Container busboard-adminer-1 Started
adminer answers 200
```

Without the profile, Busboard's own six services (`migrate` included); with it, `adminer` too. (Compose lists services in
no fixed order.) On your own computer you would now open `http://localhost:8090`, choose **PostgreSQL** as the system (the form
starts with MySQL), and log in as `postgres` with the password `busboard`. The Preview tab of this lab shows port 8080 only, so here
`curl` has to be enough to see it answer.

Put the tool away when you are done, with the profile once more. A plain `docker compose down` does not see it, and would leave it
running:

```bash run
cd /workspace/14-dev-loop
docker compose --profile tools down adminer 2>&1 | grep -E "Removed|rror"
```

```text
 Container busboard-adminer-1 Removed
```

The usual slip: **a profile without the brackets.** Compose wants a list. `docker compose config` refuses the file and says
which key is wrong: `services.adminer.profiles must be a array`.

Press **Check**.
:::

:::step{type=history title="Compose for development"}
Compose was born as a development tool (Fig, chapter 11) and kept growing in that direction. **Profiles** arrived in
2021, so optional services stopped needing separate files. **Include** and **Compose Watch** arrived in 2023, after
years of teams writing their own file-sync scripts and wrestling with bind mounts that were slow on Docker Desktop.

:::solved
**One description, two uses.** The same `compose.yaml` that production runs is the base of every developer's loop;
the override file and Watch add only what development needs.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is `--reload` in `compose.override.yaml` and not in `compose.yaml`?
:::
- [ ] Compose does not allow `--reload` in the main file
- [ ] The override file is read first, so the API starts faster
- [x] Production runs without it
:::explain
Production runs `compose.yaml` alone (with `-f`), where an API must not restart itself whenever a file changes. Keep that
description clean, and put everything that exists only for developers in the override. Then the image and its settings are
the same everywhere, and only the extras differ.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You add a new package to `requirements.txt` while `docker compose watch` runs with only a `sync` rule for `./api/app`.
What happens?
:::
- [x] Nothing
- [ ] The sync copies the file, and the package is there
- [ ] Compose restarts the container, and the package is there
:::explain
`requirements.txt` is not under a watched path. Even if it were, sync only copies files; it does not run `pip`. Anything
that changes the image itself (packages, the Dockerfile) needs a `rebuild` rule.
:::
:::

:::step{type=deep-dive title="Go deeper: ignore rules, attach and debugging"}
**What Watch ignores.** Watch skips what `.dockerignore` excludes, so with the rules `**/__pycache__/` and `**/*.pyc` of
chapter 5, Python's compiled files are never synced. A rule can have its own `ignore:` list too.

**Two more actions.** `restart` only restarts the container, and `sync+exec` copies the files and then runs a command in the
container, for example to make a server read its configuration again without a restart.

**Watching several services.** Every service with `develop.watch` is watched; the web front could `sync+restart` its
`nginx.conf` if it were copied into the image instead of bind-mounted.

**Logs while watching.** `docker compose watch` prints only Watch's own lines; `docker compose logs -f api` in another
terminal shows the program. `docker compose up --watch` does both in one terminal.

**Debuggers.** A Python debugger can run inside a container (`debugpy` listening on a port), and editors like VS Code
attach to it through a published port, or open the container itself as a workspace (Dev Containers): the whole
development environment described in the repository, the same for every developer.
:::

:::step{type=recap}
You can now:

- explain how `compose.override.yaml` is merged, and keep development settings out of production's file;
- set up Compose Watch with `sync` and `rebuild` rules, and see an edit live in a second or two;
- choose between `sync`, `rebuild` and `sync+restart`, and between Watch and bind mounts;
- keep people's tools in an included file behind a profile, started only with `--profile`.

Part 3 is done: Busboard is five services that start in order, heal their own start-up, keep their data, and change
in a second while you work. Next, Part 4 and chapter 15: running it like production. Limits, restarts, and failures
on purpose.
:::
