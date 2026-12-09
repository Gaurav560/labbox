:::step{type=story title="Five long commands"}
Look at what starting Busboard takes now. A network. Postgres with its password and its volume. Redis. The API, built
from its folder. And today two more: the **feed worker**, which reads the buses' positions every two seconds and
publishes live arrivals into Redis, and a **web front**, an nginx server that serves the board page and passes `/api`
requests on to the API. Five `docker run` commands with a dozen options each, in the right order, every time, on every
machine.

Nobody remembers that, and a shell script of `docker run` lines is hard to read and harder to change. What you want is
a description of the whole system, kept with the code: which services exist, what each is built from, how they
connect, where their data lives. Then one command to make the machine match it.

That is **Docker Compose**: a YAML file that describes containers, networks and volumes, and a command,
`docker compose`, that creates, starts, stops and removes them together.

:::mission
Describe all five of Busboard's services in one `compose.yaml`, start them with one command, watch the board go live
in the Preview tab, then tidy the file the way it is done in 2026.
:::
:::

:::step{type=concept title="A Compose file" file="11-compose/compose.yaml" line="1-20"}
Open `11-compose/compose.yaml`. It already describes two services (two of its lines are wrong in 2026; the next step
shows which):

```yaml
version: "3.8"
name: busboard

services:
  db:
    image: postgres:19-alpine
    environment:
      POSTGRES_PASSWORD: busboard
    ports:
      - "5432:5432"

  cache:
    image: redis:8.6-alpine
```

| Key | Means | The `docker run` it replaces |
|---|---|---|
| `name: busboard` | the **project** name: every container, network and volume is named after it | (none: you picked names by hand) |
| `services:` | the containers to run, each under a name of your choice | one `docker run` each |
| `image:` | the image to run | the image argument |
| `build: ./api` | build the image from this folder's Dockerfile first | `docker build ./api` |
| `environment:` | environment variables | `-e` |
| `ports:` | published ports, as `"8080:8080"` | `-p` |
| `volumes:` | named volumes (`name:/path`) and bind mounts (`./folder:/path`) | `-v` |
| `depends_on:` | start these services first | starting them in order by hand |
| `init: true` | Docker's init as process 1 | `--init` |

A conductor's full score puts every instrument's part on one page, and the whole orchestra plays from it together. `compose.yaml` is that score for Busboard: every service, in one file, started together.

