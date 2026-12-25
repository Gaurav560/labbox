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
    image: redis:8.12-alpine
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

A conductor's full score puts every instrument's part on one page, and the whole orchestra plays from it together.
`compose.yaml` is that score for Busboard: every service, in one file, started together.

:::photo{src="/lesson-images/docker/orchestra-score.webp" alt="An open orchestral score on a stand, its page showing many lines of music, one for each instrument" credit="Gerarus" license="CC BY-SA 4.0" source="https://commons.wikimedia.org/wiki/File%3ANabucco%2C_score%2C_2014.jpg"}
The score of Verdi's Nabucco at the Bolshoi Theatre: every part of the orchestra on one page.
:::

Two things Compose does without being asked:

- It creates a **network for the project**, `busboard_default`, and puts every service on it. The service names
  (`db`, `cache`, `api`, ...) are the DNS names, exactly as on `busnet` in chapter 10. That is why the API's defaults,
  `db` and `cache`, will just work. (One network for all is the default. "Go deeper" has the lines for two.)
- It names containers `PROJECT-SERVICE-NUMBER` (`busboard-api-1`), and labels them, so `docker compose` commands
  find their own containers and nothing else.

The file also has two TODOs; first, read what is wrong with it as it stands.
:::

:::step{type=try title="What Compose thinks of the file"}
Clear chapter 10's containers away first (they hold port 8080 and their names would only confuse), then ask Compose
which services the file describes:

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker rm -f api db cache
cd /workspace/11-compose
docker compose config --services
```

```text
WARN[0000] /workspace/11-compose/compose.yaml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion
cache
db
```

Two services, and a warning: the `version: "3.8"` line at the top is **obsolete**. Old Compose files needed it;
today's Compose follows the Compose Specification and ignores it. Start what is there and look:

```bash run
cd /workspace/11-compose
docker compose up -d 2>&1 | grep -E "Image|Network|Started"
docker compose ps --format "table {{.Service}}\t{{.State}}\t{{.Ports}}"
docker compose down 2>&1 | grep Removed
```

```text
 Network busboard_default Creating
 Network busboard_default Created
 Container busboard-db-1 Started
 Container busboard-cache-1 Started
WARN[0000] /workspace/11-compose/compose.yaml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion
SERVICE   STATE     PORTS
cache     running   6379/tcp
db        running   0.0.0.0:5432->5432/tcp, [::]:5432->5432/tcp
 Container busboard-cache-1 Removed
 Container busboard-db-1 Removed
 Network busboard_default Removed
```

Compose prints a line for every small step; the `grep` keeps the ones that matter. `up -d` fetched the images that were
missing, created the project's network and both containers, and started them in the background. `ps` lists them. `down`
stopped and removed them, and the network. And `db` publishes 5432 to the world, the very thing chapter 10 removed. The
warning and the port get fixed in the second task.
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

:::step{type=try title="A small project, from docker run to YAML"}
Before you describe Busboard, here is a complete small project: a kiosk at the bus stand with two containers. The first
writes the time into a volume every minute. The second is a web server with one page. By hand, that would be:

```bash
docker build -t kiosk-clock:1 clock
docker volume create minutes
docker run -d --name clock --init -v minutes:/data kiosk-clock:1
docker run -d --name page -v ./page:/usr/share/nginx/html:ro -p 8090:8080 nginxinc/nginx-unprivileged:1.30-alpine
```

And as a Compose file:

```bash run
mkdir -p /tmp/kiosk/page /tmp/kiosk/clock && cd /tmp/kiosk
echo "<h1>Platform 3: Old Fort</h1>" > page/index.html
cat > clock/Dockerfile <<'END'
FROM busybox:1.38
CMD ["sh", "-c", "while true; do date >> /data/minutes.txt; sleep 60; done"]
END
cat > compose.yaml <<'END'
name: kiosk

services:
  clock:
    build: ./clock
    image: kiosk-clock:1
    init: true
    volumes:
      - minutes:/data

  page:
    image: nginxinc/nginx-unprivileged:1.30-alpine
    volumes:
      - ./page:/usr/share/nginx/html:ro
    ports:
      - "8090:8080"
    depends_on: [clock]

