:::step{type=story title="Where did the stops go?"}
Busboard is about to get a real database. Postgres will keep every stop, route and timetable of Varunpur City Bus.

Here is what happens to almost everyone the first time. You start Postgres in a container, create a table, load the
stops, and it all works. A week later you update Postgres to a newer image: remove the old container, start a new
one. The stops are gone.

Chapter 2 told you why: a container's changes live in its own thin writable layer, and that layer is deleted with the
container. Containers are meant to be thrown away and replaced; data is meant to last. Today you separate the two.

:::mission
Lose a database on purpose, then give Postgres a named volume and watch the data survive its container. Then lock the
board's file system read-only, with one small place it may still write.
:::
:::

:::step{type=predict title="Guess first" file="04-volumes/stops.sql" line="1-12"}
:::question
You start Postgres with no options, load three stops, then remove the container and start a fresh one the same way.
How many stops does the new one have?
:::
- [ ] Three: Docker keeps a database's data automatically
- [x] None: the new container starts with an empty database
- [ ] It refuses to start until you delete the old data
:::explain
Each container starts from the image, which has no stops in it. Where the old data went is more interesting than you
might think: see the next step.
:::
:::

:::step{type=try title="Losing the stops"}
Open `04-volumes/stops.sql`: a small table of the stops on route 1. Start a throwaway Postgres, load the stops, and
read them back. `docker exec -i` passes your terminal's input (here, the file) into a command in the container:

```bash run
cd /workspace/04-volumes
docker run -d --name throwaway -e POSTGRES_PASSWORD=busboard postgres:19-alpine >/dev/null
sleep 5
docker exec -i throwaway psql -U postgres < stops.sql
docker exec throwaway psql -U postgres -c "SELECT * FROM stops"
```

```text
CREATE TABLE
INSERT 0 3
 id | route |      name       
----+-------+-----------------
  1 | 1     | Railway Station
  2 | 1     | Clock Tower
  3 | 1     | Old Fort
(3 rows)
```

`-e POSTGRES_PASSWORD=busboard` sets an **environment variable** in the container; the official Postgres image
refuses to start without a password. Now replace the container, as an upgrade would:

```bash run
docker rm -f throwaway >/dev/null
docker run -d --name throwaway -e POSTGRES_PASSWORD=busboard postgres:19-alpine >/dev/null
sleep 5
docker exec throwaway psql -U postgres -c "SELECT count(*) FROM stops"
```

```text
ERROR:  relation "stops" does not exist
LINE 1: SELECT count(*) FROM stops
                             ^
```

Gone, as you guessed. But look at the volumes Docker has (this list was empty before):

```bash run
docker volume ls
docker inspect -f "{{range .Mounts}}{{.Type}} {{.Name}} -> {{.Destination}}{{end}}" throwaway
```

```text
DRIVER    VOLUME NAME
local     0cc52969abf0fbaba6d34596ec2009e5c93a7c9a319f84770204f44f33ac9f9a
local     8d83f0ad5587b4f40e75e6c268f2c7d0d81f5cacff5397e4f9bf15627233b1c1
volume 8d83f0ad5587b4f40e75e6c268f2c7d0d81f5cacff5397e4f9bf15627233b1c1 -> /var/lib/postgresql
```

Two volumes with long random names appeared, one for each container, and the new container uses the second. The Postgres image **declares** that
`/var/lib/postgresql` should be a volume, so when you gave none, Docker made an **anonymous volume** for each
container. The first one still holds your three stops; nothing points to it any more. These orphans pile up quietly
on real servers, each with its own copy of a database (41 MB each here). Remove the container together with its
anonymous volume using `-v`, and clear the orphans:

```bash run
docker rm -f -v throwaway >/dev/null
docker volume prune -f
```

```text
Deleted Volumes:
0cc52969abf0fbaba6d34596ec2009e5c93a7c9a319f84770204f44f33ac9f9a

Total reclaimed space: 40.96MB
```

