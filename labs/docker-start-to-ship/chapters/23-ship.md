:::step{type=story title="Release day"}
Twenty-three chapters ago, Busboard was one Python file in someone else's image, started with a long `docker run`,
taking ten seconds to stop, running as root, with its data in a container's own layer.

Release day is like the first run of the morning at a bus depot: everything has been checked, and the buses leave on time
because the checks were done the night before.

:::photo{src="/lesson-images/docker/bus-depot-mumbai.webp" alt="A bus depot in Mumbai on a grey morning, red city buses parked in a row under trees, apartment buildings behind" credit="AroundTheGlobe" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3ATardeo_Bus_Depot%2C_Mumbai.jpg"}
Tardeo bus depot, Mumbai.
:::

Today it ships as release 1.0 to the depot's server. Before a release, a platform team goes down a checklist. Not
because they distrust the developers, but because a checklist catches the one thing everyone forgot. Busboard's is in
`23-ship/release_check.py`: the same items this course's own checks use, every one of them something you learned to do.

A few things are still missing in this chapter's folder (a teammate prepared it in a hurry). Your job is the job of
every release: run the checklist, read what fails, fix it, run it again, until it is green.

:::mission
Run Busboard's release checklist, fix the image (labels, pinned bases) and the stack (restart policies, production by
digest) until all 31 items pass. Then take Busboard 1.0 to the depot, where there is no source code.
:::
:::

:::step{type=try title="Run the checklist" file="23-ship/release_check.py" line="1-4"}
Start this chapter's Busboard and your registry, make tonight's backup, and run the checklist. It takes a minute or two: it
stops and starts the API once, and crashes the database once, to see whether they recover.

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
docker rm -f registry
docker run -d --name registry --restart unless-stopped -p 5000:5000 -v registry-data:/var/lib/registry registry:3
cd /workspace/23-ship
docker compose up -d --build --wait 2>&1 | grep -E "Image|Healthy|rror"
docker compose --profile ops run --rm backup 2>&1 | tail -1
python3 release_check.py
```

```text
registry
5cd26e0210eedcbd313943225d6e5a305ae88ab1795723aa6cbca8fe3eb4290d
 Image busboard-api:1.0.0 Building
 Image busboard-feed:2.2 Building
 Image busboard-api:1.0.0 Built
 Image busboard-feed:2.2 Built
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-feed-1 Healthy
 Container busboard-web-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
-rw-r--r--    1 1000     root          3271 Dec 24 01:58 busboard-20261224-015800.dump
== The image
  [PASS] under 250 MB: 179 MB
  [PASS] runs as a non-root user: 10001
  [PASS] has a HEALTHCHECK: HEALTHCHECK in the Dockerfile
  [PASS] label org.opencontainers.image.version: 1.0.0
  [FAIL] label org.opencontainers.image.source: missing
  [FAIL] label org.opencontainers.image.revision: missing
  [PASS] no secret in any layer: the feed token is absent
  ...    scanning the image
  [PASS] no fixable HIGH or CRITICAL finding: 0 found
  [FAIL] base images pinned by digest: python:3.15, python:3.15-slim
  [PASS] docker build --check clean: clean
== The stack
  [FAIL] production runs api 1.0.0 by digest: busboard-api:1.0.0, not a digest
  [PASS] db running and healthy: 1 container(s)
  [PASS] cache running and healthy: 1 container(s)
  [PASS] api running and healthy: 2 container(s)
  [PASS] feed running and healthy: 1 container(s)
  [PASS] web running and healthy: 1 container(s)
  [PASS] only web is published: web
  [PASS] db: limits and log rotation: set
  [FAIL] db: restart policy: no
  [PASS] cache: limits and log rotation: set
  [FAIL] cache: restart policy: no
  [PASS] api: limits and log rotation: set
  [FAIL] api: restart policy: no
  [PASS] feed: limits and log rotation: set
  [PASS] feed: restart policy: unless-stopped
  [PASS] web: limits and log rotation: set
  [FAIL] web: restart policy: no
  [PASS] api stops in under 3 s: 0.7 s
  ...    db is killed; does it come back?
  ...    db is still down after 15 s
  ...    db is still down after 30 s
  ...    db is still down after 45 s
  [FAIL] db comes back by itself after kill -9: still down after 45 s
  [FAIL] its data intact: no stops
  ...    restoring the newest backup
  [PASS] restore.sh restores the newest backup: restored: 6 stops
