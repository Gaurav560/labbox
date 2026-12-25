:::step{type=story title="Route 7's stops never arrived"}
The board already shows the buses of route 7. But its three stops, from Lake Road to the Textile Market, are not in the
database, which so far knows only those of route 1. A colleague wrote them as SQL and did what a blog post suggested:
put the file in `13-postgres-redis/initdb/` and mount that folder at `/docker-entrypoint-initdb.d` in the Postgres
container, "so Postgres runs it". They restarted everything. `/api/stops` still lists the stops of route 1 and no
others. No error anywhere.

The same week, the depot's server crashed (a power cut, no clean shutdown). When it came back, everything Redis had
held was gone, every live position of every bus, and the feed had to start again from nothing.

Both are about running real data stores in containers, which is where Docker meets the data that actually matters.
Today: why the init script "did nothing", how changes reach an existing database (**migrations**, as a one-off job in
Compose), and how to make Redis keep what it was told even when it is killed.

:::mission
Find out why the init script was skipped, ship route 7's stops with a migration job that runs before the API, then make
Redis survive `kill -9` without losing a key.
:::
:::

:::step{type=try title="The script that did nothing" file="13-postgres-redis/compose.yaml" line="5-15"}
Look at `13-postgres-redis/compose.yaml`: `db` now mounts `./initdb` at `/docker-entrypoint-initdb.d`, and
`initdb/002_route_7.sql` inserts route 7's stops. Start this chapter's Busboard. Your database volume already has data from
before, route 1's stops:

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
cd /workspace/13-postgres-redis
docker compose up -d --build --wait 2>&1 | grep -E "Image|Healthy|rror|failed|yaml|invalid"
docker compose exec db ls /docker-entrypoint-initdb.d
docker compose exec db psql -U postgres -tAc "SELECT route, count(*) FROM stops GROUP BY route ORDER BY route"
```

```text
 Image busboard-api:0.8 Building
 Image busboard-feed:2.0 Building
 Image busboard-api:0.8 Built
 Image busboard-feed:2.0 Built
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-web-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-feed-1 Healthy
002_route_7.sql
1|3
```

The script is in the container; route 7's stops are not in the database. The database's own log says why:

```bash run
cd /workspace/13-postgres-redis
docker compose logs db 2>&1 | grep -E "Skipping|running /" | tail -2
```

```text
db-1  | PostgreSQL Database directory appears to contain a database; Skipping initialization
```

The official Postgres image runs the files in `/docker-entrypoint-initdb.d` **only when it creates a new database**:
the first start on an **empty** data volume. On every later start it sees the data and skips them, on purpose: an
init script that re-ran on every start could wipe or duplicate real data.

And on an empty volume the scripts run while the database is being set up, long before Busboard's own table exists. See it
with a throwaway Postgres that gets a new, empty volume and the same folder:

```bash run
cd /workspace/13-postgres-redis
docker run --name fresh -e POSTGRES_PASSWORD=x -v ./initdb:/docker-entrypoint-initdb.d:ro postgres:19-alpine 2>&1 | grep -E "running /|ERROR"
docker inspect -f "exit code {{.State.ExitCode}}" fresh; docker rm -v fresh
```

```text
/usr/local/bin/docker-entrypoint.sh: running /docker-entrypoint-initdb.d/002_route_7.sql
2026-12-23 23:53:40.480 UTC [124] ERROR:  relation "stops" does not exist at character 13
psql:/docker-entrypoint-initdb.d/002_route_7.sql:6: ERROR:  relation "stops" does not exist
exit code 3
fresh
```

The script ran before Busboard had created its `stops` table, and the error stopped Postgres altogether. So this line in
the Compose file does nothing on an old volume, and does harm on a new one. Init scripts are for creating a database once
(users, extensions, a starting schema). Changes to a database that already lives somewhere need something else.

Take the line out of `compose.yaml` now; the rest of the chapter does not need it:

```bash run
cd /workspace/13-postgres-redis
sed -i '/docker-entrypoint-initdb.d/d' compose.yaml
docker compose config | grep initdb || echo "no initdb mount any more"
```

```text
no initdb mount any more
```
:::

:::step{type=concept title="Migrations, as a job"}
A **migration** is one versioned change to a database: a numbered file, applied in order, written so that running
it again changes nothing that is already done. `13-postgres-redis/migrations/` has two:

- `001_stops.sql`: create the `stops` table if it does not exist, with route 1's stops;
- `002_route_7.sql`: route 7's stops, `ON CONFLICT (name) DO NOTHING` so a second run skips them.

Real projects use a migration tool (Alembic for Python, Flyway or Liquibase for Java, Prisma for Node) that also
records which migrations ran. The idea is the same: **migrations run on every deploy, before the new code starts**.

In Compose, that is a **one-off service**: a container that runs one command and exits. Here is one in the small shop of
chapter 12. Before the door opens, a job puts up every sign in a folder, in order:

```bash run
mkdir -p /tmp/shop/signs && cd /tmp/shop
echo "Open from 9 to 6" > signs/1_hours.txt; echo "Bus passes here" > signs/2_passes.txt
cat > compose.yaml <<'END'
name: shop
services:
  signs:
    image: busybox:1.38
    command: ["sh", "-c", "for f in /signs/*.txt; do echo \"putting up $$f\"; cat $$f || exit 1; done"]
    volumes:
      - ./signs:/signs:ro
  door:
    image: busybox:1.38
    command: echo "the shop is open"
    depends_on:
      signs: { condition: service_completed_successfully }
