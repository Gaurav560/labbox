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
where they find each other by name, and leave one door in: the API.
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
own published port, on Docker's default network. (The first two lines clear the way: they remove any container that holds
port 8080 or one of the three names from an earlier chapter. The build fetches the full Python image the first time, so it takes a
minute or two.)

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker rm -f db cache api
cd /workspace/10-networking
docker build --progress=plain --build-arg VERSION=0.6.0 -t busboard-api:0.6 api 2>&1 | grep -E "^#[0-9]+ (\[[a-z]+ [1-9]|ERROR)"
docker pull -q postgres:19-alpine; docker pull -q redis:8.12-alpine; docker pull -q busybox:1.38
docker run -d --name db -e POSTGRES_PASSWORD=busboard -p 5432:5432 postgres:19-alpine
docker run -d --name cache -p 6379:6379 redis:8.12-alpine
docker run -d --name api -p 8080:8080 busboard-api:0.6
curl -s --retry 5 --retry-all-errors localhost:8080/api/deps; echo
```

```text
#6 [runtime 1/4] FROM docker.io/library/python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
#7 [builder 1/4] FROM docker.io/library/python:3.15@sha256:df4a11766eb1fc814c2c6ee97f40f2b1344721187b8ba625cd4339577823c1c3
#6 [runtime 1/4] FROM docker.io/library/python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
#7 [builder 1/4] FROM docker.io/library/python:3.15@sha256:df4a11766eb1fc814c2c6ee97f40f2b1344721187b8ba625cd4339577823c1c3
#8 [builder 2/4] RUN python -m venv /opt/venv
#9 [builder 3/4] COPY requirements.txt .
#10 [builder 4/4] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#11 [runtime 2/4] COPY --from=builder /opt/venv /opt/venv
#12 [runtime 3/4] WORKDIR /app
#13 [runtime 4/4] COPY app/ ./app/
docker.io/library/postgres:19-alpine
docker.io/library/redis:8.12-alpine
docker.io/library/busybox:1.38
0286e14108d1a8a82ebcaa64bacb4dd587db83be8628c8c7b12e599062d897ff
fbd9aa250440a5520d559545165edaa09ba083bd284655f057ece5ac248f3678
0662b6c031362a2909621254d8d3898c28b64e89c09bdbc96f95558099678550
{"db":"OperationalError: failed to resolve host 'db': [Errno -3] Temporary failure in name resolution","cache":"ConnectionError: Error -3 connecting to cache:6379. Temporary failure in name resolution."}
```

"Temporary failure in name resolution": the container named `db` exists, but the API cannot find anything called `db`. (On other
machines the same error reads "Name or service not known".)
:::

:::step{type=concept title="Docker's networks"}
Docker gives every machine three networks to start with:

```bash run
docker network ls
```

```text
NETWORK ID     NAME      DRIVER    SCOPE
8f45a1eab1f5   bridge    bridge    local
c2ca52e2e5a0   host      host      local
99b872bd4d65   none      null      local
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
replaced. See it with a Redis named `desk` on a network named `hall`. A container on `hall` says hello to it. Then the same
question, "is port 6379 of `desk` open?", is asked twice: from a container on `hall`, and from one that is not:

```bash run
docker rm -f desk; docker network rm -f hall
docker network create hall
docker run -d --name desk --network hall redis:8.12-alpine
docker run --rm --network hall redis:8.12-alpine redis-cli -h desk ping
docker run --rm --network hall busybox:1.38 nc -zv desk 6379
docker run --rm busybox:1.38 nc -zv desk 6379
```

```text
3027876787b147d4e3efcc8b331c53c46b6a240aa2eb41fda1d0e38e3d181e51
6430d30a2e0331c5ec621f671c2e95738118af955363f581eb5f23ddd50b004b
PONG
desk (10.251.0.2:6379) open
nc: bad address 'desk'
```

`PONG` is Redis saying hello back. On `hall`, `desk` was turned into an address. On the default network nobody knows a `desk`. (`docker network create` refuses a name that is
already taken. That is why the first line removes the network of an earlier try: with `-f`, it is no error when there is
none. A network can only be removed when no container is on it any more, so the container goes first.)

