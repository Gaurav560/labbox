:::step{type=story title="Build, wait, look, repeat"}
The station master asks for one small thing: the API's settings should say whether night routes are on. You change one
line of `main.py`. Then: rebuild the image, recreate the container, wait for the healthcheck, ask the API. Half a
minute for one line. The next line, the same again. By lunchtime, a developer has spent an hour waiting for builds.

Containers made running software predictable. They must not make **writing** software slow. Today you set up the
loop that teams use every day: edit a file, and see the change in the running system in about a second, while the
production setup stays exactly as it was. Three Compose features do it:

- **Compose Watch** copies your edits into the running container (or rebuilds it when a rebuild is really needed);
- an **override file** holds development-only settings, kept apart from the production ones;
- **include** and **profiles** keep tools for people (a database browser) in their own file, started only on request.

:::mission
Set up Compose Watch so an edit to the API is live in about a second, then move a database tool into its own included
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
cd /workspace/14-dev-loop
docker compose up -d --build --wait >/dev/null 2>&1
docker compose config --format json | python3 -c "import sys,json; print(json.load(sys.stdin)['services']['api']['command'])"
```

```text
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
A Formula One pit crew changes all four tyres in a few seconds, with the car still in the race: nobody builds a new car. Compose Watch changes the files inside a running container the same way, instead of rebuilding the image.

:::photo{src="/lesson-images/docker/formula-one-pit-stop.webp" alt="A Formula One car stopped in the pit lane, surrounded by about twenty mechanics in red overalls changing its tyres" credit="eskandar" license="CC BY 2.0" source="https://commons.wikimedia.org/wiki/File%3APit_stop_raikkonen.jpg"}
A pit stop at the Malaysian Grand Prix, 2009: the car stays in the race.
:::

**Compose Watch** watches files in your workspace and, when they change, does one of three things to a service:

| Action | Does | For |
|---|---|---|
| `sync` | copies the changed files into the running container, at `target` | code that the program reloads by itself |
| `rebuild` | builds the image again and replaces the container | changes that need a build (new packages) |
| `sync+restart` | copies the files, then restarts the container | configuration a program reads only at start |

Rules live under each service, in `develop.watch`:

```yaml
    develop:
      watch:
        - action: sync
          path: ./api/app
          target: /app/app
        - action: rebuild
          path: ./api/requirements.txt
```

`path` is in your workspace, relative to the Compose file; `target` is inside the container. The first rule copies
any change in `api/app/` to `/app/app/`, where uvicorn's `--reload` notices it. The second rebuilds when the
dependencies change, because new packages must be installed into the image.

Then run `docker compose watch` (or `docker compose up --watch`): it starts the project if needed and keeps watching
until you stop it with Ctrl + C.

Why not just bind-mount the code (`-v ./api/app:/app/app`), as in chapter 0? It works on Linux, and many teams do it.
Watch copies files instead of sharing a folder, which behaves the same on Docker Desktop for Windows and macOS (where
shared folders are slow and their file events unreliable), never lets the container change your files, and knows when
a rebuild is needed.
:::

:::step{type=task task=watch_rules title="Your turn: an edit, live in a second" file="14-dev-loop/compose.override.yaml" line="6-7"}
In `14-dev-loop/compose.override.yaml`, replace the TODO under `api` with the `develop:` section above (indented
under `api:`, at the same level as `command:`). Start watching in a second terminal (the **+** above the terminal opens
one), or in the background as below, then change the API:

```bash run
cd /workspace/14-dev-loop
(docker compose watch --no-up > /tmp/watch.log 2>&1 &); sleep 3; cat /tmp/watch.log
```

```text
Watch enabled
```

`--no-up` watches without starting anything (the project already runs). Now, in `api/app/main.py`, find the
`config()` function and add `"night_routes": True` to what it returns, so the line reads
`return {"city": CITY, "refresh_s": REFRESH_S, "night_routes": True}`, and save. Ask the API, again and again, until
the change shows:

```bash run
s=$(date +%s.%N); for i in $(seq 40); do curl -s localhost:8080/api/config | grep -q night && break; sleep 0.25; done; e=$(date +%s.%N)
curl -s localhost:8080/api/config; echo; python3 -c "print(f'live after {$e-$s:.1f} s')"
tail -2 /tmp/watch.log; docker compose logs api 2>&1 | grep -iE "reload" | tail -1
```

```text
{"city":"Varunpur","refresh_s":5,"night_routes":true}
live after 1.2 s
Watch enabled
Syncing service "api" after 2 changes were detected
api-1  | WARNING:  StatReload detected changes in 'app/main.py'. Reloading...
```

