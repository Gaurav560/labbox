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
In Compose, `deploy.replicas` sets how many containers a service runs. Here are three ticket gates, each a tiny web server
that knows its own name:

```bash run
mkdir -p /tmp/gates && cd /tmp/gates
cat > compose.yaml <<'END'
name: gates
services:
  gate:
    image: busybox:1.38
    init: true
    command: sh -c "hostname > /tmp/index.html; httpd -f -p 8000 -h /tmp"
    deploy:
      replicas: 3
END
docker compose up -d 2>&1 | grep Started
docker compose exec gate nslookup -type=a gate | grep -A1 Name
docker compose down 2>&1 | grep Removed
```

```text
 Container gates-gate-1 Started
 Container gates-gate-2 Started
 Container gates-gate-3 Started
Name:   gate
Address: 10.251.2.3
Name:   gate
Address: 10.251.2.4
Name:   gate
Address: 10.251.2.2
 Container gates-gate-2 Removed
 Container gates-gate-3 Removed
 Container gates-gate-1 Removed
 Network gates_default Removed
```

Compose numbers the containers, and Docker's DNS answers the one name `gate` with **three** addresses (chapter 10). What happens
with them is up to the program that asked. nginx, in Busboard's web front, looks `api` up when it starts, and takes every
address it gets: it passes requests to them in turn (round-robin), and when one does not answer, it tries the next.

How long does it wait before it tries the next? By default up to 60 seconds, far too long for a board. So this chapter's
`web/nginx.conf` has one new line, `proxy_connect_timeout 1s;`. Measured with one of two copies stopped: 100 of 100 requests
got their answer, and the slowest took 1.02 seconds. (Without that line, one of them took 38 seconds.)

Two things a replicated service cannot have:

| Setting | Why not | What Docker says |
|---|---|---|
| `container_name:` | two containers cannot share one name | `can't set container_name and deploy.replicas as container name must be unique` |
| a fixed published port (`ports: ["8080:8080"]`) | two containers cannot publish the same port; publish the front (web) instead | `Bind for 0.0.0.0:8080 failed: port is already allocated` |

Busboard's API has neither: only `web` is published, exactly so it can stand in front of several copies.
:::

:::step{type=task task=two_replicas title="Your turn: two copies of the API" file="22-prod-compose/compose.yaml" line="56-58"}
In `22-prod-compose/compose.yaml`, replace the TODO under `api`: the service runs **two** copies. Start this chapter's Busboard:

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
cd /workspace/22-prod-compose
docker compose up -d --build --wait 2>&1 | grep -E "Image|api-[12] Healthy|rror|failed|yaml|invalid"
docker compose ps --format "table {{.Name}}\t{{.Status}}"
```

```text
 Image busboard-api:1.0 Building
 Image busboard-feed:2.2 Building
 Image busboard-api:1.0 Built
 Image busboard-feed:2.2 Built
 Container busboard-api-2 Healthy
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
 Container busboard-api-1 Healthy
NAME               STATUS
busboard-api-1     Up 12 seconds (healthy)
busboard-api-2     Up 10 seconds (healthy)
busboard-cache-1   Up 18 seconds (healthy)
busboard-db-1      Up 19 seconds (healthy)
busboard-feed-1    Up 14 seconds
busboard-web-1     Up 2 seconds
```

Every answer says which container served it (`served_by`, the container's hostname). Ask through the web front, many
times:

```bash run
ask() { for i in $(seq $1); do curl -s localhost:8080/api/arrivals | grep -o '"served_by":"[0-9a-f]*"'; done | sort | uniq -c; }
echo "20 requests:";  ask 20
echo "200 requests:"; ask 200
cd /workspace/22-prod-compose
echo "nginx workers: $(docker compose exec web ps | grep -c 'worker process')"
docker compose exec web nslookup -type=a api | grep -A1 Name
```

```text
20 requests:
      2 "served_by":"22b13e648638"
     18 "served_by":"6f99a59d0577"
200 requests:
    100 "served_by":"22b13e648638"
    100 "served_by":"6f99a59d0577"