21 of 31 pass
```

21 of 31. Read the whole list: every `FAIL` names its item and what it found. They fall into two groups, which are this chapter's
two tasks: the image, and the stack.

One more thing has happened: the checklist crashed the database, and **it is still down**. In this folder `db` has no restart
policy, so nobody started it again. Until you have repaired that, start it yourself after each run of the whole list:

```bash run
cd /workspace/23-ship
docker compose ps -a --format "table {{.Name}}\t{{.Status}}"
docker compose up -d --wait db 2>&1 | grep -E "db-1|rror"
sleep 8; docker compose ps --format "table {{.Name}}\t{{.Status}}"
```

```text
NAME                 STATUS
busboard-api-1       Up About a minute (unhealthy)
busboard-api-2       Up About a minute (unhealthy)
busboard-cache-1     Up About a minute (healthy)
busboard-db-1        Exited (137) 56 seconds ago
busboard-feed-1      Up About a minute
busboard-migrate-1   Exited (0) About a minute ago
busboard-web-1       Up About a minute
 Container busboard-db-1 Starting
 Container busboard-db-1 Started
 Container busboard-db-1 Waiting
 Container busboard-db-1 Healthy
NAME               STATUS
busboard-api-1     Up About a minute (healthy)
busboard-api-2     Up About a minute (healthy)
busboard-cache-1   Up About a minute (healthy)
busboard-db-1      Up 11 seconds (healthy)
busboard-feed-1    Up About a minute
busboard-web-1     Up About a minute
```

While the database was down, both copies of the API were `unhealthy`: their health check asks for it (chapter 12). They recovered
by themselves, some seconds after the database.
:::

:::step{type=concept title="What each item proves"}
The checklist is the course, in one page:

| Item | Proves | Chapter |
|---|---|---|
| under 250 MB | multi-stage build, slim base, a `.dockerignore` | 5, 9 |
| non-root user, HEALTHCHECK | locked down; Docker can tell whether it works | 17, 12 |
| version, source and revision labels | anyone can tell what this image is and where it came from | 8 |
| no secret in any layer | the token never touched an image | 18 |
| no fixable HIGH or CRITICAL finding | known vulnerabilities removed | 19 |
| base images pinned by digest | the build uses exactly the bases that were reviewed | 2 |
| `docker build --check` clean | the Dockerfile has none of BuildKit's warnings (exec form, ...) | 7 |
| production runs api 1.0.0 by digest | the file names, and the server runs, exactly what was tested and pushed | 20 |
| running and healthy; only web published | the system works, through one door | 10, 12 |
| limits, log rotation, restart policies | a failure stays small and heals itself | 15, 16 |
| stops in under 3 s | signals reach the program | 7 |
| db comes back after kill -9, data intact | crashes and data survive | 4, 15 |
| restore.sh works | the backup is real | 22 |

One detail in "db comes back": the checklist crashes Postgres from **outside** Docker, with
`docker run --rm --pid=host busybox:1.38 kill -9 PID`, a container that shares the machine's process list (chapter 1's
namespaces) and kills the database's process directly. Why not `docker kill`? Because Docker treats `docker kill` as a
stop you asked for, and `unless-stopped` respects your wish: the database would stay down, which is right for a
person, and useless for testing a crash.
:::

:::step{type=task task=release_image title="Your turn: a releasable image" file="23-ship/api/Dockerfile" line="1-36"}
Fix the image items:

1. **Pin the bases.** Both `FROM` lines in `23-ship/api/Dockerfile` that fetch an image get its digest, behind the tag (chapter 2).
   A pinned line looks like this: `FROM busybox:1.38@sha256:850f8d5d...`, with all 64 characters. Fetch both images and read
   their digests:

```bash run
docker pull -q python:3.15; docker pull -q python:3.15-slim
docker image inspect -f '{{index .RepoDigests 0}}' python:3.15 python:3.15-slim
```

```text
docker.io/library/python:3.15
docker.io/library/python:3.15-slim
python@sha256:df4a11766eb1fc814c2c6ee97f40f2b1344721187b8ba625cd4339577823c1c3
python@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
```

2. **Labels.** The image should say where its code is, and from which commit it was built. The standard names are
   `org.opencontainers.image.source` and `org.opencontainers.image.revision`. Do it as the version label does it: each value comes
   in as a build argument, `SOURCE` and `REVISION`, and is `unknown` when nobody gives one.
3. **Their values.** In `compose.yaml`, `api`'s build gives both arguments: `SOURCE` is the code's address,
   `https://git.varunpur-citybus.example/busboard`. `REVISION` is the Git commit in a real pipeline; here it is `1.0.0-release`.