Like looking up a number in the telephone directory instead of remembering it: the number can change, the name in the
book stays the same, and the book is reprinted with the new number.

:::photo{src="/lesson-images/docker/telephone-directories.webp" alt="An old black desk telephone with a separate earpiece and mouthpiece, its cord coiled on a wooden table, next to a stack of thick telephone directories with the years 1978 and 1979 on their spines" credit="Blue Elf" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3ATelephone_Jennestad_20160512_2035.jpg"}
An old telephone and the directories of 1978 and 1979, in a shop museum in Jennestad, Norway.
:::

User-defined networks also **isolate**: containers on different networks cannot reach each other's ports directly, so you
can decide exactly which containers may talk.
:::

:::step{type=history title="From HOSTS.TXT to Docker's DNS"}
:::before{title="One file of every computer's address"}
On the early internet (ARPANET), every computer kept a copy of one file, `HOSTS.TXT`, listing every other computer's
name and address. It was maintained by hand at the Stanford Research Institute, and every computer downloaded it
again from time to time. By the early 1980s the network was growing too fast for one file.
:::

In **1983** Paul Mockapetris designed the **Domain Name System** (DNS): names looked up on request, from servers that
each know their own part of the world. Every name you type in a browser is still answered this way.

Docker went through the same story in small. Early Docker connected containers with `--link`, which wrote the other
container's address into a container's own `/etc/hosts` file: a tiny `HOSTS.TXT`. Docker corrected the entry when the other container was
restarted. But when it was replaced by a new one, as every update does, the entry kept the dead address. Docker 1.9 (November
2015) added user-defined networks, and Docker 1.10 (February 2016) gave them an embedded DNS server. `--link` on the default network
prints a warning since Docker 29.6, and Docker 30 is to remove it.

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
open to the internet: Postgres protected only by a password, and the official Redis image by nothing at all (it answered
`PONG` above without asking who you are). Search engines that scan the whole internet for open databases find such servers
quickly; misconfigured databases and caches are a classic cause of data leaks.

"My server has a firewall" does not help here. Docker sends the traffic of a published port to the container before it reaches the
rules of `ufw`, Ubuntu's firewall, so `ufw deny 5432` changes nothing. What helps is not to publish the port.

Those ports were published only so the API could reach the database and the cache. On a shared network it does not
need them. Remove all three containers:

```bash run
docker rm -f db cache api
```
:::

:::step{type=task task=wire_by_name title="Your turn: a network for Busboard" file="10-networking/run.sh" line="4-6"}
Write `10-networking/run.sh` so that it starts Busboard's three containers on a network of their own, named `busnet`. The
first line, which removes the old containers, is there already. Replace the first TODO with what comes after it:

- the network `busnet`, in a way that also works when you run the script a second time;
- `db`: `postgres:19-alpine`, with the password `busboard`, and its data in a named volume `busnet-db` (chapter 4 showed
  where Postgres 19 keeps its data);
- `cache`: `redis:8.12-alpine`;
- `api`: `busboard-api:0.6`, reachable from outside on port `8080`.

All three run in the background, and all three are on `busnet`. Leave the second TODO for the next task. Then run your
script, wait until Postgres is ready, and load the stops:

```bash run
cd /workspace/10-networking && bash run.sh
for i in $(seq 30); do docker exec db pg_isready -h 127.0.0.1 && break; sleep 1; done
docker exec -i db psql -U postgres < stops.sql
curl -s --retry 5 --retry-all-errors localhost:8080/api/deps; echo; curl -s localhost:8080/api/stops; echo
```

```text
7038eec422848600e7d21ddc25b5da51fe6bafea0804c9712869fbd8b4e21fc2
3073ff1609971ad315e35d1869b7a332d92c94b5950a08290aaefab11c9f1cee
df6e9b07b88890b7e96517eabba1989a6b90bef6ff0ba0c1fb5cb609f408267c
f92320c3df18d32ce18bdef7acbbddb86e831e719aa41ef9d0a8d58a94b5ad00
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - accepting connections
CREATE TABLE
INSERT 0 3
{"db":"ok","cache":"ok"}
[{"route":"1","name":"Railway Station"},{"route":"1","name":"Clock Tower"},{"route":"1","name":"Old Fort"}]
```

Both found. Look at how the names are answered:

```bash run
docker exec api cat /etc/resolv.conf | grep ^nameserver
docker exec api python -c "import socket; print('db is', socket.gethostbyname('db'), 'cache is', socket.gethostbyname('cache'))"
docker network inspect -f "{{range .Containers}}{{.Name}} {{.IPv4Address}}{{println}}{{end}}" busnet
```

```text
nameserver 127.0.0.11
db is 10.251.0.2 cache is 10.251.0.3
db 10.251.0.2/24
cache 10.251.0.3/24
api 10.251.0.4/24
```

The API asks Docker's DNS at `127.0.0.11`, which knows every container on `busnet`. (Your addresses may differ, and
will change whenever a container is replaced; the names will not.)