nginx workers: 16
Name:   api
Address: 10.251.1.2
Name:   api
Address: 10.251.1.3
```

200 requests go half to one copy and half to the other. nginx found two addresses behind the name `api` (the last lines), and
passes requests to them in turn. Then why 18 and 2 for the first twenty? nginx runs one worker process for each CPU it sees, 16 when
this was written, and every worker counts for itself, beginning with the first address. Twenty requests reach many workers for
the first time. The more requests come, the more even it gets.

The usual slip: **scaling while web runs.** nginx resolves `api` when it starts. If you add a second API copy to a
running project, nginx keeps using the one address it knew until you start it again: `docker compose up -d
--force-recreate web`. Check sends 60 requests through the web front and expects answers from two containers.

Press **Check**.
:::

:::step{type=concept title="Updating a running service"}
A new release of the API (`docker compose up -d` after the image or the file has changed) replaces its containers. Does the board
notice? Measure it. This asks for arrivals ten times a second while Compose replaces both copies:

```bash run
cd /workspace/22-prod-compose
for i in $(seq 150); do curl -s -m 5 -o /dev/null -w "%{http_code}\n" localhost:8080/api/arrivals; sleep 0.1; done > /tmp/codes.txt &
sleep 1; docker compose up -d --no-deps --force-recreate --wait api 2>&1 | grep -E "Started|Healthy"
wait; echo "answers by HTTP code:"; sort /tmp/codes.txt | uniq -c
```

```text
 Container busboard-api-1 Started
 Container busboard-api-2 Started
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
answers by HTTP code:
    112 200
     37 502
      1 504
```

`502` and `504` are what nginx says when none of its copies answers. Compose replaced both copies at nearly the same moment, and
until the new ones listened, there was nobody to ask. (Your numbers will differ: the longer a program needs to start, the more
requests fail.) The board asks again five seconds later, so a passenger hardly notices. In a shop at noon, somebody could not pay.

You can do it more gently by hand: first the new copies, then the old ones away. Measure again:

```bash run
cd /workspace/22-prod-compose
old=$(docker compose ps -q api)
for i in $(seq 250); do curl -s -m 5 -o /dev/null -w "%{http_code}\n" localhost:8080/api/arrivals; sleep 0.1; done > /tmp/codes.txt &
sleep 1; docker compose up -d --no-deps --no-recreate --scale api=4 --wait api 2>&1 | grep Started
docker compose exec web nginx -s reload
sleep 1; docker stop $old; docker compose exec web nginx -s reload; docker rm $old
wait; echo "answers by HTTP code:"; sort /tmp/codes.txt | uniq -c
docker compose down 2>&1 | grep -c Removed
docker compose up -d --wait 2>&1 | grep -E "api-[12] Healthy|rror|failed|yaml|invalid"
```

```text
 Container busboard-api-3 Started
 Container busboard-api-4 Started
2026/12/24 01:42:26 [notice] 111#111: signal process started
8586713fedf66e969b1370daefdfae65f6a761c625418936c093c0da31e0056a
276722743bd83bfab204cb8a01bbd6802bbd69f2ac55639d264919edc90ea951
2026/12/24 01:42:30 [notice] 133#133: signal process started
8586713fedf66e969b1370daefdfae65f6a761c625418936c093c0da31e0056a
276722743bd83bfab204cb8a01bbd6802bbd69f2ac55639d264919edc90ea951
answers by HTTP code:
    250 200