`docker volume prune` removes only anonymous volumes that no container uses; named ones (next step) stay unless you
add `-a`.
:::

:::step{type=concept title="Three places to keep files"}
A named volume works like a bank's safe-deposit box: you can move out of the rented room (the container), and what you keep in the box stays there, waiting for whoever comes with the right key (the next container that mounts it).

:::photo{src="/lesson-images/docker/safe-deposit-boxes.webp" alt="A bank's safe-deposit room: walls of small numbered steel boxes from floor to ceiling, with a trolley in the middle" credit="Asanagi" license="CC0" source="https://commons.wikimedia.org/wiki/File%3ASafe_deposit_boxes_in_Japan_2024-12-19.jpg"}
Safe-deposit boxes in a bank in Japan, 2024.
:::

A container can be given storage from outside its own layer in three ways:

| Kind | Option | What it is | Use it for |
|---|---|---|---|
| **named volume** | `-v busdb-data:/var/lib/postgresql` | storage that Docker creates and manages, with a name, independent of any container | databases and any data the app owns |
| **bind mount** | `-v "$PWD":/app` | a folder of this machine, shown inside the container | your source code while you work on it (chapter 0), config files |
| **tmpfs** | `--tmpfs /tmp:size=16m` | a folder in memory, never written to disk, gone when the container stops | scratch files, caches, anything secret that must not touch a disk |

A **named volume** lives until you delete it (`docker volume rm`). Containers come and go; the volume stays, and any
new container that mounts it sees the same files. Docker keeps it in its own folder on the machine:

```bash run
docker volume create busdb-demo
docker volume inspect -f "{{.Mountpoint}}" busdb-demo
docker volume rm busdb-demo
```

```text
busdb-demo
/var/lib/docker/volumes/busdb-demo/_data
busdb-demo
```

(`docker run -v name:/path` creates the volume by itself if it does not exist yet, so `docker volume create` is
optional.)

**Volume or bind mount?** A bind mount depends on a folder existing on that particular machine, with the right owner
and permissions, which breaks easily when the container moves. A named volume depends on nothing but Docker. Use bind
mounts for things you edit by hand; use volumes for data the program owns.

An empty named volume also gets a copy of whatever the image already has at that path the first time it is mounted;
a bind mount always shows your folder as it is, hiding what the image had there.
:::

:::step{type=try title="The path changed in Postgres 18"}
Where does Postgres keep its data in the container? Do not trust a guide for this; ask the image:

```bash run
docker image inspect -f "{{json .Config.Volumes}}" postgres:19-alpine
```

```text
{"/var/lib/postgresql":{}}
```

`/var/lib/postgresql`. Most guides on the internet, written before Postgres 18 (September 2025), say
`/var/lib/postgresql/data`. Try what they say:

```bash run
docker run -d --name oldguide -e POSTGRES_PASSWORD=busboard -v oldguide-data:/var/lib/postgresql/data postgres:19-alpine >/dev/null
sleep 6
docker logs oldguide 2>&1 | head -8
```

```text
Error: in 18+, these Docker images are configured to store database data in a
       format which is compatible with "pg_ctlcluster" (specifically, using
       major-version-specific directory names).  This better reflects how
       PostgreSQL itself works, and how upgrades are to be performed.

       See also https://github.com/docker-library/postgres/pull/1259

       Counter to that, there appears to be PostgreSQL data in:
```

From version 18 the image keeps each major version's data in its own folder under `/var/lib/postgresql` (here
`/var/lib/postgresql/19/docker`), so a future upgrade can keep the old and the new side by side. The image refuses the
old layout instead of silently mixing them. The lesson is bigger than Postgres: **read the image's own documentation
and `docker image inspect` for the current version**, because guides age. Clean up:

```bash run
docker rm -f oldguide && docker volume rm oldguide-data
```
:::

:::step{type=task task=postgres_volume title="Your turn: a database that survives" file="04-volumes/run.sh" line="1-3"}
Give Busboard a database whose data outlives every container.

