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
- [ ] Three: Docker keeps the data of a database by itself
- [ ] It refuses to start until you delete the data of the old one
- [x] None: it starts with an empty database
:::explain
Each container starts from the image, which has no stops in it. Where the old data went is more interesting than you
might think: see the next step.
:::
:::

:::step{type=try title="Losing the stops"}
Open `04-volumes/stops.sql`: a small table of the stops on route 1. Start a throwaway Postgres, load the stops, and
read them back:

```bash run
cd /workspace/04-volumes
docker rm -f -v throwaway
docker run -d --name throwaway -e POSTGRES_PASSWORD=busboard postgres:19-alpine
for i in $(seq 30); do docker exec throwaway pg_isready -h 127.0.0.1 && break; sleep 1; done
docker exec -i throwaway psql -U postgres < stops.sql
docker exec throwaway psql -U postgres -c "SELECT * FROM stops"
```

```text
af010642af62a1fdcbe4d1647428176858e64ee63d36f4fa5e0e194422e3d133
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - accepting connections
CREATE TABLE
INSERT 0 3
 id | route |      name
----+-------+-----------------
  1 | 1     | Railway Station
  2 | 1     | Clock Tower
  3 | 1     | Old Fort
(3 rows)
```

Four things in there are new:

- `-e POSTGRES_PASSWORD=busboard` sets an **environment variable** in the container. The official Postgres image refuses
  to start without a password.
- The `for` line waits for Postgres. A new database needs a few seconds to set itself up, and `pg_isready`, a small
  program that comes with Postgres, says whether it takes connections yet. The loop asks once a second, up to 30 times,
  and stops at the first yes.
- `psql` is Postgres's own command-line client: it sends SQL to the database and prints the answer. `-U postgres` is the
  user, and `-c "..."` is one command to send.
- `docker exec -i` passes your terminal's input (here, the file `stops.sql`) into a command in the container.

Now replace the container, as an upgrade would:

```bash run
docker rm -f throwaway
docker run -d --name throwaway -e POSTGRES_PASSWORD=busboard postgres:19-alpine
for i in $(seq 30); do docker exec throwaway pg_isready -h 127.0.0.1 && break; sleep 1; done
docker exec throwaway psql -U postgres -c "SELECT count(*) FROM stops"
```

```text
throwaway
846d4aae27898d4310e9bb309f637585083f17f3fff07b44e01ee1f1d00bbc35
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - accepting connections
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
local     15c57c31fec2f7c876ac68d372a447c7b2854e0f3ee164c7d89aa877dde6461d
local     ca28be599eaa9aa3a153d798bc451a9153b0a9ef0e71a27fa413e1a86049119f
volume 15c57c31fec2f7c876ac68d372a447c7b2854e0f3ee164c7d89aa877dde6461d -> /var/lib/postgresql
```

Two volumes with long random names appeared, one for each container; the last line says which one the new container uses.
The Postgres image **declares** that `/var/lib/postgresql` should be a volume, so when you gave none, Docker made an
**anonymous volume** for each container. The other one still holds your three stops, and nothing points to it any more.
These orphans pile up quietly on real servers, each with its own copy of a database (41 MB each here).

Remove the container together with its anonymous volume using `-v`, and then clear the orphan:

```bash run
docker rm -f -v throwaway
docker volume prune -f
```

```text
throwaway
Deleted Volumes:
ca28be599eaa9aa3a153d798bc451a9153b0a9ef0e71a27fa413e1a86049119f

Total reclaimed space: 40.96MB
```

`docker volume prune` removes only anonymous volumes that no container uses; named ones (next step) stay unless you
add `-a`.
:::

:::step{type=concept title="Three places to keep files"}
A named volume works like a bank's safe-deposit box: you can move out of the rented room (the container), and what you
keep in the box stays there, waiting for whoever comes with the right key (the next container that mounts it).

:::photo{src="/lesson-images/docker/safe-deposit-boxes.webp" alt="A bank's safe-deposit room: walls of small numbered steel boxes from floor to ceiling, with a trolley in the middle" credit="Asanagi" license="CC0" source="https://commons.wikimedia.org/wiki/File%3ASafe_deposit_boxes_in_Japan_2024-12-19.jpg"}
Safe-deposit boxes in a bank in Japan, 2024.
:::