END
docker compose up -d 2>&1 | grep Container
docker compose logs
docker compose ps -a --format "table {{.Service}}\t{{.Status}}"
docker compose down 2>&1 | grep Removed
```

```text
 Container shop-signs-1 Creating
 Container shop-signs-1 Created
 Container shop-door-1 Creating
 Container shop-door-1 Created
 Container shop-signs-1 Starting
 Container shop-signs-1 Started
 Container shop-signs-1 Waiting
 Container shop-signs-1 Exited
 Container shop-door-1 Starting
 Container shop-door-1 Started
signs-1  | putting up /signs/1_hours.txt
signs-1  | Open from 9 to 6
signs-1  | putting up /signs/2_passes.txt
signs-1  | Bus passes here
door-1   | the shop is open
SERVICE   STATUS
door      Exited (0) Less than a second ago
signs     Exited (0) 2 seconds ago
 Container shop-door-1 Removed
 Container shop-signs-1 Removed
 Network shop_default Removed
```

Three things to take from it:

- The `command` is a small shell loop. It handles one file after the other, and `|| exit 1` stops the job at the first one
  that fails.
- `$$f` is how Compose writes a literal `$f`. A single `$` would make Compose put in an environment variable of its own.
- `door` has the condition **`service_completed_successfully`**: it starts when the job has ended with exit code 0.

For a database the job needs `psql`, which the Postgres image has. Applied to one file, on a database in another
container, the command is:

```bash
psql -q -h db -U postgres -v ON_ERROR_STOP=1 -f FILE
```

`-h db` names the database's container, `ON_ERROR_STOP=1` turns the first SQL error into a failed command, and `psql` takes
the password from the environment variable `PGPASSWORD`.

If a migration fails, the job exits with an error, and the new API never starts against a half-changed database.
:::

:::step{type=task task=migrate_route title="Your turn: route 7 by migration" file="13-postgres-redis/compose.yaml" line="25-33"}
In `13-postgres-redis/compose.yaml`, replace the `migrate_route` TODO with a one-off service named **`migrate`**:

- it runs `postgres:19-alpine`, with the folder `migrations` mounted read-only at `/migrations`;
- it applies every `.sql` file in that folder to `db`, in order, and stops at the first error;
- it knows the password (`busboard`), and starts only when `db` is healthy.

Then change `api`: it no longer waits for `db` itself, but for `migrate` to have completed successfully (the job already
waits for `db`). Apply it and read what the job did:

```bash run
cd /workspace/13-postgres-redis
docker compose up -d --wait 2>&1 | grep -E "migrate|rror|failed|yaml|invalid"
docker compose logs migrate
docker compose ps -a --format "table {{.Service}}\t{{.Status}}" | grep -E "SERVICE|migrate|api"
docker compose exec db psql -U postgres -tAc "SELECT route, count(*) FROM stops GROUP BY route ORDER BY route"
```

```text
 Container busboard-migrate-1 Creating
 Container busboard-migrate-1 Created
 Container busboard-migrate-1 Starting
 Container busboard-migrate-1 Started
 Container busboard-migrate-1 Waiting
 Container busboard-migrate-1 Exited
 Container busboard-migrate-1 Waiting
 Container busboard-migrate-1 Exited