Rebuild, and run the image part of the checklist. It is quick, and leaves the database alone:

```bash run
cd /workspace/23-ship
docker compose build api 2>&1 | grep -E "Image|rror"
python3 release_check.py image
```

```text
 Image busboard-api:1.0.0 Building
 Image busboard-api:1.0.0 Built
== The image
  [PASS] under 250 MB: 179 MB
  [PASS] runs as a non-root user: 10001
  [PASS] has a HEALTHCHECK: HEALTHCHECK in the Dockerfile
  [PASS] label org.opencontainers.image.version: 1.0.0
  [PASS] label org.opencontainers.image.source: https://git.varunpur-citybus.example/busboard
  [PASS] label org.opencontainers.image.revision: 1.0.0-release
  [PASS] no secret in any layer: the feed token is absent
  ...    scanning the image
  [PASS] no fixable HIGH or CRITICAL finding: 0 found
  [PASS] base images pinned by digest: all pinned
  [PASS] docker build --check clean: clean
10 of 10 pass
```

The usual slip: **a label without its `ARG`.** An argument exists only in the stage that declares it (chapter 8). Without
`ARG SOURCE` in the runtime stage, `$SOURCE` is empty, and the label too. `docker build --check api` finds it: `Usage of undefined
variable '$SOURCE'`.

Press **Check**.
:::

:::step{type=task task=release_stack title="Your turn: a releasable stack" file="23-ship/compose.yaml" line="1-5"}
Fix the stack items:

1. **Restart policies.** `db`, `cache`, `api` and `web` come back after a crash and after a reboot, as `feed` does already.
2. **The registry.** The image you have just built, `busboard-api:1.0.0`, goes to your registry as
   `localhost:5000/busboard-api:1.0.0`. (There may be a 1.0.0 from chapter 20 already. Yours replaces it. In a real team a release tag
   is never pushed twice; this would be 1.0.1.)
3. **Production by digest.** `compose.prod.yaml` names that image by its digest, and builds nothing (chapter 20).

Start it the production way, with both files, and run the whole checklist:

```bash run
cd /workspace/23-ship
docker compose -f compose.yaml -f compose.prod.yaml up -d --wait 2>&1 | grep -E "Healthy|rror"
time python3 release_check.py
```