A container can be given storage from outside its own layer in three ways:

| Kind | Option | What it is | Use it for |
|---|---|---|---|
| **named volume** | `-v notes:/data` | storage that Docker creates and manages, with a name, independent of any container | databases and any data the app owns |
| **bind mount** | `-v "$PWD":/app` | a folder of this machine, shown inside the container | your source code while you work on it (chapter 0), config files |
| **tmpfs** | `--tmpfs /scratch:size=4m` | a folder in memory, gone when the container stops | scratch files and caches that nobody needs afterwards |

A **named volume** lives until you delete it. Try one: the first container writes a note into the volume `notes` and is
gone (`--rm`), a second one reads it:

```bash run
docker run --rm -v notes:/data busybox:1.38 sh -c "echo route 7 runs late today > /data/today.txt"
docker run --rm -v notes:/data busybox:1.38 cat /data/today.txt
docker volume inspect -f "{{.Mountpoint}}" notes
docker volume rm notes
```

```text
route 7 runs late today
/var/lib/docker/volumes/notes/_data
notes
```

Two containers, one file. `-v notes:/data` reads "the volume `notes`, shown at `/data`"; a name without a `/` means a
volume, a path means a folder of this machine. Docker made the volume by itself when it was first used, keeps its files
in its own folder on the machine (the third line), and deleted it only when you said so.

A **tmpfs** is a piece of memory that looks like a folder:

```bash run
docker run --rm --tmpfs /scratch:size=4m busybox:1.38 sh -c "df -h /scratch; dd if=/dev/zero of=/scratch/big bs=1M count=5"
```

```text
Filesystem                Size      Used Available Use% Mounted on
tmpfs                     4.0M         0      4.0M   0% /scratch
dd: error writing '/scratch/big': No space left on device
5+0 records in
4+0 records out
4194304 bytes (4.0MB) copied, 0.001803 seconds, 2.2GB/s
```

`df` shows the 4 MB, and writing a fifth megabyte fails: a tmpfs with a size cannot eat the whole machine. What is in it
also counts as memory of the container, so it needs room under the `--memory` limit of chapter 1. And one promise a tmpfs
does **not** make: that nothing ever reaches a disk. When a machine runs short of memory it may move parts of it to its
swap file, a tmpfs included. For secrets that must never be written down, the machine's swap has to be off or encrypted.