1. In `04-volumes/run.sh`, replace the TODO lines with two commands: remove any old `busdb` (`docker rm -f`, sending
   the error to `/dev/null` for the first run), then run, in the background, `postgres:19-alpine` named `busdb`, with
   `POSTGRES_PASSWORD=busboard` and the named volume `busdb-data` mounted at `/var/lib/postgresql`.
2. Run it, wait a few seconds for Postgres to be ready, and load the stops:

```bash run
cd /workspace/04-volumes && bash run.sh
sleep 5; docker exec -i busdb psql -U postgres < stops.sql
```

3. Now the real test, the one Check runs too: remove the container, run `run.sh` again, and look for the stops.

```bash run
docker rm -f busdb
bash run.sh >/dev/null; sleep 4; docker exec busdb psql -U postgres -c "SELECT * FROM stops"
```

```text
 id | route |      name       
----+-------+-----------------
  1 | 1     | Railway Station
  2 | 1     | Clock Tower
  3 | 1     | Old Fort
(3 rows)
```

A brand-new container, the same three stops. Check removes `busdb` and runs your `run.sh` again by itself, so make
sure `run.sh` works from a clean start.

The usual slips:

- **`/var/lib/postgresql/data`.** The old path: the container stops at once with the error above.
- **`psql: error: connection to server ... failed`** right after starting: Postgres takes a few seconds to set up a
  new database. Wait and try again; chapter 12 makes Docker wait for you.

Press **Check**.
:::

:::step{type=predict title="Guess first" file="04-volumes/board.py" line="30-39"}
:::question
This chapter's `board.py` writes its last answer to `/tmp/busboard-cache.json` on every request. You start it with
`--read-only`, which makes the container's whole file system read-only. What happens when the board is asked for
arrivals?
:::
- [ ] Nothing changes: /tmp is always writable
- [x] The request fails: the program cannot write its cache file
- [ ] Docker makes /tmp writable automatically
:::explain
`--read-only` means read-only everywhere, /tmp included. That is the point of it; the next step shows the failure,
and the fix that keeps the protection.
:::
:::

:::step{type=try title="A read-only container"}
Why would anyone want a read-only container? Because a container should never change after it starts. If an attacker
gets into the program, or a bug writes where it should not, a read-only file system stops them changing the program,
its libraries or its settings. Try it without any place to write:

```bash run
cd /workspace/04-volumes
docker run -d --name ro-try -p 8085:8080 --read-only -v "$PWD":/app:ro -w /app python:3.15-slim python board.py >/dev/null
sleep 1; curl -s -o /dev/null -w "%{http_code}\n" localhost:8085/api/arrivals; docker logs ro-try 2>&1 | tail -4
```

```text
000
    return io.open(self, mode, buffering, encoding, errors, newline)
           ~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
OSError: [Errno 30] Read-only file system: '/tmp/busboard-cache.json'
----------------------------------------
```

`000` means curl got no HTTP answer at all: the request crashed inside the program, and the log says why. The `:ro`
after the bind mount makes your folder read-only inside the container too. The protection works both ways:

```bash run
docker exec ro-try sh -c "echo hacked > /app/board.py"; docker exec ro-try sh -c "echo x > /usr/local/bin/python3"
```

```text
sh: 1: cannot create /app/board.py: Read-only file system
sh: 1: cannot create /usr/local/bin/python3: Read-only file system
```

Nobody in this container can change the program or Python itself. Now give it exactly one place to write, in memory:
a **tmpfs** at `/tmp`, limited to 16 MB. That is the next task.

```bash run
docker rm -f ro-try
```
:::

:::step{type=task task=read_only_proto title="Your turn: read-only, with a tmpfs" file="04-volumes/run-ro.sh" line="1-3"}
In `04-volumes/run-ro.sh`, replace the TODO lines with: remove any old `board-ro`, then run `board.py` from this folder
as `board-ro`, publishing port `8084` to `8080`, with the folder mounted read-only at `/app` (`-v "$PWD":/app:ro`),
working folder `/app`, a read-only file system, and a tmpfs at `/tmp` of 16 MB. The tmpfs option is
`--tmpfs /tmp:size=16m`.