```text
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-feed-1 Healthy
 Container busboard-web-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-2 Healthy
 Container busboard-api-1 Healthy
== The image
  [PASS] under 250 MB: 179 MB
  [PASS] runs as a non-root user: 10001
  [PASS] has a HEALTHCHECK: HEALTHCHECK in the Dockerfile
  [PASS] label org.opencontainers.image.version: 1.0.0
  [PASS] label org.opencontainers.image.source: https://git.varunpur-citybus.example/busboard
  [PASS] label org.opencontainers.image.revision: 1.0.0-release
  [PASS] no secret in any layer: the feed token is absent
  ...    scanning the image
  [PASS] no fixable HIGH or CRITICAL finding: 0 found
  [PASS] base images pinned by digest: all pinned
  [PASS] docker build --check clean: clean
== The stack
  [PASS] production runs api 1.0.0 by digest: localhost:5000/busboard-api@sha256:0a0f24e8d9c9dc50c1fd5dceb3de9e58bd5f9758736cc05d3e3b11f697f9abd2
  [PASS] db running and healthy: 1 container(s)
  [PASS] cache running and healthy: 1 container(s)
  [PASS] api running and healthy: 2 container(s)
  [PASS] feed running and healthy: 1 container(s)
  [PASS] web running and healthy: 1 container(s)
  [PASS] only web is published: web
  [PASS] db: limits and log rotation: set
  [PASS] db: restart policy: unless-stopped
  [PASS] cache: limits and log rotation: set
  [PASS] cache: restart policy: unless-stopped
  [PASS] api: limits and log rotation: set
  [PASS] api: restart policy: unless-stopped
  [PASS] feed: limits and log rotation: set
  [PASS] feed: restart policy: unless-stopped
  [PASS] web: limits and log rotation: set
  [PASS] web: restart policy: unless-stopped
  [PASS] api stops in under 3 s: 0.6 s
  ...    db is killed; does it come back?
  [PASS] db comes back by itself after kill -9: back
  [PASS] its data intact: 6 stops
  ...    restoring the newest backup
  [PASS] restore.sh restores the newest backup: restored: 6 stops
31 of 31 pass: ship it.

real    1m2.227s
user    0m1.060s
sys    0m0.857s
```

**31 of 31. Ship it.** Check runs its own copy of the same list (it does not trust `release_check.py`, which you could
edit).

The usual slip: **a new image, an old digest.** Every rebuild that changes something gives the image another digest. Push it again,
and copy the new digest into `compose.prod.yaml`; the list says when the two do not fit.

Press **Check**.
:::

:::step{type=try title="To another machine: what travels, and what stays"}
The release has passed. But it passed in your workshop: the source code lies in this folder, and both images were built here. The depot's
server has Docker, and nothing of Busboard. What does it need?

| What | How it gets there |
|---|---|
| the Compose files | copied, all of them. Compose also wants every file that another one names (`include: tools.yaml`) |
| `migrations/`, `web/` | copied. They are mounted into containers, so they are in no image |
| Busboard's own images | pulled from the registry, by digest |
| Postgres, Redis, nginx | pulled from Docker Hub, by digest too |
| the secrets | made or fetched on that server, never sent with the rest |
| the data | not at all: the server has volumes and backups of its own |
| `api/`, `feed/` | not at all: source code is for building, and nothing is built there |

Two pieces are missing. Production takes the API by digest, but it still **builds** the feed, and the depot has nothing to build it from. So
the feed goes to the registry as well, like the API (chapter 20). And Postgres, Redis and nginx stand in `compose.yaml` with a tag. A tag can
move (chapter 2), so the depot could fetch another Postgres than the one you have tested. Both repairs get a small file of their own; your
`compose.prod.yaml` stays as it is:

```bash run
cd /workspace/23-ship
docker tag busboard-feed:2.2 localhost:5000/busboard-feed:2.2
docker push localhost:5000/busboard-feed:2.2 | tail -1
cat > compose.depot.yaml <<END
# At the depot the feed comes from the registry too. Nothing is built there.
services:
  feed:
    image: localhost:5000/busboard-feed:2.2
    build: !reset null
END
docker compose -f compose.yaml -f compose.prod.yaml -f compose.depot.yaml --profile ops \
  config --lock-image-digests > compose.lock.yaml
cat compose.lock.yaml
```