**The longer spelling.** Each of the three can also be written with `--mount`, where every part has a name:
`--mount type=volume,src=notes,dst=/data`, `--mount type=bind,src="$PWD",dst=/app` or
`--mount type=tmpfs,dst=/scratch,tmpfs-size=4m`. Docker's documentation prefers this form because it is clearer. It is
also stricter: if the folder of a bind mount does not exist, `-v` quietly makes an empty one, and `--mount` stops with an
error.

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
docker rm -f -v oldguide
docker run -d --name oldguide -e POSTGRES_PASSWORD=busboard -v oldguide-data:/var/lib/postgresql/data postgres:19-alpine
echo "exit code: $(docker wait oldguide)"
docker logs oldguide 2>&1 | head -12
```

```text
8ed5185571525a76301bc4cd1755a60988a631f5aaf1200269ebd81f5d59f035
exit code: 1
Error: in 18+, these Docker images are configured to store database data in a
       format which is compatible with "pg_ctlcluster" (specifically, using
       major-version-specific directory names).  This better reflects how
       PostgreSQL itself works, and how upgrades are to be performed.

       See also https://github.com/docker-library/postgres/pull/1259

       Counter to that, there appears to be PostgreSQL data in:
         /var/lib/postgresql/data (unused mount/volume)

       This is usually the result of upgrading the Docker image without
       upgrading the underlying database using "pg_upgrade" (which requires both
```

(`docker wait` waits until the container has ended and prints its exit code.)

From version 18 the image keeps each major version's data in its own folder under `/var/lib/postgresql` (here
`/var/lib/postgresql/19/docker`), so a future upgrade can keep the old and the new side by side. The image refuses the
old layout instead of silently mixing them. The lesson is bigger than Postgres: **read the image's own documentation
and `docker image inspect` for the current version**, because guides age. Clean up:

```bash run
docker rm -f -v oldguide && docker volume rm oldguide-data
```
:::

:::step{type=task task=postgres_volume title="Your turn: a database that survives" file="04-volumes/run.sh" line="1-3"}
Give Busboard a database whose data outlives every container.

In `04-volumes/run.sh`, write the commands that start it: the image `postgres:19-alpine`, in the background, as a
container named `busdb`, with the password `busboard`, and its data in a named volume called `busdb-data`. Where the
volume has to be mounted you found out one step ago. The script must work every time, also while an older `busdb` is
still there.

Run it, wait for Postgres, and load the stops:

```bash run
cd /workspace/04-volumes && bash run.sh
for i in $(seq 30); do docker exec busdb pg_isready -h 127.0.0.1 && break; sleep 1; done
docker exec -i busdb psql -U postgres < stops.sql
```

```text
ac6a3199b3be6fb50d3bedf9a27bbcc2c550fba3dc0f201c01c7fe9d40d377a9
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - accepting connections
CREATE TABLE
INSERT 0 3
```

Now the real test: throw the container away, run the script again, and look for the stops.

```bash run
cd /workspace/04-volumes && docker rm -f busdb && bash run.sh
for i in $(seq 30); do docker exec busdb pg_isready -h 127.0.0.1 && break; sleep 1; done
docker exec busdb psql -U postgres -c "SELECT * FROM stops"
```

```text
busdb
9381bcd8024b942e1a66469e41793b8d5964bad68b6ebe06b3f44a60b247c183
127.0.0.1:5432 - no response
127.0.0.1:5432 - rejecting connections
127.0.0.1:5432 - accepting connections
 id | route |      name
----+-------+-----------------
  1 | 1     | Railway Station
  2 | 1     | Clock Tower
  3 | 1     | Old Fort
(3 rows)
```

A brand-new container, the same three stops. (`rejecting connections` means that Postgres is up but still busy. The old
one was killed without time to finish, so the new one first reads through its log to make sure that nothing is lost.)
Check does the same: it runs your `run.sh` once more, and counts the stops in the new container.

The usual slips:

- **`container ... is not running`**, again and again while it waits: Postgres stopped as soon as it had started. Press
  Ctrl+C and read `docker logs busdb`. The usual reason is the old path, `/var/lib/postgresql/data`.
- **`relation "stops" already exists, skipping`** is no error: you loaded the file twice, and `stops.sql` is written so
  that this does no harm.

Press **Check**.
:::

:::step{type=predict title="Guess first" file="04-volumes/board.py" line="30-39"}
:::question
This chapter's `board.py` writes its last answer to `/tmp/busboard-cache.json` on every request. You start it with
`--read-only`, which makes the container's whole file system read-only. What happens when the board is asked for
arrivals?
:::
- [x] The request fails: the cache file cannot be written
- [ ] Nothing changes, because `/tmp` is writable in every container
- [ ] Docker sees the write and makes `/tmp` writable by itself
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
docker rm -f ro-try
docker run -d --name ro-try -p 8085:8080 --read-only -v "$PWD":/app:ro -w /app python:3.15-slim python board.py
curl -s --retry 5 --retry-all-errors localhost:8085/health; echo
curl -sS localhost:8085/api/arrivals
docker logs ro-try 2>&1 | tail -4
```

```text
34d6d16a650b524bc1d035f9d1ab41fd90648b1982a613df5c8504d6963ee676
ok
curl: (52) Empty reply from server
    return io.open(self, mode, buffering, encoding, errors, newline)
           ~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
OSError: [Errno 30] Read-only file system: '/tmp/busboard-cache.json'
----------------------------------------
```

`/health` says `ok`, because it writes nothing. `/api/arrivals` gives an empty reply: the request crashed inside the
program, and the log says why. The `:ro` after the bind mount makes your folder read-only inside the container too. The
protection works both ways:

```bash run
docker exec ro-try sh -c "echo hacked > /app/board.py"; docker exec ro-try sh -c "echo x > /usr/local/bin/python3"
```

```text
sh: 1: cannot create /app/board.py: Read-only file system
sh: 1: cannot create /usr/local/bin/python3: Read-only file system
```

Nobody in this container can change the program or Python itself. What it still needs is one place to write, and the
tmpfs you met before fits exactly. `--read-only` and `--tmpfs` work together:

```bash run
docker rm -f ro-try
docker run --rm --read-only --tmpfs /scratch:size=4m busybox:1.38 sh -c "echo ok > /scratch/a && ls /scratch; echo no > /etc/b"
```

```text
ro-try
a
sh: line 0: can't create /etc/b: Read-only file system
```

Writing to `/scratch` works, writing anywhere else does not.
:::

:::step{type=task task=read_only_proto title="Your turn: read-only, with a tmpfs" file="04-volumes/run-ro.sh" line="1-3"}
Start the board in a container that cannot be changed. In `04-volumes/run-ro.sh`, write the commands for a container named
`board-ro` (the script works every time, as before) that

- runs this chapter's `board.py` with `python:3.15-slim`, and answers on port 8084 of this machine;
- has a read-only file system, and sees your folder at `/app` read-only too;
- can write in one place only: 16 MB of memory at `/tmp`, where the board keeps its cache.

```bash run
cd /workspace/04-volumes && bash run-ro.sh
curl -s --retry 5 --retry-all-errors localhost:8084/api/arrivals | head -c 80; echo
docker exec board-ro ls -la /tmp
docker exec board-ro df -h /tmp
```

```text
f82d2e481ac0dd5fc8cf58eefbaaa082da9bb2f807c43d1dd6e4d494394af04a
{"city": "Varunpur", "updated": "21:29:57", "served_by": "f82d2e481ac0", "routes
total 8
drwxrwxrwt 2 root root   60 Dec 23 21:29 .
drwxr-xr-x 1 root root 4096 Dec 23 21:29 ..
-rw-r--r-- 1 root root  586 Dec 23 21:29 busboard-cache.json
Filesystem      Size  Used Avail Use% Mounted on
tmpfs            16M  4.0K   16M   1% /tmp
```

The board answers, its cache lives in a 16 MB memory folder, and everything else is locked. Chapter 17 builds on this,
adding a non-root user and dropped privileges.

The usual slip: **`-v /tmp`.** That makes an anonymous volume, written to disk and left behind after the container is
gone (you met those orphans above). A tmpfs is in memory and disappears with the container.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You run `docker rm -f busdb`. What happens to the named volume `busdb-data`?
:::
- [ ] It is deleted together with the container that used it
- [x] It stays until you remove it yourself
- [ ] Docker keeps it for 24 hours and then deletes it to save space
:::explain
Named volumes are independent of containers on purpose, and all their data stays. Even `docker rm -v` removes only
anonymous volumes. To delete a named one you must say so: `docker volume rm busdb-data`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which kind of storage would you choose for each? Busboard's Postgres data; Busboard's source code while you edit it;
the board's cache, which nobody needs once its container has stopped.
:::
- [ ] bind mount; named volume; tmpfs
- [ ] tmpfs; bind mount; named volume
- [x] named volume; bind mount; tmpfs
:::explain
Data the program owns goes in a volume; files you edit come in through a bind mount; scratch files that may vanish go
in a tmpfs.
:::
:::

:::step{type=deep-dive title="Go deeper: backups, drivers and permissions"}
**Back up a volume** with a throwaway container that mounts it and writes a tar archive to a bind-mounted folder:
`docker run --rm -v busdb-data:/data:ro -v "$PWD":/backup busybox:1.38 tar -czf /backup/busdb.tgz -C /data .`. For a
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
image, because the whole file is first copied up into the writable layer. A database's own files are made after the
container starts, so nothing is copied up for them. Docker still recommends a volume for a program that writes a lot,
because a volume goes straight to the disk, past the overlay file system. And the first reason stays the strongest: the
data has to outlive the container.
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