:::photo{src="/lesson-images/docker/orchestra-score.webp" alt="An open orchestral score on a stand, its page showing many lines of music, one for each instrument" credit="Gerarus" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ANabucco%2C_score%2C_2014.jpg"}
The score of Verdi's Nabucco at the Bolshoi Theatre: every part of the orchestra on one page.
:::

Two things Compose does without being asked:

- It creates a **network for the project**, `busboard_default`, and puts every service on it. The service names
  (`db`, `cache`, `api`, ...) are the DNS names, exactly as on `busnet` in chapter 10. That is why the API's defaults,
  `db` and `cache`, will just work.
- It names containers `PROJECT-SERVICE-NUMBER` (`busboard-api-1`), and labels them, so `docker compose` commands
  find their own containers and nothing else.

The file also has two TODOs; first, read what is wrong with it as it stands.
:::

:::step{type=try title="What Compose thinks of the file"}
Clear chapter 10's containers away first (they hold port 8080 and their names would only confuse), then ask Compose
which services the file describes:

```bash run
docker rm -f api db cache 2>/dev/null
cd /workspace/11-compose
docker compose config --services
```

```text
time="2026-12-09T04:09:15Z" level=warning msg="/workspace/11-compose/compose.yaml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion"
cache
db
```

Two services, and a warning: the `version: "3.8"` line at the top is **obsolete**. Old Compose files needed it;
today's Compose follows the Compose Specification and ignores it. Start what is there and look:

```bash run
docker compose up -d 2>&1 | tail -6
docker compose ps --format "table {{.Service}}\t{{.State}}\t{{.Ports}}"
docker compose down 2>&1 | tail -3
```

```text
 Container busboard-cache-1 Created 
 Container busboard-db-1 Created 
 Container busboard-db-1 Starting 
 Container busboard-cache-1 Starting 
 Container busboard-db-1 Started 
 Container busboard-cache-1 Started 
SERVICE   STATE     PORTS
cache     running   6379/tcp
db        running   0.0.0.0:5432->5432/tcp, [::]:5432->5432/tcp
 Container busboard-db-1 Removed 
 Network busboard_default Removing 
 Network busboard_default Removed 
```

`up -d` created the project's network and both containers and started them in the background; `down` stopped and
removed them, and the network. (The warning repeats with every command; it is left out above.) And `db` publishes
5432 to the world, the very thing chapter 10 removed. Both get fixed in the second task.
:::

:::step{type=history title="From Fig to Compose"}
:::before{title="Scripts of docker run lines"}
In 2013, the first year of Docker, every multi-container app was started by a shell script of `docker run` commands,
with `--link` options to connect them (chapter 10). Changing one service meant reading the whole script.
:::

In late 2013 two developers in London, Ben Firshman and Aanand Prasad, released **Fig**: a YAML file of services and a
`fig up` command. It was so obviously right that Docker bought their company, Orchard, in July 2014, and Fig became
**Docker Compose**: first the Python program `docker-compose`, then, from 2020, a rewrite in Go built into the Docker
command as `docker compose` (with a space). The old Python version stopped being maintained in 2023. The file format
became an open standard, the **Compose Specification**, which is why the `version:` line no longer means anything.
This machine has Compose v5.8.1.

:::solved
**The system, described in a file.** One file kept with the code, one command to make the machine match it, the same
on every laptop.
:::
:::

:::step{type=task task=compose_up title="Your turn: all of Busboard in one file" file="11-compose/compose.yaml" line="16-18"}
In `11-compose/compose.yaml`, replace the `compose_up` TODO (under `services:`, after `cache`) with three services:

1. **api**: `build: ./api`, `image: busboard-api:0.7` (the name to give the built image), and
   `depends_on: [db, cache]`;
2. **feed**: `build: ./feed`, `image: busboard-feed:2.0`, `init: true` (chapter 7's zombie lesson), and
   `depends_on: [cache]`;
3. **web**: `image: nginxinc/nginx-unprivileged:1.30-alpine`, with two read-only bind mounts,
   `./web/nginx.conf:/etc/nginx/conf.d/default.conf:ro` and `./web/html:/usr/share/nginx/html:ro`, publishing
   `"8080:8080"`, and `depends_on: [api]`.

Indentation is the structure in YAML: each service's keys are indented under its name, the same as `db`. Open
`web/nginx.conf` too: its `proxy_pass http://api:8080;` finds the API by its service name.

Build and start everything. The first build takes about a minute:

```bash run
cd /workspace/11-compose
docker compose up -d --build 2>&1 | grep -E "Started|Error"
sleep 5; docker compose ps --format "table {{.Service}}\t{{.Image}}\t{{.State}}\t{{.Ports}}"
```

```text
 Container busboard-cache-1 Started 
 Container busboard-db-1 Started 
 Container busboard-feed-1 Started 
 Container busboard-api-1 Started 
 Container busboard-web-1 Started 
SERVICE   IMAGE                                     STATE     PORTS
api       busboard-api:0.7                          running   8080/tcp
cache     redis:8.6-alpine                          running   6379/tcp
db        postgres:19-alpine                        running   5432/tcp
feed      busboard-feed:2.0                         running   
web       nginxinc/nginx-unprivileged:1.30-alpine   running   0.0.0.0:8080->8080/tcp, [::]:8080->8080/tcp
```

Started in dependency order: the cache and the database first, the web front last. Open the **Preview** tab: the
board, now saying "live, 1.5 s old". Ask it from the terminal too:

```bash run
curl -s localhost:8080/api/arrivals | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['source'], d['age_s'], 's old,', len(d['routes']), 'routes, served by', d['served_by'])"
```

```text
live 1.5 s old, 6 routes, served by fd04c737233f
```

The usual slip: **no `depends_on: [api]` on web.** Then nginx may start before the API container exists, fail to
look up the name `api`, and stop. When this lesson was written it happened on the first try:

```text
web-1  | nginx: [emerg] host not found in upstream "api" in /etc/nginx/conf.d/default.conf:7
```

`docker compose ps -a` shows `web` as `exited`, and `docker compose logs web` shows why. `depends_on` makes Compose
start `api` first. (It does not wait for the API to be *ready*; chapter 12 fixes that.)

Press **Check**.
:::

:::step{type=try title="Working with a running project"}
Compose's commands work on the whole project, or on one service when you name it:

| Command | Does |
|---|---|
| `docker compose ps` | the project's containers |
| `docker compose logs -f feed` | one service's logs, following (Ctrl + C to stop following) |
| `docker compose exec cache redis-cli dbsize` | a command in a running service |
| `docker compose stop feed` / `start feed` | stop or start one service |
| `docker compose up -d --build api` | rebuild and replace one service |
| `docker compose down` | stop and remove the containers and network (volumes stay) |
| `docker compose down -v` | the same, and the volumes too |

Look at what the feed worker is doing:

```bash run
docker compose logs feed
docker compose exec cache redis-cli dbsize
docker compose exec cache redis-cli ttl bus:VCB-100
```

```text
feed-1  | feed worker started, publishing to redis://cache:6379/0
feed-1  | round 1: 40 buses, arrivals published
41
88
```

41 keys in Redis: 40 buses, each kept for 90 seconds (`ttl` says 88 seconds left), plus `board:arrivals`. Now stop the
feed and watch the board notice:

```bash run
docker compose stop feed 2>&1 | tail -1; sleep 12
curl -s localhost:8080/api/arrivals | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['source'], d['age_s'], 's old')"
docker compose start feed 2>&1 | tail -1
```

```text
 Container busboard-feed-1 Stopped 
live 14.1 s old
 Container busboard-feed-1 Started 
```

14 seconds old: the board's footer turns red and says "arrivals frozen". That is how a real arrivals board should
fail: visibly, and without lying.
:::

:::step{type=task task=compose_tidy title="Your turn: tidy the file" file="11-compose/compose.yaml" line="1-21"}
Make `compose.yaml` what a reviewer expects in 2026:

1. delete the `version: "3.8"` line;
2. remove the `ports:` from `db` (the API reaches it on the project's network);
3. give `db` a named volume: under `db`, `volumes: [db-data:/var/lib/postgresql]` (or as a list item on its own line),
   and at the end of the file a top-level `volumes:` key that declares it:

```yaml
volumes:
  db-data:
```

Delete the `compose_tidy` TODO. Apply the changes (Compose recreates only what changed) and look at what `down`
keeps:

```bash run
cd /workspace/11-compose
docker compose up -d >/dev/null 2>&1
docker compose down 2>&1 | tail -4; docker volume ls --filter name=busboard
```

```text
 Container busboard-cache-1 Removing 
 Container busboard-cache-1 Removed 
 Network busboard_default Removing 
 Network busboard_default Removed 
DRIVER    VOLUME NAME
local     busboard_db-data
```

The volume is named after the project (`busboard_db-data`) and survives `down`. Only `down -v` removes it:

```text
 Volume busboard_db-data Removing 
 Network busboard_default Removing 
 Volume busboard_db-data Removed 
 Network busboard_default Removed 
```

Start the project again before you press Check: `docker compose up -d`.

The usual slip: **the volume used but not declared.** `docker compose config` stops with
`service "db" refers to undefined volume db-data`. Named volumes must be listed under the top-level `volumes:`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In `compose.yaml`, how does the `api` service reach the database?
:::
- [ ] Through the port `db` publishes
- [x] By the service name `db`, on the network Compose creates for the project
- [ ] Compose copies the database into the API's container
:::explain
Every service of a project is on its default network, and each service name is a DNS name there. No ports needed,
no addresses written down.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You run `docker compose down` and then `docker compose up -d`. Is the database's data still there?
:::
- [x] Yes: `down` removes containers and the network, but keeps named volumes
- [ ] No: `down` removes everything
- [ ] Only if you ran `docker compose stop` first
:::explain
`down` is safe for data; `down -v` is not. Be careful with `-v` on any machine whose data matters.
:::
:::

:::step{type=deep-dive title="Go deeper: what Compose is, and is not"}
**One machine.** Compose runs containers on one Docker Engine. It is how teams run a whole system on a laptop, a test
machine or a small server, and how most local development with containers works. Spreading services over many
machines, replacing failed ones and scaling with load is what an orchestrator like Kubernetes does (the next course).

**Reading the final configuration.** `docker compose config` prints the file as Compose understands it after merging
every file and filling in every default: the best way to check what will really happen.

**Two copies of a service.** `docker compose up -d --scale feed=2` would run two feed workers (`busboard-feed-1` and
`-2`). A service that publishes a fixed port cannot be scaled that way, since only one container can hold the port;
chapter 22 scales the API behind the web front instead.

**Compose and `docker run` agree.** Everything in a Compose file is a `docker run` option underneath; `docker inspect
busboard-api-1` shows the same fields you have read all course, plus Compose's labels (`com.docker.compose.project`,
`com.docker.compose.service`).
:::

:::step{type=recap}
You can now:

- describe a multi-container system in `compose.yaml`: services, `build`, `image`, `environment`, `ports`, `volumes`,
  `depends_on`, `init`;
- explain the project, its default network and its naming;
- start, inspect, follow, stop and remove a project, or one service of it;
- tell `down` from `down -v`, and declare named volumes;
- tell the story from Fig (2013) to Compose v5;
- run Busboard's five services and see the board go live.

Next, chapter 12: "started" is not "ready". The API answers before the database does, and a crashed API keeps looking
healthy. Healthchecks fix both.
:::