```text
2.2: digest: sha256:f1c19494b456053c42ad3c0e51da6903eb8fe9c62af7ee2c921c948b12ee24e2 size: 2198
services:
  api:
    image: localhost:5000/busboard-api@sha256:0a0f24e8d9c9dc50c1fd5dceb3de9e58bd5f9758736cc05d3e3b11f697f9abd2
  backup:
    image: docker.io/library/postgres:19-alpine@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8
  cache:
    image: docker.io/library/redis:8.12-alpine@sha256:7c001f908c1ff6b7cb87fabf75dce17abea4de0f4a4a1e26d94a43a7c2a4ddb2
  db:
    image: docker.io/library/postgres:19-alpine@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8
  feed:
    image: localhost:5000/busboard-feed:2.2@sha256:f1c19494b456053c42ad3c0e51da6903eb8fe9c62af7ee2c921c948b12ee24e2
  migrate:
    image: docker.io/library/postgres:19-alpine@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8
  web:
    image: docker.io/nginxinc/nginx-unprivileged:1.30-alpine@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03
```

`config --lock-image-digests` reads the three files, asks the registries which digest stands behind each name today, and writes the answers as
one more Compose file. (`--profile ops` takes the backup job along.) Whoever uses this file gets these images and no others. In a real
release you write it **before** the checklist, and run the checklist with it. Then the depot gets exactly what was tested.

This machine now plays both parts. The other machine is a new folder, `/tmp/depot`. Pack its parcel:

```bash run
cd /workspace/23-ship
mkdir -p /tmp/depot/secrets /tmp/depot/backups
cp -r compose.yaml compose.prod.yaml compose.depot.yaml compose.lock.yaml tools.yaml migrations web /tmp/depot/
cat > /tmp/depot/.env <<END
COMPOSE_FILE=compose.yaml:compose.prod.yaml:compose.depot.yaml:compose.lock.yaml
COMPOSE_PROJECT_NAME=depot
END
ls -A /tmp/depot
```

```text
.env  backups  compose.depot.yaml  compose.lock.yaml  compose.prod.yaml  compose.yaml  migrations  secrets  tools.yaml  web
```

Compose reads a file with the name `.env` by itself, in the project's folder. (In chapter 5 such a file held a token. This one
holds two settings and no secret.) `COMPOSE_FILE` lists the Compose files. So at the depot a plain `docker compose up` is already the start
for production, and nobody can forget a `-f`. This file belongs on the server only: in your workshop it would turn every plain
`docker compose` into a production start. `COMPOSE_PROJECT_NAME` is needed only here, because both folders share one machine: the project
`depot` gets containers, networks and volumes of its own. (Values of your own can stand in this file too: `${REGISTRY}` in a Compose file
becomes the value of `REGISTRY` in `.env`.)

Now be the depot. It has never seen your two images, so take them off this machine, with all their names. The workshop's Busboard has to stop
for that. (Its volumes stay.)

```bash run
cd /workspace/23-ship
docker compose -f compose.yaml -f compose.prod.yaml down 2>&1 | grep -c Removed
docker rmi busboard-api:1.0.0 localhost:5000/busboard-api:1.0.0 busboard-feed:2.2 localhost:5000/busboard-feed:2.2 | grep Untagged
```

```text
9
Untagged: busboard-api:1.0.0
Untagged: localhost:5000/busboard-api:1.0.0
Untagged: localhost:5000/busboard-api@sha256:0a0f24e8d9c9dc50c1fd5dceb3de9e58bd5f9758736cc05d3e3b11f697f9abd2
Untagged: busboard-feed:2.2
Untagged: localhost:5000/busboard-feed:2.2
Untagged: localhost:5000/busboard-feed@sha256:f1c19494b456053c42ad3c0e51da6903eb8fe9c62af7ee2c921c948b12ee24e2
```

On the server the secrets come first. The database gets a new random password that exists only there. The feed's token comes from the
team's secret store; here `cp` plays that part. Then pull, and start:

```bash run
cd /tmp/depot
chmod 700 secrets
[ -f secrets/db_password.txt ] || openssl rand -hex 16 > secrets/db_password.txt
cp /workspace/23-ship/secrets/feed_token.txt secrets/
docker compose pull 2>&1 | grep -E "Pulled|rror" | sort
docker compose up -d --wait 2>&1 | grep -E "Healthy|rror" | sort -u
```

```text
 Image docker.io/library/postgres:19-alpine@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8 Pulled
 Image docker.io/library/redis:8.12-alpine@sha256:7c001f908c1ff6b7cb87fabf75dce17abea4de0f4a4a1e26d94a43a7c2a4ddb2 Pulled
 Image docker.io/nginxinc/nginx-unprivileged:1.30-alpine@sha256:f5116ed4606f3eb015dd4a8e28cb9b351476dc0ad4bc6e9f93b19cec130cdf03 Pulled
 Image localhost:5000/busboard-api@sha256:0a0f24e8d9c9dc50c1fd5dceb3de9e58bd5f9758736cc05d3e3b11f697f9abd2 Pulled
 Image localhost:5000/busboard-feed:2.2@sha256:f1c19494b456053c42ad3c0e51da6903eb8fe9c62af7ee2c921c948b12ee24e2 Pulled
 Container depot-api-1 Healthy
 Container depot-api-2 Healthy
 Container depot-cache-1 Healthy
 Container depot-db-1 Healthy
 Container depot-feed-1 Healthy
 Container depot-web-1 Healthy
```

The pull is quick here, because the layers still lie in this machine's build cache. A new server fetches them all, once. (`[ -f FILE ] ||`
makes the password only when there is none yet. A second one would lock everybody out: the database keeps the password with which it was
created, chapter 18.)

`chmod 700` closes the folder `secrets/` to every other user of the server. The files in it stay readable, and they must: the API runs as
user 10001 (chapter 17), who is not you. With `chmod 600` on the password file it would get `Permission denied`. But the closed folder does
not stop it, because Docker puts only the file into the container, not the folder.

Does it work, and what runs there?

```bash run
curl -s localhost:8080/api/deps; echo
docker inspect -f '{{.Name}} {{.Config.Image}}' depot-api-1 depot-feed-1 depot-db-1
docker inspect -f '{{json .Config.Labels}}' depot-api-1 | tr ',{}' '\n' | grep opencontainers
```

```text
{"db":"ok","cache":"ok"}
/depot-api-1 localhost:5000/busboard-api@sha256:0a0f24e8d9c9dc50c1fd5dceb3de9e58bd5f9758736cc05d3e3b11f697f9abd2
/depot-feed-1 localhost:5000/busboard-feed:2.2@sha256:f1c19494b456053c42ad3c0e51da6903eb8fe9c62af7ee2c921c948b12ee24e2
/depot-db-1 docker.io/library/postgres:19-alpine@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8
"org.opencontainers.image.revision":"1.0.0-release"
"org.opencontainers.image.source":"https://git.varunpur-citybus.example/busboard"
"org.opencontainers.image.version":"1.0.0"
```

Busboard runs in a folder that has neither `api/` nor `feed/`. Every image stands there with its digest: the API is the one that passed the
checklist, byte for byte, and each server that gets this parcel runs the same Postgres. The
database opened with a password that did not exist a minute ago, so no image can have brought it along. And the labels of this chapter's
first task have found their use: at the depot they say what runs there, and where its code is.

Close the depot, and bring the workshop back. **Check** looks at the workshop:

```bash run
cd /tmp/depot && docker compose down -v 2>&1 | grep -c Removed
cd /workspace/23-ship
docker compose build 2>&1 | grep -E "Built|rror"
docker compose -f compose.yaml -f compose.prod.yaml up -d --wait 2>&1 | grep -E "Healthy|rror" | sort -u
```