**1.2 seconds** from saving the file to the running API answering with the change: Watch synced the file, uvicorn
reloaded. No image was built. (Watch counts every file event it sees; one save can be more than one.)

The rebuild rule works too. When this lesson was written, adding `six==1.17.0` to `api/requirements.txt` gave:

```text
Rebuilding service(s) ["api"] after changes were detected...
 Container busboard-api-1 Recreate 
 Container busboard-api-1 Recreated 
 Container busboard-api-1 Started 
```

Stop watching when you are done: `pkill -f "compose watch"` (or Ctrl + C in its terminal). Check runs its own watch,
writes a small file into `api/app/` and expects it inside the container within 15 seconds.

The usual slip: **`target: /app`** instead of `/app/app`. The files land one folder too high, beside the code instead
of in it, and uvicorn never sees a change. The image puts the code at `/app/app` (`WORKDIR /app`, `COPY app/ ./app/`).

Press **Check**.
:::

:::step{type=concept title="Profiles and include"}
Some containers help **people** but are not part of the system: a database browser, a mail catcher, a load generator.
They should be one command away, and never started by accident in production.

**Profiles** do that. A service with `profiles: [tools]` is left out of every command unless you ask for that
profile:

```bash
docker compose up -d                         # Busboard only
docker compose --profile tools up -d adminer # and the tool, on request
```

**Include** keeps them in their own file. At the top of `compose.yaml`:

```yaml
include:
  - tools.yaml
```

`tools.yaml` is a normal Compose file; its services join the project as if they were written in `compose.yaml`, and
they can reach Busboard's services by name. A team can share one `tools.yaml` (or an `observability.yaml`) across many
projects, maintained in one place.

The tool here is **Adminer**, a database browser in one small image (49 MB): a web page that logs in to Postgres and
shows tables. `ADMINER_DEFAULT_SERVER: db` fills in the server name for you.
:::

:::step{type=task task=profiles_include title="Your turn: tools behind a profile" file="14-dev-loop/compose.yaml" line="1-6"}
1. Create `14-dev-loop/tools.yaml` with one service, `adminer`: image `adminer:6.3.2`, `profiles: [tools]`,
   environment `ADMINER_DEFAULT_SERVER: db`, and port `"8090:8080"` (8081 is taken by chapter 3's board).
2. In `compose.yaml`, replace the TODO near the top with an `include:` of `tools.yaml`.

Compare the two views:

```bash run
cd /workspace/14-dev-loop
docker compose config --services
docker compose --profile tools config --services
docker compose --profile tools up -d adminer 2>&1 | tail -1; sleep 2
curl -s -o /dev/null -w "adminer answers %{http_code}\n" localhost:8090/
```

```text
cache
db
migrate
api
feed
web
db
cache
feed
migrate
api
web
adminer
 Container busboard-adminer-1 Started 
adminer answers 200
```

Without the profile, Busboard's own six services (`migrate` included); with it, `adminer` too. (Compose lists
services in no fixed order.) To use Adminer in a browser you would publish it and log in as `postgres` with the
password `busboard`; here, `curl` is enough to see it answer.

The usual slip: **`profiles: tools`** without the brackets. Compose wants a list, and `docker compose config` refuses
the file and says which key is wrong.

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
- [x] It is a development setting: production runs `compose.yaml` alone (with `-f`), where an API must not restart itself whenever a file changes
- [ ] The override file is read first
:::explain
Keep production's description clean, and put everything that exists only for developers in the override. Then the
image and its settings are the same everywhere, and only the extras differ.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You add a new package to `requirements.txt` while `docker compose watch` runs with only a `sync` rule for `./api/app`.
What happens?
:::
- [ ] The package is installed by the sync
- [x] Nothing: `requirements.txt` is not under a watched path, and even if it were synced, nothing installs it. It needs a `rebuild` rule
- [ ] Compose restarts the container
:::explain
Sync copies files; it does not run `pip`. Anything that changes the image itself (packages, the Dockerfile) needs a
rebuild.
:::
:::

:::step{type=deep-dive title="Go deeper: ignore rules, attach and debugging"}
**What Watch ignores.** Watch skips what `.dockerignore` excludes, so `__pycache__` folders and editor files are never
synced. A rule can have its own `ignore:` list too.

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
- set up Compose Watch with `sync` and `rebuild` rules, and see an edit live in about a second;
- choose between `sync`, `rebuild` and `sync+restart`, and between Watch and bind mounts;
- keep people's tools in an included file behind a profile, started only with `--profile`.

Part 3 is done: Busboard is five services that start in order, heal their own start-up, keep their data, and change
in a second while you work. Next, Part 4 and chapter 15: running it like production. Limits, restarts, and failures
on purpose.
:::