migrate-1  | applying /migrations/001_stops.sql
migrate-1  | psql:/migrations/001_stops.sql:6: NOTICE:  relation "stops" already exists, skipping
migrate-1  | applying /migrations/002_route_7.sql
SERVICE   STATUS
api       Up 39 seconds (healthy)
migrate   Exited (0) 1 second ago
1|3
7|3
```

Route 7 is in. `migrate` is `Exited (0)`: a finished job is the expected state, not a failure. (The `NOTICE` is not an error
either: Postgres says that the table was there already, so `IF NOT EXISTS` left it alone.) Run the whole thing again, as the next
deploy will, and nothing is doubled:

```bash run
cd /workspace/13-postgres-redis
docker compose down 2>&1 | grep Removed
docker compose up -d --wait 2>&1 | grep -E "Healthy|rror|failed|yaml|invalid"
docker compose logs migrate | tail -2; docker compose exec db psql -U postgres -tAc "SELECT count(*) FROM stops"
```

```text
 Container busboard-web-1 Removed
 Container busboard-api-1 Removed
 Container busboard-migrate-1 Removed
 Container busboard-db-1 Removed
 Container busboard-feed-1 Removed
 Container busboard-cache-1 Removed
 Network busboard_default Removed
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-feed-1 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-web-1 Healthy
 Container busboard-db-1 Healthy
migrate-1  | psql:/migrations/001_stops.sql:6: NOTICE:  relation "stops" already exists, skipping
migrate-1  | applying /migrations/002_route_7.sql
6
```

Check runs your job twice more, each time with other files in `/migrations`: once with a new file, which has to arrive, and once
with a broken one, which has to stop the job.

The usual slip: **`$f` with one dollar.** Compose replaces it with an (empty) environment variable before the shell
ever sees it, and the job runs `psql -f` with no file. Compose even warns: `The "f" variable is not set. Defaulting to a
blank string.` `docker compose config` shows what the command became.

Press **Check**.
:::

:::step{type=try title="A migration with a mistake"}
Sooner or later somebody misspells a table. Add such a migration, deploy it, and see what happens to the board:

```bash run
cd /workspace/13-postgres-redis
echo "INSERT INTO stopz (route, name) VALUES ('9', 'Depot');" > migrations/003_route_9.sql
docker compose up -d --wait 2>&1 | tail -1
docker compose logs migrate | grep ERROR | tail -1
docker compose ps -a --format "table {{.Service}}\t{{.Status}}" | grep -E "SERVICE|migrate|api"
```

```text
service "migrate" didn't complete successfully: exit 1
migrate-1  | psql:/migrations/003_route_9.sql:1: ERROR:  relation "stopz" does not exist
SERVICE   STATUS
api       Up 7 seconds (healthy)
migrate   Exited (1) Less than a second ago
```

`ON_ERROR_STOP=1` made `psql` fail at the mistake, `|| exit 1` ended the job, and `up` stopped there. The API still runs, because
nothing about it had changed.

When a deploy brings a new API too, the same mistake costs more. Compose replaces the API's container **before** the job runs.
The new one then waits, with the status `Created`, and the web front answers every request for data with an error (`502`) until the
migration is repaired. So teams run the job by itself first. The board is not touched while they read the result:

```bash run
cd /workspace/13-postgres-redis
docker compose --progress quiet run --rm migrate; echo "exit code: $?"
```

```text
applying /migrations/001_stops.sql
psql:/migrations/001_stops.sql:6: NOTICE:  relation "stops" already exists, skipping
applying /migrations/002_route_7.sql
applying /migrations/003_route_9.sql
psql:/migrations/003_route_9.sql:1: ERROR:  relation "stopz" does not exist
LINE 1: INSERT INTO stopz (route, name) VALUES ('9', 'Depot');
                    ^
exit code: 1
```

`docker compose run` starts one service for one job, in a container of its own, and hands you the job's exit code; `--rm` removes
that container afterwards. Now take the mistake out. `&&` goes on to the deploy only when the job ended with 0:

```bash run
cd /workspace/13-postgres-redis
rm migrations/003_route_9.sql
docker compose --progress quiet run --rm migrate && docker compose up -d --wait 2>&1 | grep -E "api|rror|failed|yaml|invalid"
```

```text
applying /migrations/001_stops.sql
psql:/migrations/001_stops.sql:6: NOTICE:  relation "stops" already exists, skipping
applying /migrations/002_route_7.sql
 Container busboard-api-1 Running
 Container busboard-api-1 Waiting
 Container busboard-api-1 Healthy
 Container busboard-api-1 Waiting
 Container busboard-api-1 Healthy