volumes:
  minutes:
END
docker compose up -d --build 2>&1 | grep -E "Image|Network|Volume|Started"
docker compose ps --format "table {{.Service}}\t{{.Image}}\t{{.Ports}}"
curl -s --retry 5 --retry-all-errors localhost:8090
```

```text
 Image nginxinc/nginx-unprivileged:1.30-alpine Pulling
 Image nginxinc/nginx-unprivileged:1.30-alpine Pulled
 Image kiosk-clock:1 Building
 Image kiosk-clock:1 Built
 Volume kiosk_minutes Creating
 Network kiosk_default Creating
 Volume kiosk_minutes Created
 Network kiosk_default Created
 Container kiosk-clock-1 Started
 Container kiosk-page-1 Started
SERVICE   IMAGE                                     PORTS
clock     kiosk-clock:1
page      nginxinc/nginx-unprivileged:1.30-alpine   0.0.0.0:8090->8080/tcp, [::]:8090->8080/tcp
<h1>Platform 3: Old Fort</h1>
```

Read the file against the four commands above it; every option has its place:

- `clock` has both `build:` and `image:`. Compose builds the folder, and gives the result that name. (If you leave out `--build` and
  the image is not there yet, Compose first asks a registry for it. You then see `pull access denied for kiosk-clock`, and after it the
  build. No harm is done.)
- `./page:...` starts with a dot and a slash: a folder next to the file, a **bind mount**. `minutes:/data` is only a name:
  a **named volume**. A named volume is used under a service, and declared once more at the end of the file, under a
  `volumes:` key of its own.
- `depends_on` makes Compose start `clock` before `page`.
- Indentation is the structure in YAML. A service's keys stand under its name, two spaces further in. Tabs are not allowed.

When you are done with a project, `down` clears it away. With `-v` it takes the volumes too:

```bash run
cd /tmp/kiosk && docker compose down -v 2>&1 | grep Removed
```

```text
 Container kiosk-page-1 Removed
 Container kiosk-clock-1 Removed
 Volume kiosk_minutes Removed
 Network kiosk_default Removed
```
:::

:::step{type=task task=compose_up title="Your turn: all of Busboard in one file" file="11-compose/compose.yaml" line="16-18"}
In `11-compose/compose.yaml`, replace the `compose_up` TODO (under `services:`, after `cache`) with three services:

1. **`api`** is built from the folder `api`, and the built image is called `busboard-api:0.7`. It starts after `db` and
   `cache`.
2. **`feed`** is built from the folder `feed`, and its image is called `busboard-feed:2.0`. It runs with Docker's init in
   front (chapter 7's zombies), and starts after `cache`.
3. **`web`** runs a ready image, `nginxinc/nginx-unprivileged:1.30-alpine`. Two things from your folder go into it, both
   read-only: the file `web/nginx.conf` as `/etc/nginx/conf.d/default.conf`, and the folder `web/html` as
   `/usr/share/nginx/html`. It publishes port `8080`, and starts after `api`.

Open `web/nginx.conf` too: its `proxy_pass http://api:8080;` finds the API by its service name.

Build and start everything. The first build fetches the full Python image, so it takes a minute or two:

```bash run
cd /workspace/11-compose
docker compose up -d --build 2>&1 | grep -E "Image|Started|rror|failed|yaml|invalid"
docker compose ps --format "table {{.Service}}\t{{.Image}}\t{{.State}}\t{{.Ports}}"
```