```text
11
 Image busboard-feed:2.2 Built
 Image busboard-api:1.0.0 Built
 Container busboard-api-1 Healthy
 Container busboard-api-2 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-feed-1 Healthy
 Container busboard-web-1 Healthy
```

`-v` removes the depot's volumes too. Here that is tidying up. On a real server those volumes are the data, so never type `down -v` there.
`build` found everything in its cache, and gave your two images their names back.
:::

:::step{type=concept title="On a real server: ssh, rsync and docker context"}
With a real server it is three commands for each release. They are for your own computer. The server is any Linux machine with Docker Engine
(chapter 0) that you reach with `ssh`; `deploy@depot.example` stands for your user there and its address.

**Once**, to prepare the server:

```bash
ssh deploy@depot.example
mkdir -p busboard/secrets busboard/backups && cd busboard
echo "COMPOSE_FILE=compose.yaml:compose.prod.yaml:compose.lock.yaml" > .env
chmod 700 secrets
openssl rand -hex 16 > secrets/db_password.txt
nano secrets/feed_token.txt                      # paste the token, save
docker login ghcr.io -u YOURNAME                 # paste a token that can only read (chapter 20)
exit
```

The `.env` is written there and stays there. (There is no `compose.depot.yaml` in it: in your own project, the lines for the feed stand in
`compose.prod.yaml`, next to the API's.)

**For each release**, from your project's folder:

```bash
docker compose -f compose.yaml -f compose.prod.yaml --profile ops config --lock-image-digests > compose.lock.yaml
rsync -av compose.yaml compose.prod.yaml compose.lock.yaml tools.yaml migrations web deploy@depot.example:busboard/
ssh deploy@depot.example "cd busboard && docker compose pull && docker compose run --rm migrate && docker compose up -d --wait"
```

1. The first command writes down the digests, as above. Run your checklist after it, and the other two commands only when it is green.
2. `rsync` copies only what has changed. (Without `rsync` on one of the two sides, `scp -r` takes the same list and copies everything.)
3. On the server, `pull` fetches the new images while the old containers still serve. `run --rm migrate` tries the migration by itself
   (chapter 13). If it fails, `&&` ends the line there, and the board goes on with the old version. Then `up -d` replaces the services whose
   settings have changed, and `--wait` makes the command fail when a new container does not become healthy.

Six things to know:

- **Compose does not look into the files that you mount.** Send a new `web/nginx.conf`, and for Compose nothing has changed: nginx goes on
  with the old file. We tried it: not even `nginx -s reload` helps, because `rsync` puts a new file in the place of the old one, and the
  container holds on to the old one. Say it yourself: `docker compose up -d --wait --force-recreate web`. New pages in `web/html` are there
  at once, because a whole folder is mounted.
- **The board's address** is now `http://depot.example:8080`, in plain HTTP. The public wants a real name and HTTPS. Point a domain name at
  the server, and put a reverse proxy in front of the board that gets the certificate by itself, for example Caddy. Then nobody outside
  needs port 8080 any more, and you publish it for the server alone: `127.0.0.1:8080:8080` (chapter 10).
- **The registry needs its real address.** `localhost:5000` means "this machine"; on the server it would be the server itself. There the name
  of an image begins with a registry that both can reach: `ghcr.io/yourname/busboard-api@sha256:...`.
- **Going back** means sending the old files again. Git still has them, with the old digests, and the registry has the old images. Only the
  database does not go back. So a migration should leave the database in a state that the old version can work with too: add a column, but do
  not remove one that the old version reads.
- **Who may use Docker on the server owns the server** (chapter 17). Guard the ssh key of `deploy` like the password of `root`.
- **A look at the server from your desk** needs no `ssh` session. A **context** is a name for a Docker somewhere else:

```bash
docker context create depot --docker "host=ssh://deploy@depot.example"
docker --context depot ps
docker --context depot logs busboard-api-1
```

For looking, that is handy. For `compose up` it is a trap: `./web/html` in a Compose file means a folder on the machine where Docker runs.
Docker would look for it on the server, and not on your computer. So copy the files, and start Compose there.

Many teams let a pipeline do all this: a program that runs the checklist after each change, and then the same three commands. Nothing in it
is new to you.
:::

:::step{type=concept title="What you can now do"}
Look at what you built, and what you can now do at work:

| You can | Because you have |
|---|---|
| explain what a container really is, and debug one that will not work | namespaces, cgroups, layers, the four-command routine (Part 1) |
| build small, fast, cached, tested images that stop cleanly | Dockerfiles, the cache, PID 1, configuration, multi-stage builds (Part 2) |
| run a whole system on one machine, healthy, in order, with real data stores and a fast dev loop | networks, Compose, healthchecks, migrations, Watch (Part 3) |
| run it like production | limits, restarts, logs, lock-down, secrets, scanning (Part 4) |
| ship it, to a machine that has no source code | registries, digests, Bake and platforms, replicas, backups, a release checklist, the move to the depot (Part 5) |

And the habits underneath, which outlast any tool: measure before you believe (the 10-second stop, the 1.17 GB image,
the 8-times-slower emulation); read the real output, not what a guide says it should be (Postgres 18's new path,
Docker 29's missing `IPAddress`, the init script that was skipped); and prove things by breaking them (the leak, the
crash, the restore).
:::

:::step{type=concept title="What Docker alone does not do"}
Everything Busboard does now happens on **one machine**. What happens when the depot's server dies? When Busboard
needs ten copies across three servers, placed where there is room, replaced a few at a time while the others keep serving,
and more of them at rush hour? When a container looks alive but is stuck, and someone must restart it at night?

That is **orchestration**, and the standard tool for it is **Kubernetes**. It runs the same images, with the same
health checks (as readiness and liveness probes), the same limits (as requests and limits), the same secrets (as
Secrets), the same logs, across a cluster of machines. Its updates go step by step: by default at most a quarter of the copies is
missing at any time, and when a new version never gets ready, the update stops there and the old copies keep serving. (Going back
is then a command, `kubectl rollout undo`; Kubernetes does not do it by itself.) Nothing you learned here is thrown away: every
item on the release checklist is still required there.

That is the natural next step after this course. LabBox has a course for it, **Kubernetes from zero**: a real one-node cluster in
your own machine, with the same Busboard.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why does the grader run its own copy of the release checklist instead of running your `release_check.py`?
:::
- [ ] Its copy is faster, because it leaves out the slow items
- [x] You could have changed yours
- [ ] A Python file cannot run twice at the same time
:::explain
A check that you can edit proves nothing to someone else. The same holds at work: CI runs the gate, not the developer's laptop, and the gate's definition is reviewed like code.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A teammate asks why the release uses a digest when `busboard-api:1.0.0` "is already a fixed version". What do you say?
:::
- [x] Someone can push another image under that tag
- [ ] Docker pulls an image by its digest much faster than by its tag
- [ ] A tag with three numbers stops working after some time
:::explain
A tag is a promise that anyone with push rights can break. A digest names exact bytes. Chapter 2's lesson, at release time: tags
are for people, digests are for machines that must run exactly what was tested.
:::
:::

:::step{type=recap}
You can now ship a containerised service the way a platform team expects, and explain every step:

- containers as processes with namespaces and cgroups; images as layers; debugging; volumes;
- Dockerfiles, the build cache, PID 1 and signals, configuration, multi-stage builds;
- networks, Compose, healthchecks and start order, migrations, Redis persistence, the development loop;
- limits and restarts, structured and rotated logs, lock-down, secrets, scanning and SBOMs;
- registries and digests, Bake and multi-platform images, replicas, backups proven by restores;
- a release checklist, green;
- and the release on another machine: the Compose files copied, the images pulled by digest, the secrets made there. Busboard 1.0,
  shipped.

Thank you for building it.
:::
