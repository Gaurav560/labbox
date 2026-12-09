:::step{type=story title="Three containers that cannot find each other"}
Part 3 begins: Busboard stops being one container. Version 0.6 of the API reads the stops from **Postgres** and
checks the live positions in **Redis**, and both run in containers of their own. That is the normal shape of a
modern service: a program, a database and a cache, each in its own box, talking over the network.

Which raises two questions that the next five chapters answer. How does the API find the database, when containers
come and go and get new addresses every time? And who else can reach the database, which holds everything
Varunpur City Bus knows?

Today you answer both with Docker networks: containers that find each other **by name**, and a database that only
its own application can reach.

:::mission
Start the API, Postgres and Redis the naive way and watch the names fail, then put them on a network of their own
where they find each other by name, and publish only the API.
:::
:::

:::step{type=try title="The API meets its dependencies" file="10-networking/api/app/main.py" line="30-32"}
Open `10-networking/api/app/main.py`. Version 0.6 has two new settings (lines 31 and 32), both with defaults that use
**names**, not addresses:

```python
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://postgres:busboard@db:5432/postgres")
REDIS_URL = os.environ.get("REDIS_URL", "redis://cache:6379/0")
```

`db` and `cache` are the names the database and the cache will have. A new address, `/api/deps`, tries both and
reports "ok" or the error. Build it, then start the three containers the way many first tutorials do: each with its
own published port, on Docker's default network:

```bash run
cd /workspace/10-networking
docker build -q --build-arg VERSION=0.6.0 -t busboard-api:0.6 api >/dev/null
docker run -d --name db -e POSTGRES_PASSWORD=busboard -p 5432:5432 postgres:19-alpine >/dev/null
docker run -d --name cache -p 6379:6379 redis:8.6-alpine >/dev/null
docker run -d --name api -p 8080:8080 busboard-api:0.6 >/dev/null
sleep 4; curl -s localhost:8080/api/deps; echo
```

```text
{"db":"OperationalError: failed to resolve host 'db': [Errno -2] Name or service not known","cache":"ConnectionError: Error -2 connecting to cache:6379. Name or service not known."}
```

"Name or service not known": the container named `db` exists, but the API cannot find anything called `db`.
:::

:::step{type=concept title="Docker's networks"}
Docker gives every machine three networks to start with:

```bash run
docker network ls
```

```text
NETWORK ID     NAME      DRIVER    SCOPE
0287b4f4d674   bridge    bridge    local
6e9de70efc01   host      host      local
79266d082d47   none      null      local
```

| Network | What a container on it gets |
|---|---|
| `bridge` (the default) | its own address on a private network inside this machine, reachable by address only |
| `host` | no network namespace of its own: it shares this machine's network directly |
| `none` | no network at all, only its own loopback |

Every container you have started so far was on the default `bridge`. On it, containers can reach each other only by
**address**, and the addresses change whenever a container is recreated. There is no name service.

A **user-defined network** (`docker network create NAME`) is also a bridge, with one big difference: Docker runs a
small **DNS server** for it, at the address `127.0.0.11` inside every container on that network, which answers each
container's name with its current address. Containers on it find each other by name, always, however often they are
replaced.

Like looking up a number in the telephone directory instead of remembering it: the number can change, the name in the
book stays the same, and the book is reprinted with the new number.