```
:::

:::step{type=history title="Redis, and where its data lives"}
In 2009, **Salvatore Sanfilippo**, a programmer in Sicily, was building a real-time web analytics service and found
that ordinary databases could not keep up with the writes. He wrote his own in-memory store and published it: **Redis**
(REmote DIctionary Server). Keeping everything in memory is what makes it fast; it also means that, by itself, a
crash loses whatever was in memory.

Sanfilippo, known online as antirez, looked after Redis for more than a decade.

:::photo{src="/lesson-images/docker/salvatore-sanfilippo.webp" alt="Salvatore Sanfilippo, a man with curly hair, glasses and a beard, in a checked shirt, speaking on a stage" credit="dotconferences" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File%3ASalvatore_Sanfilippo.png"}
Salvatore Sanfilippo speaking at dotScale.
:::

So Redis can write to disk in two ways:

| Persistence | What it writes | Loses on a crash |
|---|---|---|
| **RDB** snapshots | the whole dataset to `dump.rdb`, from time to time (by default: after an hour if 1 key changed, 5 minutes if 100 did, 1 minute if 10,000 did), and on a clean shutdown | everything since the last snapshot |
| **AOF** (append-only file) | every write command, as it happens, synced to disk every second by default | at most about one second |

:::solved
**Fast and safe enough.** Memory for speed, a log of writes for safety: with AOF on, a crash costs at most a second of
data.
:::
:::

:::step{type=try title="A crash without the log"}
`docker stop` sends `SIGTERM`, and Redis saves a snapshot before it exits, so a clean stop loses nothing. A power cut
gives no such chance. `docker kill --signal KILL` is the closest thing: the process is gone at once. Docker needs a moment more to
note that in its list of containers, and the next command must not come before that: Compose would still find the cache running and
start nothing. `docker wait` waits for that moment and prints the exit code. Try it with this chapter's cache, which runs with
Redis's defaults:

```bash run
cd /workspace/13-postgres-redis
docker compose exec cache redis-cli set marker "route 21 opens on Monday"; sleep 2
docker kill --signal KILL busboard-cache-1; docker wait busboard-cache-1
docker compose start cache 2>&1 | grep Started; sleep 2
docker compose exec cache redis-cli get marker
```

```text
OK
busboard-cache-1
137
 Container busboard-cache-1 Started
(nil)
```

The key was written, the server answered `OK`, and after the crash the answer is `(nil)`, which is Redis's word for "there is
nothing": the key never reached the disk. With the defaults, a key is safe only after the next snapshot.

Now the same crash with a Redis of its own, started with the append-only file. The image runs `redis-server`; what you write
behind the image's name replaces that command, so it is written again, with one option more. Redis keeps its files in
`/data`, and here that is a named volume:

```bash run
docker rm -f keeper
docker run -d --name keeper -v keeper-data:/data redis:8.12-alpine redis-server --appendonly yes; sleep 2
docker exec keeper redis-cli set marker "route 21 opens on Monday"; sleep 2
docker kill --signal KILL keeper; docker wait keeper
docker start keeper; sleep 2
docker exec keeper redis-cli get marker
docker rm -f keeper; docker volume rm keeper-data
```

```text
ffc94e0c4e4a9fbd7680e0ea5c43de9b19bf875a77a74660a1a9a940dd4cff97
OK
keeper
137
keeper
route 21 opens on Monday
keeper
keeper-data
```

The key is still there: Redis read the log of writes and did them again.
:::

:::step{type=task task=redis_persist title="Your turn: a cache that survives a crash" file="13-postgres-redis/compose.yaml" line="17-23"}
In `13-postgres-redis/compose.yaml`, replace the `redis_persist` TODO under `cache`, so that Busboard's Redis survives the
same crash:

1. it runs with the append-only file on (in a Compose file, `command:` is what you wrote behind the image's name);
2. its data lives in a named volume `cache-data`, declared at the end of the file next to `db-data`.

Apply it and crash it again:

```bash run
cd /workspace/13-postgres-redis
docker compose up -d --wait 2>&1 | grep -E "cache|rror|failed|yaml|invalid"
docker compose exec cache redis-cli config get appendonly
docker compose exec cache redis-cli set marker "route 21 opens on Monday"; sleep 2
docker kill --signal KILL busboard-cache-1; docker wait busboard-cache-1
docker compose start cache 2>&1 | grep Started; sleep 2
docker compose exec cache redis-cli get marker
docker compose exec cache ls /data /data/appendonlydir
```

```text
 Volume busboard_cache-data Creating
 Volume busboard_cache-data Created
 Container busboard-cache-1 Recreate
 Container busboard-cache-1 Recreated
 Container busboard-cache-1 Starting
 Container busboard-cache-1 Started
 Container busboard-cache-1 Waiting
 Container busboard-cache-1 Healthy
 Container busboard-cache-1 Waiting
 Container busboard-cache-1 Healthy