```text
time="2026-12-25T08:29:03Z" level=warning msg="/workspace/11-compose/compose.yaml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion"
 Image busboard-api:0.7 Building
 Image busboard-feed:2.0 Building
 Image busboard-feed:2.0 Built
 Image busboard-api:0.7 Built
 Container busboard-cache-1 Started
 Container busboard-db-1 Started
 Container busboard-feed-1 Started
 Container busboard-api-1 Started
 Container busboard-web-1 Started
WARN[0000] /workspace/11-compose/compose.yaml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion
SERVICE   IMAGE                                     STATE     PORTS
api       busboard-api:0.7                          running   8080/tcp
cache     redis:8.12-alpine                         running   6379/tcp
db        postgres:19-alpine                        running   0.0.0.0:5432->5432/tcp, [::]:5432->5432/tcp
feed      busboard-feed:2.0                         running
web       nginxinc/nginx-unprivileged:1.30-alpine   running   0.0.0.0:8080->8080/tcp, [::]:8080->8080/tcp
```

Started in dependency order: the database and the cache first, the web front last. (The warning and `db`'s open port are
still there; they go in the second task.) Open the **Preview** tab: the board now
says "live" at the bottom, with its age in seconds.

The last words of the `grep`, from `rror` to `invalid`, let Docker's complaints through: about a slip in the file, or a build that
failed. (That is why the warning shows twice now. Behind a `|`, Compose writes it in a longer form.) After an error nothing new
runs, or only a part of it. Then repair the file, type `docker compose down`, and start again with the same `up`. The `down` matters:
an `up` that broke off half way can leave a container behind under another name, which the next `up` does not repair. What lies in
volumes stays.

Ask the board from the terminal too:

```bash run
curl -sf --retry 5 --retry-all-errors localhost:8080/api/arrivals | python3 -m json.tool | head -12
```

```text
{
    "city": "Varunpur",
    "updated": "08:29:09",
    "served_by": "62140ad0a004",
    "source": "live",
    "age_s": 0.7,
    "routes": [
        {
            "route": "1",
            "name": "Railway Station to Old Fort",
            "next_min": 2,
            "then_min": 10
```

The usual slip: **`web` does not wait for `api`.** Then nginx may start before the API's container exists, fail to look up
the name `api`, and stop:

```text
nginx: [emerg] host not found in upstream "api" in /etc/nginx/conf.d/default.conf:7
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

After a break of yours the machine was stopped, and so are the project's containers. `docker compose up -d` in the chapter's folder
starts them again, and the data is still in the volumes. That holds for every chapter from here on.

Look at what the feed worker is doing:

```bash run
cd /workspace/11-compose
docker compose logs feed
docker compose exec cache redis-cli dbsize
docker compose exec cache redis-cli ttl bus:VCB-100
```

```text
WARN[0000] /workspace/11-compose/compose.yaml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion
feed-1  | feed worker started, publishing to redis://cache:6379/0
feed-1  | round 1: 40 buses, arrivals published
WARN[0000] /workspace/11-compose/compose.yaml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion
(integer) 41
WARN[0000] /workspace/11-compose/compose.yaml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion
(integer) 89
```

41 keys in Redis: 40 buses, each kept for 90 seconds (`ttl` says how many are left), plus `board:arrivals`. Now stop the
feed and watch the board notice:

```bash run
cd /workspace/11-compose
docker compose stop feed; sleep 12
curl -s localhost:8080/api/arrivals | grep -o '"age_s":[0-9.]*'
docker compose start feed
```

```text
WARN[0000] /workspace/11-compose/compose.yaml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion
[+] stop 1/1
 ✔ Container busboard-feed-1 Stopped                                                  1.5s
"age_s":14.6
WARN[0000] /workspace/11-compose/compose.yaml: the attribute `version` is obsolete, it will be ignored, please remove it to avoid potential confusion
[+] start 1/1
 ✔ Container busboard-feed-1 Started                                                  1.0s