:::photo{src="/lesson-images/docker/telephone-directories.webp" alt="An old black desk telephone with a separate earpiece and mouthpiece, its cord coiled on a wooden table, next to a stack of thick telephone directories with the years 1978 and 1979 on their spines" credit="Blue Elf" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3ATelephone_Jennestad_20160512_2035.jpg"}
An old telephone and the directories of 1978 and 1979, in a shop museum in Jennestad, Norway.
:::

User-defined networks also **isolate**: containers on different networks cannot reach each other at all, so you can
decide exactly which containers may talk.
:::

:::step{type=history title="From HOSTS.TXT to Docker's DNS"}
:::before{title="One file of every computer's address"}
On the early internet (ARPANET), every computer kept a copy of one file, `HOSTS.TXT`, listing every other computer's
name and address. It was maintained by hand at the Stanford Research Institute, and every computer downloaded it
again from time to time. By the early 1980s the network was growing too fast for one file.
:::

In **1983** Paul Mockapetris designed the **Domain Name System** (DNS): names looked up on request, from servers that
each know their own part of the world. Every name you type in a browser is still answered this way.

Docker went through the same story in small. Early Docker connected containers with `--link`, which wrote other
containers' addresses into a container's own `/etc/hosts` file once, at start-up: a tiny `HOSTS.TXT`, stale the
moment a linked container was replaced. Docker 1.9 (November 2015) added user-defined networks, and Docker 1.10
(February 2016) gave them an embedded DNS server. `--link` is still documented, as a legacy feature to avoid.

:::solved
**Ask for the name, every time.** Addresses change; names do not. Docker's DNS answers each container's name with
its address now.
:::
:::

:::step{type=try title="The database is open to everyone"}
Before fixing the names, look at the other problem with that first attempt:

```bash run
docker port db; docker port cache
```

```text
5432/tcp -> 0.0.0.0:5432
5432/tcp -> [::]:5432
6379/tcp -> 0.0.0.0:6379
6379/tcp -> [::]:6379
```

`0.0.0.0:5432` means every address this machine has. On a server with a public address, Postgres and Redis are now
open to the internet, protected only by a password (and Redis, by default, by none). Search engines that scan the
whole internet for open databases find such servers within hours; misconfigured databases and caches are a classic
cause of data leaks.

Those ports were published only so the API could reach the database and the cache. On a shared network it does not
need them. Remove all three containers:

```bash run
docker rm -f db cache api >/dev/null
```
:::

:::step{type=task task=wire_by_name title="Your turn: a network for Busboard" file="10-networking/run.sh" line="4-6"}
Write `10-networking/run.sh` so it starts Busboard's three containers on a network of their own. After the line
that removes the old containers, replace the first TODO with:

1. `docker network create busnet`, made safe to run again (it fails if the network exists, so add
   `2>/dev/null || true`);
2. `db`: `postgres:19-alpine`, in the background, on `busnet` (`--network busnet`), with `POSTGRES_PASSWORD=busboard`
   and a named volume `busnet-db` at `/var/lib/postgresql`;
3. `cache`: `redis:8.6-alpine`, in the background, on `busnet`;
4. `api`: `busboard-api:0.6`, in the background, on `busnet`, publishing `8080:8080`.

Leave the second TODO for the next task. Run it, wait a few seconds, and load the stops:

```bash run
cd /workspace/10-networking && bash run.sh >/dev/null
sleep 5; curl -s localhost:8080/api/deps; echo
docker exec -i db psql -U postgres -q < stops.sql; curl -s localhost:8080/api/stops; echo
```

```text
{"db":"ok","cache":"ok"}
[{"route":"1","name":"Railway Station"},{"route":"1","name":"Clock Tower"},{"route":"1","name":"Old Fort"}]
```

Both found. Look at how the names are answered:

```bash run
docker exec api cat /etc/resolv.conf | grep nameserver
docker exec api python -c "import socket; print('db is', socket.gethostbyname('db'), 'cache is', socket.gethostbyname('cache'))"
docker network inspect -f "{{range .Containers}}{{.Name}} {{.IPv4Address}}{{println}}{{end}}" busnet
```

```text
nameserver 127.0.0.11
db is 10.251.0.2 cache is 10.251.0.3
cache 10.251.0.3/24
db 10.251.0.2/24
api 10.251.0.4/24
```

The API asks Docker's DNS at `127.0.0.11`, which knows every container on `busnet`. (Your addresses may differ, and
will change whenever a container is replaced; the names will not.)