The usual slip: **one container on the wrong network.** If `cache` is left on the default one, `/api/deps` says so:

```text
{"db":"ok","cache":"ConnectionError: Error -5 connecting to cache:6379. No address associated with hostname."}
```

Check tells you which one it is. Check also runs your script twice: once over what is there already, and once as on another
machine, with the containers and the network gone. It must work both times, and the stops must still be there afterwards.

Press **Check**.
:::

:::step{type=try title="One container on two networks"}
Everything on `busnet` can talk to everything else on it. Soon that is too much: in chapter 11 a web front joins Busboard. It has to
reach the API, and it has no business with the database. If somebody breaks into the web front, the database should not even
have a name there. (Compose begins with one network for everything. In chapter 17, when you lock Busboard down, the web front gets a
network of its own there too.)

The answer is a second network, with one container on both. A ticket office has a counter and a safe. People on the street reach the
counter, and only the counter reaches the safe:

```bash run
docker rm -f counter safe; docker network rm -f street office
docker network create street; docker network create office
docker run -d --name safe --network office redis:8.12-alpine
docker run -d --name counter --network office redis:8.12-alpine
docker network connect street counter
docker run --rm --network street busybox:1.38 nc -zv counter 6379
docker run --rm --network street busybox:1.38 nc -zv safe 6379
docker exec counter redis-cli -h safe ping
docker rm -f counter safe; docker network rm street office
```

```text
1fc3b4ee6cd541e3907e58820e470020bbdddbd713e7ce18610e350826b9c152
2a57e9b94d8f12d820523bdfa83cd4c63bac3a5e86d5ae51659bc5d57123a633
bc77a93bc415ccd27cfd6d415c44c55d054be296272d24c3a7d7376116526790
9f5897bdd3da434f4276cb45bd4c97f65b17bdfa7863fd0b65c1e0504e211eab
counter (10.251.0.2:6379) open
nc: bad address 'safe'
PONG
counter
safe
street
office
```

`docker network connect` puts a running container on one more network. (`docker run` can do it at the start: it takes `--network` more
than once.) The visitor on `street` found the counter. For the safe there was not even an address, because Docker's DNS answers only
with the containers of the asker's own networks. The counter asked for the safe and got its `PONG`.
:::

:::step{type=task task=publish_only_api title="Your turn: one door in" file="10-networking/run.sh" line="7-8"}
Two things keep strangers away from Busboard's database. The first you may have already; the second is new:

1. **From outside, only the API can be reached.** `db` and `cache` have no `-p` at all, and `api` keeps `-p 8080:8080`.
2. **The neighbours reach only the API too.** Make a second network, `front`, for whoever may talk to the API. `api` is on both
   networks; `db` and `cache` stay on `busnet` and on no other.

Replace the second TODO of `run.sh`. The script must still work when you run it again and again. Then look at the ports and at who
is on which network:

```bash run
cd /workspace/10-networking && bash run.sh
docker port db; docker port cache; docker port api
docker network inspect -f "{{.Name}}: {{range .Containers}}{{.Name}} {{end}}" busnet front
```

```text
db
cache
api
busnet
front
570298052c76c15beddeb68990c473602161abdea08318690a5cb4a2fc0703be
d322585c8258eb408771773dd8987a0bb39ab5d21e42903582585730c42cd390
7f0be3a4d8482f838f86a04632fbb145bfedee962b2cd68258db9ddde191660e
78dda9dc45b86827654dab98ca98b82eade4b04d3ba556cdddbf81209ae3a56d
a92f195b0e749b48f1a46cedadbc2f3fc1f845af7874cf611b981d84e3adad41
8080/tcp -> 0.0.0.0:8080
8080/tcp -> [::]:8080
busnet: cache db api
front: api
```