9
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
```

1. `--scale api=4` asks for four copies, and `--no-recreate` leaves the two old ones alone. So two new ones start beside them, and
   `--wait` waits until they are healthy. After a `docker compose build`, the new ones would have the new version.
2. `nginx -s reload` makes nginx read its configuration again and look `api` up again. Now it knows all four. Without this step the
   new copies would never get a request.
3. The two old copies finish what they are doing and stop (chapter 7). A second reload makes nginx forget their addresses, and
   `docker rm` removes them.

Not one request failed. (The last two lines start Busboard afresh, only so that the copies have the numbers 1 and 2 again.)

This is what an orchestrator such as Kubernetes does for you: it replaces a few copies at a time, a quarter of them by default, and
waits until the new ones are ready.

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

Here is the whole life of a backup, with a small database of room keys. It is dumped, then an accident happens, and then the dump
goes into a **new** Postgres that has never seen the keys:

```bash run
docker rm -f keys keys-test
docker run -d --name keys -e POSTGRES_PASSWORD=scratch postgres:19-alpine
for i in $(seq 60); do docker exec keys pg_isready -h 127.0.0.1 && break; sleep 1; done
docker exec keys psql -U postgres -c "CREATE TABLE keys (room int)" -c "INSERT INTO keys VALUES (101), (102), (201)"
mkdir -p /tmp/keys && cd /tmp/keys
docker exec keys pg_dump -U postgres -Fc postgres > monday.dump; ls -l
docker exec keys psql -U postgres -c "DROP TABLE keys"
echo "== into a new Postgres:"
docker run -d --name keys-test -e POSTGRES_PASSWORD=scratch postgres:19-alpine
for i in $(seq 60); do docker exec keys-test pg_isready -h 127.0.0.1 && break; sleep 1; done
docker cp monday.dump keys-test:/tmp/restore.dump
docker exec keys-test pg_restore -U postgres -d postgres /tmp/restore.dump
echo "restored: $(docker exec keys-test psql -U postgres -tAc 'SELECT count(*) FROM keys') keys"
docker rm -f keys keys-test
```

```text
3fb81185e6d1002bcae56cca49545e244e2d80c92b4f43720279707879104792
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - accepting connections
CREATE TABLE
INSERT 0 3
total 4
-rw-r--r-- 1 learner learner 1477 Dec 24 01:43 monday.dump
DROP TABLE
== into a new Postgres:
273fade92b421eb6a13289ed9f6693ab2a96458406d3c0b479389ff97eaf0a80
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - accepting connections
Successfully copied 1.48kB (transferred 3.07kB) to keys-test:/tmp/restore.dump
restored: 3 keys
keys
keys-test
```

`docker cp` copies a file into a container. The loop waits until the server answers over the network address, as in chapter 12.
`psql -tAc` prints only the value.

Large organisations still keep backups on tape, in robotic libraries like this one: a copy on another kind of storage, often in
another building, survives what destroys the original.

:::photo{src="/lesson-images/docker/tape-library-robot.webp" alt="A narrow aisle inside a tape library, walls of tape cartridges on both sides and a robotic arm on a column between them" credit="D Coetzee" license="CC0" source="https://commons.wikimedia.org/wiki/File%3ARobotic_arm_in_StorageTek_tape_library_at_NERSC.jpg"}
Inside a StorageTek tape library at NERSC: a robot fetches backup tapes from walls of cartridges.
:::

In Compose, a backup is one more one-off job, kept out of normal starts with a profile (chapter 14). Here is such a job for the
gates. It writes a list into a folder of this machine:

```bash run
mkdir -p /tmp/gates/lists && cd /tmp/gates
cat > compose.yaml <<'END'
name: gates
services:
  gate:
    image: busybox:1.38
    command: sleep 1000
  list:
    image: busybox:1.38
    profiles: [ops]
    user: "1000"
    command: ["sh", "-c", "echo 'gate 3 is closed' > /lists/gates-$$(date +%Y%m%d-%H%M%S).txt && ls -l /lists"]
    volumes:
      - ./lists:/lists
END
docker compose config --services
docker compose --profile ops run --rm list
docker compose down 2>&1 | grep Removed
```

```text
gate
[+] run 2/2
 ✔ Network gates_default                 Created  0.1s
 ✔ Container gates-list-run-e16bd0fad2d8 Created  0.2s
total 4
-rw-r--r--    1 1000     root            17 Dec 24 01:43 gates-20261224-014353.txt
 Network gates_default Removed
