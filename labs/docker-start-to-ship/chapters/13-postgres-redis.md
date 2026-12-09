:::step{type=story title="Route 7 never arrived"}
Varunpur City Bus is adding route 7, Lake Road to the Textile Market. A colleague wrote its three stops as SQL and
did what a blog post suggested: put the file in `13-postgres-redis/initdb/` and mount that folder at
`/docker-entrypoint-initdb.d` in the Postgres container, "so Postgres runs it". They restarted everything. Route 7 is
not on the board. No error anywhere.

The same week, the depot's server crashed (a power cut, no clean shutdown), and the board showed no buses for a
minute and a half: every live position in Redis was gone, and the feed had to start again from nothing.

Both are about running real data stores in containers, which is where Docker meets the data that actually matters.
Today: why the init script "did nothing", how changes reach an existing database (**migrations**, as a one-off job in
Compose), and how to make Redis keep what it was told even when it is killed.

:::mission
Find out why the init script was skipped, ship route 7 with a migration job that runs before the API, then make Redis
survive `kill -9` without losing a key.
:::
:::

:::step{type=try title="The script that did nothing" file="13-postgres-redis/compose.yaml" line="5-15"}
Look at `13-postgres-redis/compose.yaml`: `db` now mounts `./initdb` at `/docker-entrypoint-initdb.d`, and
`initdb/002_route_7.sql` inserts route 7's stops. Start this chapter's Busboard. Your database volume already has
chapter 12's data (route 1's stops):

```bash run
cd /workspace/13-postgres-redis
docker compose up -d --build --wait >/dev/null 2>&1
docker compose exec db ls /docker-entrypoint-initdb.d
docker compose exec db psql -U postgres -tAc "SELECT route, count(*) FROM stops GROUP BY route ORDER BY route"
```

```text
002_route_7.sql
1|3
```

The script is in the container; route 7 is not in the database. The database's own log says why:

```bash run
docker compose logs db 2>&1 | grep -E "Skipping|running /" | tail -2
```

```text
db-1  | PostgreSQL Database directory appears to contain a database; Skipping initialization
```

The official Postgres image runs the files in `/docker-entrypoint-initdb.d` **only when it creates a new database**:
the first start on an **empty** data volume. On every later start it sees the data and skips them, on purpose: an
init script that re-ran on every start could wipe or duplicate real data.

And on an empty volume the scripts run in the middle of setting up the database, before anything else. When this
lesson was written, a fresh start ran `002_route_7.sql` before Busboard had created the `stops` table, and the error
stopped Postgres altogether:

```text
db-1  | /usr/local/bin/docker-entrypoint.sh: running /docker-entrypoint-initdb.d/002_route_7.sql
db-1  | psql:/docker-entrypoint-initdb.d/002_route_7.sql:6: ERROR:  relation "stops" does not exist
```

Init scripts are for creating a database once (users, extensions, a starting schema). Changes to a database that
already lives somewhere need something else.
:::

:::step{type=concept title="Migrations, as a job"}
A **migration** is one versioned change to a database: a numbered file, applied in order, written so that running
it again changes nothing that is already done. `13-postgres-redis/migrations/` has two:

- `001_stops.sql`: create the `stops` table if it does not exist, with route 1's stops;
- `002_route_7.sql`: route 7's stops, `ON CONFLICT (name) DO NOTHING` so a second run skips them.

Real projects use a migration tool (Alembic for Python, Flyway or Liquibase for Java, Prisma for Node) that also
records which migrations ran. The idea is the same: **migrations run on every deploy, before the new code starts**.

In Compose, that is a **one-off service**: a container that runs one command and exits.

```yaml
  migrate:
    image: postgres:19-alpine
    command: ["sh", "-c", "for f in /migrations/*.sql; do echo \"applying $$f\"; psql -q -h db -U postgres -v ON_ERROR_STOP=1 -f $$f || exit 1; done"]
    environment:
      PGPASSWORD: busboard
    volumes:
      - ./migrations:/migrations:ro
    depends_on:
      db: { condition: service_healthy }
```

It uses the Postgres image only for its `psql` program, connects to `db` by name, applies every file in order, and
stops at the first error (`ON_ERROR_STOP=1`, `|| exit 1`). `$$f` is how Compose writes a literal `$f`: a single `$`
would make Compose replace it with an environment variable. Then the API waits for the job to **finish successfully**:

```yaml
    depends_on:
      migrate: { condition: service_completed_successfully }
```

If a migration fails, the job exits with an error, and the new API never starts against a half-changed database.
:::

:::step{type=task task=migrate_route title="Your turn: route 7 by migration" file="13-postgres-redis/compose.yaml" line="25-33"}
In `13-postgres-redis/compose.yaml`:

1. replace the `migrate_route` TODO with the `migrate` service above;
2. in `api`'s `depends_on`, replace `db: { condition: service_healthy }` with
   `migrate: { condition: service_completed_successfully }` (the job already waits for `db`).

Apply it and read what the job did:

```bash run
cd /workspace/13-postgres-redis
docker compose up -d --wait 2>&1 | grep -E "migrate" | tail -2
docker compose logs migrate
docker compose ps -a --format "table {{.Service}}\t{{.Status}}" | grep -E "SERVICE|migrate|api"
docker compose exec db psql -U postgres -tAc "SELECT route, count(*) FROM stops GROUP BY route ORDER BY route"
```

```text
 Container busboard-migrate-1 Waiting 
 Container busboard-migrate-1 Exited 
migrate-1  | applying /migrations/001_stops.sql
migrate-1  | psql:/migrations/001_stops.sql:6: NOTICE:  relation "stops" already exists, skipping
migrate-1  | applying /migrations/002_route_7.sql
SERVICE   STATUS
api       Up 26 seconds (healthy)
migrate   Exited (0) 2 seconds ago
1|3
7|3
```