```

More than 14 seconds old: from ten seconds on, the board's footer turns red and says "arrivals frozen". That is how a real
arrivals board should fail: visibly, and without lying.
:::

:::step{type=task task=compose_tidy title="Your turn: tidy the file" file="11-compose/compose.yaml" line="1-21"}
Make `compose.yaml` what a reviewer expects in 2026:

1. no warning any more: the obsolete line goes;
2. no published port on `db` (the API reaches it on the project's network);
3. the database's data in a named volume called `db-data`, used and declared the same way as the kiosk's `minutes`. The
   folder is the one where Postgres 19 keeps its data (chapter 4).

Delete the `compose_tidy` TODO. Apply the changes (Compose recreates only what changed), look at what `down` keeps, and
start everything again for Check:

```bash run
cd /workspace/11-compose
docker compose up -d 2>&1 | grep -E "Volume|Started|rror|failed|yaml|invalid"
docker compose down 2>&1 | grep Removed
docker volume ls --filter name=busboard
docker compose up -d 2>&1 | grep -E "Volume|Started|rror|failed|yaml|invalid"
```

```text
 Volume busboard_db-data Creating
 Volume busboard_db-data Created
 Container busboard-db-1 Started
 Container busboard-web-1 Removed
 Container busboard-api-1 Removed
 Container busboard-feed-1 Removed
 Container busboard-cache-1 Removed
 Container busboard-db-1 Removed
 Network busboard_default Removed
DRIVER    VOLUME NAME
local     busboard_db-data
 Container busboard-cache-1 Started
 Container busboard-db-1 Started
 Container busboard-api-1 Started
 Container busboard-feed-1 Started
 Container busboard-web-1 Started
```

The volume is named after the project (`busboard_db-data`) and survives `down`. Only `docker compose down -v` removes it, and
then it says so:

```text
 Container busboard-web-1 Removed
 Container busboard-feed-1 Removed
 Container busboard-api-1 Removed
 Container busboard-cache-1 Removed
 Container busboard-db-1 Removed
 Volume busboard_db-data Removed
 Network busboard_default Removed
```

The usual slip: **the volume used but not declared.** `docker compose config` stops with
`service "db" refers to undefined volume db-data`. Named volumes must be listed under the top-level `volumes:`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
In `compose.yaml`, how does the `api` service reach the database?
:::
- [ ] Through port 5432 of this machine, which `db` has to publish
- [x] By its service name, `db`
- [ ] At `localhost`, because one project shares one container
:::explain
Compose creates a network for the project. Every service is on it, and each service name is a DNS name there. No ports
needed, no addresses written down.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The database keeps its files in a named volume. You run `docker compose down` and then `docker compose up -d`. Is the data still there?
:::
- [x] Yes
- [ ] No, because `down` removes everything that `up` has made
- [ ] Only if you ran `docker compose stop` before it
:::explain
`down` removes the containers and the network, and keeps named volumes. It is safe for data; `down -v` is not. Be careful
with `-v` on any machine whose data matters.
:::
:::

:::step{type=deep-dive title="Go deeper: what Compose is, and is not"}
**One machine.** Compose runs containers on one Docker Engine. It is how teams run a whole system on a laptop, a test
machine or a small server, and how most local development with containers works. Spreading services over many
machines, replacing failed ones and scaling with load is what an orchestrator like Kubernetes does.

**Reading the final configuration.** `docker compose config` prints the file as Compose understands it after merging
every file and filling in every default: the best way to check what will really happen.

**Two networks.** In chapter 10 you made two: `front`, for whoever may talk to the API, and `busnet`, for Busboard's own containers. A
Compose file needs one more key for that. The networks are declared at the end of the file, like volumes, and each service names the ones
it joins. (The inner network, chapter 10's `busnet`, is called `back` here.)

```yaml
services:
  web:
    networks: [front]
  api:
    networks: [front, back]
  db:
    networks: [back]

networks:
  front:
  back:
```

A service with `networks:` is no longer on the project's default network, so `web` finds `api`, and not `db`.

**Two copies of a service.** `docker compose up -d --scale feed=2` would run two feed workers (`busboard-feed-1` and
`-2`). A service that publishes a fixed port cannot be scaled that way, since only one container can hold the port;
chapter 22 scales the API behind the web front instead.

**Compose and `docker run` agree.** Everything in a Compose file is a `docker run` option underneath;
`docker inspect busboard-api-1` shows the same fields you have read all course, plus Compose's labels
(`com.docker.compose.project`, `com.docker.compose.service`).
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