```

`config --services` shows only `gate`: a normal start leaves the job out. `user: "1000"` writes the file as you, not as root, so
you can move or delete it. `$$(date ...)` names each file by its time (the doubled `$` again, so that Compose leaves it to the
shell). `run --rm` starts the job once and removes its container; on the depot's server, a timer would do that every night.

A backup only on the same server protects against mistakes, not against losing the server. The usual rule, from
photography: **3 copies, on 2 kinds of storage, 1 somewhere else**. The next step after this chapter is copying
`backups/` off the machine (to object storage, for example).
:::

:::step{type=task task=backup_restore title="Your turn: a backup, proven" file="22-prod-compose/restore.sh" line="1-3"}
Two parts: the job that makes a backup, and the script that proves it.

**The job.** In `22-prod-compose/compose.yaml`, replace the `backup_restore` TODO with a service `backup`, a job like the gates'
`list`:

- it runs `postgres:19-alpine` as user 1000, belongs to the profile `ops`, and starts only when `db` is healthy;
- it dumps the database `postgres` of `db` in the `-Fc` form into the folder `backups` next to the Compose file. The file's name is
  `busboard-DATE-TIME.dump`.

From another container, `pg_dump` needs to know where to go: `-h db -U postgres`. It takes the name of the file with `-f`, and the
password from the environment variable `PGPASSWORD`. Give the job the secret `db_password` and let its shell fill that variable, as
`migrate` does in the same file. Run the job:

```bash run
cd /workspace/22-prod-compose
docker compose --profile ops run --rm backup 2>&1 | grep -vE "Container|Network"
ls -l backups
```

```text
total 4
-rw-r--r--    1 1000     root          3271 Dec 24 01:43 busboard-20261224-014357.dump
total 4
-rw-r--r-- 1 learner root 3271 Dec 24 01:43 busboard-20261224-014357.dump
```

The first list comes from the job, if yours ends with `ls -l` like the gates' job. The second is your own look at the same file: the
owner is number 1000 in there, and here that number has your name, `learner`.

If `pg_dump` asks for a `Password:`, or says `password authentication failed`, the job did not get the password: look at `PGPASSWORD`
again. A run that failed leaves a file of 0 bytes in `backups/`. Delete it: `restore.sh`, which comes next, takes the newest file.

**The proof.** `22-prod-compose/restore.sh` takes the newest dump and does with it what you saw with the keys:

1. it starts a fresh Postgres in a container named `restore-test`, and waits until it is ready;
2. it copies the newest file of `backups/` into it and restores it (`ls -t backups/*.dump` lists the newest first);
3. it prints how many stops the live database has (container `busboard-db-1`, table `stops`) and how many came back, in two lines:
   `live: N stops` and `restored: N stops`;
4. it removes `restore-test`.

Begin the script with `set -e`: it then stops at the first command that fails, so a broken dump cannot pass quietly. And it has to
work a second time, too. Run it:

```bash run
cd /workspace/22-prod-compose
bash restore.sh
```

```text
c5ec4931cab384ab59651d67134cca882556c36a3806301b080803d4b4dc0b03
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - no response
127.0.0.1:5432 - accepting connections
Successfully copied 3.27kB (transferred 5.12kB) to restore-test:/tmp/restore.dump
backup backups/busboard-20261224-014357.dump
live:     6 stops
restored: 6 stops
restore-test
```

The backup restores into a database that never saw Busboard, with the same six stops. Check runs your job once more, restores that
dump itself and compares the counts. Then it puts a dump of its own into `backups/`, the newest one, with one stop more, and runs your
`restore.sh`. The right answer is then 6 live and 7 restored: so your script shows which dump it takes, and which database it counts.

The usual slip: **no wait before the restore.** A new Postgres needs some seconds. A `pg_restore` that comes too early finds
nobody:

```text
pg_restore: error: connection to server on socket "/run/postgresql/.s.PGSQL.5432" failed: No such file or directory
        Is the server running locally and accepting connections on that socket?
```

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Two copies of the API run now. Why is only the web front published on port 8080?
:::
- [ ] nginx answers faster than Python, so it has to stand in front
- [x] Two copies cannot share one published port, and the front reaches both
- [ ] The API listens on another port inside its container
:::explain
One published front spreads the requests over however many copies run behind it. That is the shape of almost every production
service: one published entry point (a reverse proxy or load balancer), many private copies behind it.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Your nightly backup job has run for a year without errors. Are your backups good?
:::
- [x] You cannot know yet
- [ ] Yes, because a job that fails would have said so
- [ ] Yes, if the files grow a little every night
:::explain
You know it when you have restored one. GitLab's backup jobs "ran", too. Test restores automatically and regularly, compare what
comes back, and keep copies off the machine. Make the restore test part of the schedule, and let it raise an alarm like the backup.
:::
:::

:::step{type=deep-dive title="Go deeper: what Compose leaves to you on a server"}
**Starting at boot.** With `restart: unless-stopped` on each service, Docker starts them again after a reboot. Many
teams also run `docker compose up -d` from a systemd unit, so the project is brought to its file's state on boot.

**Shipping updates.** A server pulls images by digest and starts them (`docker compose pull`, then `docker compose up -d`), with the
files coming from Git. Chapter 23 does it, in a folder without any source code. Tools that watch the registry and update automatically
exist; most teams prefer a pipeline step they can see.

**Secrets on the server.** The files in `secrets/` are created on the server from a secret store, never copied from a laptop. Close the
folder to the server's other users (`chmod 700 secrets`), not the files: the API's user has to read them (chapter 23).

**When to move on.** Several servers, a new home for the containers when one server dies, updates copy by copy that wait until each
new one is ready, more copies when the load grows: that is the point where a team moves from Compose to Kubernetes. The images, health checks, limits, secrets and logs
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