The usual slip: **one container on the wrong network.** If you forget `--network busnet` on `cache`, `/api/deps` says
`"cache":"... Name or service not known"` while `db` is fine. Check tells you which one.

Press **Check**.
:::

:::step{type=task task=publish_only_api title="Your turn: one door in" file="10-networking/run.sh" line="7"}
Make sure only the API is published: `db` and `cache` have no `-p` at all, and `api` keeps `-p 8080:8080`. If your
`run.sh` already looks like that, delete the second TODO line and you are done; Check confirms it.

```bash run
cd /workspace/10-networking && bash run.sh >/dev/null; sleep 3
docker port db; docker port cache; docker port api
```

```text
8080/tcp -> 0.0.0.0:8080
8080/tcp -> [::]:8080
```

Only the API. And the isolation is real: a container that is not on `busnet` can neither find the database's name nor
reach its address, while one on `busnet` can:

```bash run
docker run --rm busybox:1.37 nc -zv -w 2 db 5432 2>&1 | tail -1
docker run --rm busybox:1.37 nc -zv -w 2 10.251.0.2 5432 2>&1 | tail -1
docker run --rm --network busnet busybox:1.37 nc -zv -w 2 db 5432 2>&1 | tail -1
```

```text
nc: bad address 'db'
nc: 10.251.0.2 (10.251.0.2:5432): Connection timed out
db (10.251.0.2:5432) open
```

(`nc -zv` tries to open a connection and reports whether it worked.) Use `db`'s address from the previous step if
yours differs.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`api` and `db` are both on `busnet`. Which address should the API use for the database?
:::
- [ ] `localhost:5432`: they are on the same machine
- [ ] `10.251.0.2:5432`: the address `docker network inspect` shows
- [x] `db:5432`: the container's name, answered by Docker's DNS
:::explain
`localhost` inside the API's container is the API's own container (chapter 3). An address works until `db` is
recreated. The name always works.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The API reaches Postgres over `busnet` with no published port. Why publish nothing for the database?
:::
- [ ] Postgres does not support published ports
- [x] A published port opens the database to anything that can reach this machine; containers on the same network do not need it
- [ ] It makes the database faster
:::explain
Publish a port only for traffic that comes from outside Docker: here, people's browsers reaching the board. Everything
container to container goes over a shared network.
:::
:::

:::step{type=deep-dive title="Go deeper: localhost-only ports, aliases and the host network"}
**Publishing only to this machine.** `-p 127.0.0.1:5432:5432` publishes the port on this machine's loopback only, so
you can connect from the machine itself (with `psql` installed here, say) while nothing outside can. It is the safe
way to publish a database during development.

**More than one name.** `--network-alias board-api` gives a container a second name on a network; several containers
can share an alias, and Docker's DNS then answers with all of their addresses (chapter 22 uses this to spread requests
over two copies of the API).

**A container on several networks.** `docker network connect othernet api` adds a second network to a running
container. A common shape is a front network (web and API) and a back network (API and database), so the web server
cannot reach the database at all.

**`--network host`** skips Docker's networking: the container uses this machine's network directly, with no
published ports and no isolation. It is useful for a few network tools, and a bad default for applications.

**Port numbers inside and out.** `-p 9090:8080` publishes the container's 8080 on this machine's 9090. Containers on
the same network always use the container's own port (8080), whatever is published.
:::

:::step{type=recap}
You can now:

- explain the default `bridge`, `host` and `none` networks, and why names do not work on the default bridge;
- create a user-defined network and run containers on it, finding each other by name through Docker's DNS at
  `127.0.0.11`;
- tell the story from `HOSTS.TXT` and DNS (1983) to `--link` and Docker's embedded DNS (2016);
- publish only what must be reached from outside, and prove the rest is isolated with `nc`;
- inspect a network's containers and addresses.

Next, chapter 11: those three `docker run` lines, plus the feed worker and a web front, become one Compose file.
:::