Route 7 is in. `migrate` is `Exited (0)`: a finished job is the expected state, not a failure. Run the whole thing
again, as the next deploy will, and nothing is doubled:

```bash run
docker compose down >/dev/null 2>&1; docker compose up -d --wait >/dev/null 2>&1
docker compose logs migrate | tail -2; docker compose exec db psql -U postgres -tAc "SELECT count(*) FROM stops"
```

```text
migrate-1  | psql:/migrations/001_stops.sql:6: NOTICE:  relation "stops" already exists, skipping
migrate-1  | applying /migrations/002_route_7.sql
6
```

The usual slip: **`$f` with one dollar.** Compose replaces it with an (empty) environment variable before the shell
ever sees it, and the job runs `psql -f` with no file. `docker compose config` shows what the command became.

Press **Check**.
:::

:::step{type=history title="Redis, and where its data lives"}
In 2009, **Salvatore Sanfilippo**, a programmer in Sicily, was building a real-time web analytics service and found
that ordinary databases could not keep up with the writes. He wrote his own in-memory store and published it: **Redis**
(REmote DIctionary Server). Keeping everything in memory is what makes it fast; it also means that, by itself, a
crash loses whatever was in memory.

Salvatore Sanfilippo, known online as antirez, who wrote Redis and looked after it for more than a decade.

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
gives no such chance. `docker kill --signal KILL` is the closest thing: the process is gone at once. Try it with this
chapter's cache, which runs with Redis's defaults:

```bash run
cd /workspace/13-postgres-redis
docker compose exec cache redis-cli set marker "route 21 opens on Monday"; sleep 2
docker kill --signal KILL busboard-cache-1 >/dev/null
docker compose start cache 2>&1 | tail -1; sleep 2
docker compose exec cache redis-cli get marker
```

```text
OK
 Container busboard-cache-1 Started 

```

The key was written, the server answered `OK`, and after the crash the answer is empty: the key never reached the
disk. With the defaults, a key is safe only after the next snapshot.
:::

:::step{type=task task=redis_persist title="Your turn: a cache that survives a crash" file="13-postgres-redis/compose.yaml" line="17-23"}
In `13-postgres-redis/compose.yaml`, replace the `redis_persist` TODO under `cache` with:

1. `command: ["redis-server", "--appendonly", "yes"]` (the image's default command, plus the AOF switch);
2. a named volume `cache-data` at `/data` (where the Redis image keeps its files), declared at the end of the file
   next to `db-data`.

Apply it and crash it again:

```bash run
cd /workspace/13-postgres-redis
docker compose up -d --wait >/dev/null 2>&1
docker compose exec cache redis-cli config get appendonly
docker compose exec cache redis-cli set marker "route 21 opens on Monday"; sleep 2
docker kill --signal KILL busboard-cache-1 >/dev/null
docker compose start cache 2>&1 | tail -1; sleep 2
docker compose exec cache redis-cli get marker
docker compose exec cache ls /data /data/appendonlydir
```

```text
appendonly
yes
OK
 Container busboard-cache-1 Started 
route 21 opens on Monday
/data:
appendonlydir
dump.rdb

/data/appendonlydir:
appendonly.aof.1.base.rdb
appendonly.aof.1.incr.aof
appendonly.aof.manifest
```

The key survived. On start-up Redis read the snapshot (`base.rdb`) and replayed the writes logged since
(`incr.aof`). Check writes its own key, waits two seconds, kills Redis with signal 9, and expects the key back.

The usual slip: **`--appendonly yes` without the volume.** The crash test passes (the container keeps its own
files), but `docker compose down` and `up` make a new container, and the data is gone. The volume is what outlives
the container.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A teammate adds `003_route_9.sql` to `initdb/` on the production server and restarts Postgres. What happens?
:::
- [ ] Route 9 is added
- [x] Nothing: the data volume already holds a database, so the init scripts are skipped
- [ ] Postgres runs every init script again, duplicating routes 1 and 7
:::explain
Init scripts belong to the first start of an empty volume. Changes go in `migrations/`, applied by the job on every
deploy.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Busboard's Redis holds live positions that expire after 90 seconds anyway. Is AOF worth it there?
:::
- [ ] No: data that expires never needs saving
- [x] It is a judgement: losing 90 seconds of positions after a crash is tolerable for a board, but AOF costs little, and the same Redis may hold things that matter more (sessions, queues); knowing the trade-off is the point
- [ ] Yes: Redis always needs AOF
:::explain
Durability costs disk writes. For a pure cache, many teams turn persistence off entirely; for anything that must not
be lost, they turn AOF on. Choose on purpose, not by default.
:::
:::

:::step{type=deep-dive title="Go deeper: databases in containers, in production"}
**Should production databases run in containers at all?** Many teams run them in containers on a dedicated machine
with a volume on a fast, backed-up disk, exactly as here; many others pay a cloud provider for a managed database
(automatic backups, failover, upgrades) and run only their own services in containers. Both are respectable.
What matters is the same either way: where the data lives, how it is backed up (chapter 22), and how a restore is
tested.

**Upgrading Postgres across major versions** (18 to 19) needs `pg_upgrade` or a dump and restore; a new image on the
old volume does not convert the files. This is why the Postgres 18 images keep data under a versioned folder
(`/var/lib/postgresql/19/docker`, chapter 4).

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
- tell RDB snapshots from the append-only file, and show the difference with a real crash;
- run Redis with AOF on a named volume so it survives `kill -9`, `down` and `up`.

Next, chapter 14: the development loop. Edit Busboard's code and see the change in the Preview tab in about a second,
with no rebuild.
:::
