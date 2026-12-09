:::step{type=story title="The depot's server, for real"}
Busboard is going to run on one server at the bus depot, with Compose, serving every screen in the city. Two things
separate that from the laptop setup you have built:

- **One API is a single point of failure.** When it restarts (a deploy, a crash, chapter 15's restart policy), the
  board stops answering for a few seconds. Two copies behind the web front keep answering while one is replaced.
- **Data that is not backed up is data you will lose.** The volume keeps Postgres safe from a container's death, not
  from a disk's, a mistaken `down -v`, or a bad migration. A backup that has never been restored is not yet a backup.

Compose runs one machine, not a cluster, and it is honest to say what it can and cannot do; today you use it as far as
it goes.

:::mission
Run two copies of the API behind the web front and watch requests spread over both, then back up the database with a
one-off job and prove the backup by restoring it into a scratch database.
:::
:::

:::step{type=concept title="More than one copy of a service"}
In Compose, `deploy.replicas` sets how many containers a service runs:

```yaml
  api:
    deploy:
      replicas: 2
```

Compose names them `busboard-api-1` and `busboard-api-2`, and Docker's DNS answers the service name `api` with
**both** addresses (chapter 10). nginx, in the web front, looks `api` up when it starts and spreads requests over every
address it got, in turn (round-robin), skipping one that stops answering. So a second copy needs no change to
`nginx.conf`.

Two things a replicated service cannot have:

| Setting | Why not |
|---|---|
| `container_name:` | two containers cannot share one name |
| a fixed published port (`ports: ["8080:8080"]`) | two containers cannot publish the same port; publish the front (web) instead |

Busboard's API has neither: only `web` is published, exactly so it can stand in front of several copies.
:::

:::step{type=task task=two_replicas title="Your turn: two copies of the API" file="22-prod-compose/compose.yaml" line="56-58"}
In `22-prod-compose/compose.yaml`, replace the TODO under `api` with `deploy:` and, under it, `replicas: 2`. Start
this chapter's Busboard:

```bash run
cd /workspace/22-prod-compose
docker compose up -d --build --wait 2>&1 | grep -E "api-[12] (Started|Healthy)" | head -4
docker compose ps --format "{{.Name}} {{.Status}}" | grep api
```

```text
 Container busboard-api-1 Started 
 Container busboard-api-2 Started 
 Container busboard-api-1 Healthy 
 Container busboard-api-2 Healthy 
busboard-api-1 Up 6 seconds (healthy)
busboard-api-2 Up 6 seconds (healthy)
```

Every answer says which container served it (`served_by`, the container's hostname). Ask through the web front, many
times:

```bash run
for i in $(seq 200); do curl -s localhost:8080/api/arrivals | python3 -c "import sys,json; print(json.load(sys.stdin)['served_by'])"; done | sort | uniq -c
```

```text
    100 07409c7f9588
    100 83d86b948cec
```

Exactly half each. (With only 20 requests, this lesson saw 18 and 2: nginx runs one worker process per CPU, 18 on the
machine this was written on, and each worker keeps its own turn, so a short burst leans towards the first address.
Over many requests it evens out.) nginx sees both addresses:

```bash run
docker compose exec web sh -c "nslookup api 127.0.0.11 2>/dev/null | grep -A3 Name"
```

```text
Name:	api
Address: 10.251.0.6
Name:	api
Address: 10.251.0.5
```

The usual slip: **scaling while web runs.** nginx resolves `api` when it starts. If you add a second API copy to a
running project, nginx keeps using the one address it knew until it is restarted: `docker compose up -d
--force-recreate web`. Check sends 60 requests through the web front and expects answers from two containers.

Press **Check**.
:::

:::step{type=concept title="Updating a running service"}
A new release of the API (`docker compose up -d` after the image changed) replaces its containers. What a learner
should know, honestly:

- Compose stops the old containers and starts the new ones. With two replicas there is usually a moment when both are
  being replaced, so it is **not** a guaranteed zero-downtime update.
- A gentler update by hand: start more copies of the new version, wait for them to be healthy, then remove the old
  ones (`docker compose up -d --scale api=4 --no-recreate`, then scale back), or replace one container at a time.
- Real zero-downtime rollouts, with automatic rollback when the new version is unhealthy, are what orchestrators do:
  Kubernetes' Deployments (the next course) do exactly that, one replica at a time, by default.

Compose's honest strength on one server: the same file, the same images by digest (chapter 20), restarts, health,
limits and logs. Its honest limit: one machine, and simple updates.
:::

:::step{type=history title="Backups nobody had restored"}
On 31 January 2017, an engineer at GitLab.com, tired and late at night, ran a delete command on the wrong database
server and removed most of the production data. The company then found that, of the several backup methods it believed
it had, most were not working: some had silently failed for months, others had never been tested. The newest usable
copy was about six hours old, and six hours of users' work was lost. GitLab published the whole story openly, and it
became the most cited lesson of its kind in the industry.

:::solved
**Test the restore, not the backup.** A backup is proven only when it has been restored and checked. Automate both.
:::
:::

:::step{type=concept title="A backup job"}
For Postgres, the safest backup of a running database is its own dump tool, `pg_dump`: a consistent snapshot of the
database, taken while it keeps working (copying the data files of a running database can give a broken copy). With
`-Fc` it writes a compressed archive that `pg_restore` can read.

Large organisations still keep backups on tape, in robotic libraries like this one: a copy on another kind of storage, often in another building, survives what destroys the original.

:::photo{src="/lesson-images/docker/tape-library-robot.webp" alt="A narrow aisle inside a tape library, walls of tape cartridges on both sides and a robotic arm on a column between them" credit="D Coetzee" license="CC0" source="https://commons.wikimedia.org/wiki/File%3ARobotic_arm_in_StorageTek_tape_library_at_NERSC.jpg"}
Inside a StorageTek tape library at NERSC: a robot fetches backup tapes from walls of cartridges.
:::

In Compose, a backup is one more one-off job, kept out of normal starts with a profile (chapter 14):

```yaml
  backup:
    image: postgres:19-alpine
    profiles: [ops]
    user: "1000"
    command: ["sh", "-c", "pg_dump -h db -U postgres -Fc -f /backups/busboard-$$(date +%Y%m%d-%H%M%S).dump postgres && ls -l /backups"]
    environment:
      PGPASSWORD: busboard
    volumes:
      - ./backups:/backups
    depends_on:
      db: { condition: service_healthy }
```

`user: "1000"` writes the file as you, not as root, so you can move or delete it. `$$(date ...)` names each file by
its time (the doubled `$` again, so Compose leaves it to the shell). Run it with
`docker compose --profile ops run --rm backup`; on the depot's server, a timer would run it every night.

A backup only on the same server protects against mistakes, not against losing the server. The usual rule, from
photography: **3 copies, on 2 kinds of storage, 1 somewhere else**. The next step after this chapter is copying
`backups/` off the machine (to object storage, for example).
:::

:::step{type=task task=backup_restore title="Your turn: a backup, proven" file="22-prod-compose/restore.sh" line="1-3"}
1. In `22-prod-compose/compose.yaml`, replace the `backup_restore` TODO with the `backup` service above, and run it:

```bash run
cd /workspace/22-prod-compose
docker compose --profile ops run --rm backup 2>&1 | tail -2
```

```text
total 4
-rw-r--r--    1 1000     root          3270 Dec  9 15:28 busboard-20261209-152858.dump
```

2. In `22-prod-compose/restore.sh`, replace the TODO lines with a script that proves the newest dump restores. Every
   piece is a command you know:

```bash
set -e
dump=$(ls -t backups/*.dump | head -1)
docker rm -f restore-test >/dev/null 2>&1 || true
docker run -d --name restore-test -e POSTGRES_PASSWORD=scratch postgres:19-alpine >/dev/null
until docker exec restore-test pg_isready -U postgres -q; do sleep 1; done; sleep 2
docker cp "$dump" restore-test:/tmp/restore.dump
docker exec restore-test pg_restore -U postgres -d postgres /tmp/restore.dump
echo "backup $dump"
echo "live:     $(docker exec busboard-db-1 psql -U postgres -tAc 'SELECT count(*) FROM stops') stops"
echo "restored: $(docker exec restore-test psql -U postgres -tAc 'SELECT count(*) FROM stops') stops"
docker rm -f restore-test >/dev/null
```

`docker cp` copies a file into a container; `set -e` stops the script at the first failing command, so a broken
dump cannot pass quietly. Run it:

```bash run
bash restore.sh
```

```text
backup backups/busboard-20261209-152858.dump
live:     6 stops
restored: 6 stops
```

The backup restores into a database that never saw Busboard, with the same six stops. Check restores your newest dump
itself, compares the counts, and runs your `restore.sh`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is the web front published on port 8080, and not the API?
:::
- [ ] nginx is faster than the API
- [x] Two API copies cannot publish the same port; one published front spreads requests over however many copies run behind it
- [ ] The API cannot listen on 8080
:::explain
That is the shape of almost every production service: one published entry point (a reverse proxy or load balancer),
many private copies behind it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your nightly backup job has run for a year without errors. Are your backups good?
:::
- [ ] Yes: no errors means good backups
- [x] You do not know until you restore one: test restores, automatically and regularly, compare what comes back, and keep copies off the machine
- [ ] Only if the files are large
:::explain
GitLab's backup jobs "ran" too. Make the restore test part of the schedule, and alert on it, the same as the backup.
:::
:::

:::step{type=deep-dive title="Go deeper: what Compose leaves to you on a server"}
**Starting at boot.** With `restart: unless-stopped` on each service, Docker starts them again after a reboot. Many
teams also run `docker compose up -d` from a systemd unit, so the project is brought to its file's state on boot.

**Shipping updates.** A server pulls images by digest (`docker compose -f compose.yaml -f compose.prod.yaml pull` then
`up -d`), with the files coming from Git. Tools that watch the registry and update automatically exist; most teams
prefer a pipeline step they can see.

**Secrets on the server.** The `secrets/feed_token.txt` file is created on the server from a secret store, with tight
permissions, never copied from a laptop.

**When to move on.** Several servers, automatic rescheduling when one dies, rolling updates with rollback, autoscaling:
that is the point where a team moves from Compose to Kubernetes. The images, health checks, limits, secrets and logs
you built carry over unchanged.
:::

:::step{type=recap}
You can now:

- run several copies of a service with `deploy.replicas`, and explain why it cannot have a fixed name or port;
- spread requests over copies through one published front, and explain how nginx and Docker's DNS do it;
- describe honestly what Compose does and does not do when it updates a running service;
- back up Postgres with `pg_dump -Fc` as a one-off Compose job that writes files you own;
- prove a backup by restoring it into a scratch database and comparing the data;
- tell the GitLab story of 2017, and the 3-2-1 rule.

Next, chapter 23, the last: ship Busboard 1.0. One release checklist, the same one the grader uses, turned green.
:::