Now play the stranger. First a container on neither network looks for the database, by name and by address. Then a neighbour on
`front` looks for the API and for the database. Last, a container on `busnet`:

```bash run
for i in $(seq 30); do docker exec db pg_isready -h 127.0.0.1 && break; sleep 1; done
ADDRESS=$(docker inspect -f "{{.NetworkSettings.Networks.busnet.IPAddress}}" db)
docker run --rm busybox:1.38 nc -zv -w 2 db 5432 2>&1 | tail -1
docker run --rm busybox:1.38 nc -zv -w 2 $ADDRESS 5432 2>&1 | tail -1
docker run --rm --network front busybox:1.38 nc -zv -w 2 api 8080 2>&1 | tail -1
docker run --rm --network front busybox:1.38 nc -zv -w 2 db 5432 2>&1 | tail -1
docker run --rm --network busnet busybox:1.38 nc -zv -w 2 db 5432 2>&1 | tail -1
```

```text
127.0.0.1:5432 - accepting connections
nc: bad address 'db'
nc: 10.251.0.2 (10.251.0.2:5432): Connection timed out
api (10.251.1.2:8080) open
nc: bad address 'db'
db (10.251.0.2:5432) open
```

(`nc -zv` tries to open a connection and reports whether it worked. The second line reads `db`'s address of this moment
into a variable, because it changes with every run of your script.)

The usual slip: **`front` is made once, by hand.** Then it works today, and on the next machine the script has no such network. Check
removes both networks, and runs your script before it looks.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`api` and `db` are both on `busnet`. Which address should the API use for the database?
:::
- [ ] `localhost:5432`, because both run on the same machine
- [x] `db:5432`
- [ ] The address that `docker network inspect` shows, with port 5432
:::explain
`db` is the container's name, and Docker's DNS answers it with the address of now. `localhost` inside the API's container
is the API's own container (chapter 3). An address works until `db` is recreated. The name always works.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
The API reaches Postgres over `busnet` with no published port. Why publish nothing for the database?
:::
- [ ] A published port would be slower, because the traffic leaves the machine
- [ ] Two containers on one network cannot both publish a port
- [x] A published port is open to everyone who can reach this machine
:::explain
Containers on the same network do not need a published port. Publish one only for traffic that comes from outside Docker:
here, people's browsers reaching the board. Everything container to container goes over a shared network.
:::
:::

:::step{type=deep-dive title="Go deeper: localhost-only ports, aliases and the host network"}
**Publishing only to this machine.** `-p 127.0.0.1:5432:5432` publishes the port on this machine's loopback only, so
you can connect from the machine itself (with `psql` installed here, say) while nothing outside can. It is the safe
way to publish a database during development.

**How a published port finds its container.** Docker writes a rule into the kernel's packet filter. This command lists those rules. (It
needs root's powers, and borrows them through a container that may do everything; chapter 17 comes back to that.)

```bash run
docker run --rm --privileged --network host -v /:/host busybox:1.38 chroot /host iptables -t nat -L DOCKER -n
```

```text
Chain DOCKER (2 references)
target     prot opt source               destination
DNAT       6    --  0.0.0.0/0            0.0.0.0/0            tcp dpt:8080 to:10.251.0.4:8080
```

Read the last line from the right: whatever arrives for port 8080 of this machine gets a new destination, the container's own address
and port. That happens in the table named `nat`, before the packet comes to the rules that `ufw` writes. So `ufw` never sees it.

**More than one name.** `--network-alias board-api` gives a container a second name on a network; several containers
can share an alias, and Docker's DNS then answers with all of their addresses (chapter 22 uses this to spread requests
over two copies of the API).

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
- publish only what must be reached from outside, and say why a firewall such as `ufw` does not replace that;
- put one container on two networks, so that a neighbour reaches it and nothing behind it, and prove it with `nc`;
- inspect a network's containers and addresses.

Next, chapter 11: those three `docker run` lines, plus the feed worker and a web front, become one Compose file.
:::