1) "appendonly"
2) "yes"
OK
busboard-cache-1
137
 Container busboard-cache-1 Started
"route 21 opens on Monday"
/data:
appendonlydir

/data/appendonlydir:
appendonly.aof.1.base.rdb  appendonly.aof.1.incr.aof  appendonly.aof.manifest
```

The key survived. On start-up Redis read the snapshot (`base.rdb`) and replayed the writes logged since
(`incr.aof`). Check writes its own key, waits two seconds, kills Redis with signal 9, and expects the key back.

The usual slip: **the append-only file without the volume.** The crash test passes (the container keeps its own files),
but `docker compose down` and `up` make a new container, and the data is gone. The volume is what outlives the container.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A teammate adds `003_route_9.sql` to `initdb/` on the production server and restarts Postgres. What happens?
:::
- [x] Nothing
- [ ] Route 9 is added, because the file is new
- [ ] Every init script runs again, and adds routes 1 and 7 twice
:::explain
The data volume already holds a database, so the init scripts are skipped. They belong to the first start of an empty
volume. Changes go in `migrations/`, applied by the job on every deploy.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Busboard's Redis runs with the append-only file and its default settings. The machine loses power. What can be lost?
:::
- [ ] Everything since the last snapshot
- [ ] Nothing at all, because every write is on the disk before the answer
- [x] About the last second of writes
:::explain
By default Redis syncs the log to the disk once a second. Is that worth it for positions that expire after 90 seconds
anyway? It is a judgement. Durability costs disk writes: for a pure cache, many teams turn persistence off entirely; for
anything that must not be lost (sessions, queues), they turn the log on. Choose on purpose, not by default.
:::
:::

:::step{type=deep-dive title="Go deeper: databases in containers, in production"}
**Should production databases run in containers at all?** Many teams run them in containers on a dedicated machine
with a volume on a fast, backed-up disk, exactly as here; many others pay a cloud provider for a managed database
(automatic backups, failover, upgrades) and run only their own services in containers. Both are respectable.
What matters is the same either way: where the data lives, how it is backed up (chapter 22), and how a restore is
tested.

**Upgrading Postgres across major versions** (18 to 19) needs `pg_upgrade` or a dump and restore; a new image on the
old volume does not convert the files. This is why the images since Postgres 18 keep the data in a folder with the
version in its name (`/var/lib/postgresql/19/docker`, chapter 4).

**Tuning in a container.** Postgres sizes its memory from its configuration, not from the container's limit: on a
small limit, set `shared_buffers` and `work_mem` with `command: ["postgres", "-c", "shared_buffers=128MB"]`, or the
kernel's out-of-memory killer may meet it first (chapter 1).

**Redis's `appendfsync`.** `everysec` (the default with AOF) syncs once a second; `always` syncs every write (safest,
slowest); `no` leaves it to the operating system. `--save ""` turns snapshots off for a pure cache.
:::

:::step{type=recap}
You can now:

- explain when `/docker-entrypoint-initdb.d` runs (an empty volume, once) and why it was skipped;
- write repeatable migrations and run them as a one-off Compose job with `service_completed_successfully`;
- escape `$` in Compose commands with `$$`;
- try a migration job by itself with `docker compose run --rm`, and deploy only when its exit code is 0;
- tell RDB snapshots from the append-only file, and show the difference with a real crash;
- run Redis with AOF on a named volume so it survives `kill -9`, `down` and `up`.

Next, chapter 14: the development loop. Edit Busboard's code and see the change in the Preview tab in about a second,
with no rebuild.
:::