```bash run
cd /workspace/04-volumes && bash run-ro.sh >/dev/null
sleep 1; curl -s localhost:8084/api/arrivals | head -c 80; echo
docker exec board-ro ls -la /tmp
docker exec board-ro df -h /tmp
```

```text
{"city": "Varunpur", "updated": "03:26:44", "served_by": "de519036b9a9", "routes
total 8
drwxrwxrwt 2 root root   60 Dec  9 03:26 .
drwxr-xr-x 1 root root 4096 Dec  9 03:26 ..
-rw-r--r-- 1 root root  587 Dec  9 03:26 busboard-cache.json
Filesystem      Size  Used Avail Use% Mounted on
tmpfs            16M  4.0K   16M   1% /tmp
```

The board answers, its cache lives in a 16 MB memory folder, and everything else is locked. Chapter 17 builds on
this, adding a non-root user and dropped privileges.

The usual slip: **`-v /tmp`.** That makes an anonymous volume, written to disk and left behind after the container is
gone (you met those orphans above). A tmpfs is in memory and disappears with the container.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You run `docker rm -f busdb`. What happens to the named volume `busdb-data`?
:::
- [ ] It is deleted with the container
- [x] It stays, with all its data, until you remove it yourself with `docker volume rm`
- [ ] It is kept for 24 hours
:::explain
Named volumes are independent of containers on purpose. Even `docker rm -v` removes only anonymous volumes. To delete
a named one you must say so: `docker volume rm busdb-data`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which kind of storage would you choose for each? Busboard's Postgres data; Busboard's source code while you edit it;
a file of one-time login codes that must never be written to disk.
:::
- [x] named volume; bind mount; tmpfs
- [ ] bind mount; named volume; tmpfs
- [ ] tmpfs; bind mount; named volume
:::explain
Data the program owns goes in a volume; files you edit come in through a bind mount; anything that must vanish goes in
a tmpfs.
:::
:::

:::step{type=deep-dive title="Go deeper: backups, drivers and permissions"}
**Back up a volume** with a throwaway container that mounts it and writes a tar archive to a bind-mounted folder:
`docker run --rm -v busdb-data:/data:ro -v "$PWD":/backup busybox:1.37 tar -czf /backup/busdb.tgz -C /data .`. For a
running database, prefer the database's own tool (`pg_dump`, chapter 22): copying the files of a database that is
writing can give a broken copy.

**Volume drivers.** The `local` driver keeps volumes on this machine's disk. Other drivers keep them on network
storage (NFS, cloud disks), so a container can move to another server and find its data there. Kubernetes takes this
much further with persistent volumes.

**Who owns the files.** A bind-mounted folder keeps the owner and permissions it has on the machine. A container that
runs as a different user than the folder's owner may not be able to write to it; this is the most common bind-mount
problem on Linux servers. Named volumes avoid it by taking the owner from the image's folder on first use.

**Is a volume faster than the container's layer?** Writing a new 300 MB file here was about the same speed in both (1.2
to 1.4 GB per second). The overlay file system costs most when a program changes a large file that came from the
image, because the whole file is first copied up into the writable layer. Databases do exactly that kind of work, one
more reason their data belongs in a volume.
:::

:::step{type=recap}
You can now:

- explain why a container's own layer is the wrong place for data;
- recognise anonymous volumes, find the orphans, and clean them up with `docker rm -v` and `docker volume prune`;
- choose between a named volume, a bind mount and a tmpfs, and use each;
- run Postgres 19 with its data in a named volume at `/var/lib/postgresql`, and prove it survives its container;
- lock a container's file system with `--read-only`, with a tmpfs where it must write.

Part 1 is done: you know what a container is, what an image is made of, how to debug one and where data lives. Next,
Part 2 and chapter 5: your first Dockerfile, to build Busboard's own image.
:::
