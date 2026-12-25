:::step{type=story title="The token in the old image"}
Busboard's feed worker now talks to a real GPS provider, and the provider wants a **token**: a password for programs.
It needs it twice: once while the image is built (to download the provider's route map), and all the time while the
worker runs (to read positions).

An old CI job at Varunpur City Bus built a feed image years ago. Its Dockerfile copied the token in, used it, and
then, carefully, deleted it. That image is still in the company's registry, and anyone with access to the registry
can pull it. Is the token safe?

Chapter 2 answered this in a sentence ("deleted files live on in lower layers"). Today you prove it by finding the
token yourself, and then give Busboard's own feed worker its token the right way: at build time without writing it
into any layer, and at run time without putting it where `docker inspect` can read it.

:::mission
Recover the "deleted" token from an old image's layers, then rebuild the feed worker with a build secret and give it
the token at run time as a Compose secret, with not one copy left in the image.
:::
:::

:::step{type=try title="An image that looks clean"}
When you opened this chapter, its setup built `busboard-feed:leaky` from the old CI job's Dockerfile (with a token of
its own, new for every machine, and the build folder thrown away). Look at it the obvious way:

```bash run
docker run --rm busboard-feed:leaky ls -la /feed
```

```text
total 12
drwxr-xr-x    1 root     root          4096 Dec 24 00:53 .
drwxr-xr-x    1 root     root          4096 Dec 24 00:53 ..
-rw-r--r--    1 root     root            24 Dec 24 00:53 route-map.json
```

No token file. And the history tells the story of its build:

```bash run
docker history --no-trunc --format "{{.CreatedBy}}" busboard-feed:leaky | head -4
```

```text
CMD ["cat" "/feed/route-map.json"]
RUN /bin/sh -c rm /feed/feed_token.txt # buildkit
RUN /bin/sh -c wc -c /feed/feed_token.txt > /feed/route-map.json # buildkit
COPY feed_token.txt /feed/feed_token.txt # buildkit
```

Read it bottom up: copy the token, use it, remove it. Each of these three lines is a layer. (`CMD`, on top, only changes the image's
description.) What does the layer of `rm` contain?
:::

:::step{type=concept title="Deleting is a new layer"}
Parchment was expensive, so medieval scribes scraped old writing off and wrote new text over it. In the 2000s, imaging
brought the scraped text back: lost works of Archimedes, under a prayer book. A deleted file in an image is the same:
hidden, not gone.

:::photo{src="/lesson-images/docker/archimedes-palimpsest.webp" alt="A page of old parchment covered in faded lines of handwriting, with fainter older writing visible underneath" credit="The Walters Museum" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File%3AArPalimTypPage.jpg"}
A page of the Archimedes Palimpsest: the old text was scraped off and written over, and still recovered.
:::

Layers are only ever added (chapter 2). So how does a layer "delete" a file that lives in a layer below it, which it
cannot change? It adds a **whiteout**: an empty marker file named `.wh.` plus the file's name. When the layers are
stacked, the union file system sees the marker and hides the file. Unpack the leaky image and look in every layer
for the token. (`docker save` writes the image as one archive. In it, every layer is an archive of its own, next to a few small
JSON files.)

The loop goes through all these files. `head -c 1` reads the first character of each: a `{` means JSON, and `continue` goes on to the
next file. What is left is a layer. `tar -tvf` lists it, and if the token's name is in the list, `echo` says in which layer:

```bash run
rm -rf /tmp/leaky && mkdir -p /tmp/leaky && docker save busboard-feed:leaky | tar -x -C /tmp/leaky
cd /tmp/leaky/blobs/sha256
for l in *; do head -c 1 $l | grep -q "{" && continue; tar -tvf $l | grep feed_token && echo "   in layer $l"; done
```

```text
-rw------- 0/0               0 2026-12-24 00:53 feed/.wh.feed_token.txt
   in layer 29628e60a5ae2937dfe222590e5972140cd84dbcb98065ecaf222ea9dbe6e9ca
-rw-r--r-- 0/0              26 2026-12-24 00:53 feed/feed_token.txt
   in layer 5d126cb1f78814f76208e54ace618bbc96ba7a7bdc64cc7678c1778705750a56
```

Two layers mention it. One holds `.wh.feed_token.txt`, the whiteout: 0 bytes, it only hides. The other holds the real
`feed_token.txt`, all 26 bytes of it. `rm` in a Dockerfile never removed anything from the image; it only hid it.

The same is true of every way a secret can end up in an image:

| How the secret got in | Where anyone with the image finds it |
|---|---|
| `COPY` of a token file, deleted later | the lower layer's tar |
| `ENV TOKEN=...` | `docker image inspect`, `docker history` |
| `ARG TOKEN` and `--build-arg TOKEN=...` | `docker history` (chapter 8) |
| `RUN echo "$TOKEN" > /some/file` | that layer's tar |
| a `.env` in the context with `COPY . .` | the layer of the copy (chapter 5) |
:::

:::step{type=task task=recover_token title="Your turn: recover the token" file="18-secrets/token.txt" line="1-2"}
Finish the job: print the token from the layer that holds it, and write it on the empty line of `18-secrets/token.txt`. Two things
help:

- `tar -xOf ARCHIVE PATH` prints one file of an archive on the screen (the letter `O` is a capital o, for "output");
- the archive is the layer whose name your own loop printed, and the path is the one `tar` listed in it.

When this lesson was written:

```text
vcb-feed-b120546777c251e3
```

Yours is different (every machine gets its own).

In real life, the only fix for a leaked token is to **revoke it** at the provider and issue a new one. Deleting the
image is not enough: it may have been pulled, cached, mirrored or copied long ago.

Press **Check**.
:::

:::step{type=concept title="Secrets done right"}
Two different moments, two tools:

**At build time: a secret mount.** BuildKit can mount a secret into **one** `RUN` step, as a file at
`/run/secrets/ID`, that exists only while that step runs and is never written to a layer. The secret comes from outside the
build context: the command that builds names the file.

**At run time: a secret file.** A Compose secret is a file that Compose mounts into the container, also at
`/run/secrets/NAME`, and the program reads it like any file. It is not in the environment (so `docker inspect`, crash
reports and child processes do not see it) and not in the image.

Here is a locker with a door code. Its image needs the code once, while it is built. The running container needs it too:

```bash run
rm -rf /tmp/locker && mkdir -p /tmp/locker/box && cd /tmp/locker
echo "4471-east" > door_code.txt
cat > box/Dockerfile <<'END'
FROM busybox:1.38
RUN --mount=type=secret,id=door_code wc -c < /run/secrets/door_code > /length.txt
CMD ["sh", "-c", "echo \"characters: $(cat /length.txt)\"; echo \"code: $(cat /run/secrets/door_code)\""]
END
cat > compose.yaml <<'END'
name: locker
services:
  box:
    build:
      context: ./box
      secrets: [door_code]
    image: locker-box:1
    secrets: [door_code]
secrets:
  door_code:
    file: ./door_code.txt
END
docker compose build 2>&1 | grep -E "RUN|Built|rror|failed|yaml|invalid"
docker compose run --rm box
echo "the same image, without Compose:"; docker run --rm locker-box:1
echo "copies of the code in the image: $(docker save locker-box:1 | grep -a -c 4471-east)"
```

```text
#6 [stage-0 2/2] RUN --mount=type=secret,id=door_code wc -c < /run/secrets/door_code > /length.txt
 Image locker-box:1 Built
[+] run 2/2
 ✔ Network locker_default                Created  0.3s
 ✔ Container locker-box-run-31153aba149a Created  0.5s
characters: 10
code: 4471-east
the same image, without Compose:
characters: 10
cat: can't open '/run/secrets/door_code': No such file or directory
code:
copies of the code in the image: 0
```

Read `compose.yaml` from the end. `secrets:` on the left margin says where the secret comes from: a file on this machine. The service
lists it twice: under `build:`, for the `RUN --mount=type=secret` step (that is why `build:` needs its long form, with `context:`),
and once more for the running container. Started without Compose, the same image has no code: it was never inside.

`docker build` alone can do the first half: `docker build --secret id=door_code,src=door_code.txt ./box`.

In real projects the secret's file is also in `.gitignore`, and on servers it comes from a secret store (a vault, the
cloud's secret manager), never from the repository.
:::

:::step{type=try title="Busboard's feed leaks too" file="18-secrets/feed/Dockerfile" line="6-10"}
Open `18-secrets/feed/Dockerfile`: version 2.2 of the feed worker makes exactly the old CI job's mistake (lines 8
and 9), with a copy of the token in its build folder (`feed/feed_token.txt`). Build it and count the copies of the
token inside the image:

```bash run
cd /workspace/18-secrets
docker compose build feed 2>&1 | grep -E "RUN python|Built|rror|failed|yaml|invalid"
docker save busboard-feed:2.2 | grep -a -c "vcb-live-feed-3f9a71c2"
```

```text
#12 [stage-0 7/7] RUN python fetch_map.py /tmp/feed_token.txt && rm /tmp/feed_token.txt
 Image busboard-feed:2.2 Built
1
```

One copy in the image. And at run time the worker cannot even start: nobody gave it its token. (The first start of this chapter's
Busboard builds the API too, so it takes a minute or two.)

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
cd /workspace/18-secrets
docker compose up -d --wait 2>&1 | grep -E "Image|Healthy|rror|failed|yaml|invalid"
docker compose logs feed 2>&1 | tail -1
```

```text
 Container busboard-cache-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-db-1 Healthy
 Container busboard-cache-1 Healthy
 Container busboard-web-1 Healthy
 Container busboard-api-1 Healthy
 Container busboard-feed-1 Healthy
feed-1  | feed: no GPS provider token at /run/secrets/feed_token: give the container the feed_token secret
```

If this machine has never built `busboard-api:1.0-rc1`, you see a few lines more, and one of them looks alarming:

```text
 Image busboard-api:1.0-rc1 pull access denied for busboard-api, repository does not exist or may require 'docker login': denied: requested access to the resource is denied
```

Nothing is wrong with your login. When an image is missing here, Compose first asks a registry for it. Nobody has published this
one, so the registry refuses, and Compose builds it from `./api`: the next lines say `Building` and `Built`. (With `--build` Compose
does not ask.)

Compose calls `feed` Healthy all the same. The service has no health check (chapter 12), so for Compose it is enough that its
container started. Its log tells the truth: it stops at once, and is started again and again.
:::

:::step{type=task task=no_leak title="Your turn: no copies left" file="18-secrets/compose.yaml" line="74-81"}
The feed's token is called `feed_token`. Its file is `18-secrets/secrets/feed_token.txt`, outside the feed's build folder. Three
things must become true:

1. **The build uses the token without keeping it.** In `18-secrets/feed/Dockerfile`, `fetch_map.py` still runs, and gets the path of a
   secret instead of a copied file. Nothing copies the token, and nothing has to be deleted.
2. **No copy lies around in the build folder.** `18-secrets/feed/feed_token.txt` is gone.
3. **The service gets the token twice.** In `18-secrets/compose.yaml`, `feed` has the secret for its build and for its running
   container, and the file says once where it comes from. The locker shows all the places.

Delete the TODOs. Build and look:

```bash run
cd /workspace/18-secrets
docker compose build feed 2>&1 | grep -E "RUN|fetch_map:|Built|rror|failed|yaml|invalid"
docker save busboard-feed:2.2 | grep -a -c "vcb-live-feed-3f9a71c2"
docker history --no-trunc --format "{{.CreatedBy}}" busboard-feed:2.2 | grep fetch_map
```

```text
#9 [stage-0 4/6] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#11 [stage-0 6/6] RUN --mount=type=secret,id=feed_token python fetch_map.py /run/secrets/feed_token
#11 2.934 fetch_map: route map for 6 routes downloaded
 Image busboard-feed:2.2 Built
0
RUN /bin/sh -c python fetch_map.py /run/secrets/feed_token # buildkit
COPY feed.py routes.json fetch_map.py ./ # buildkit
```

The step used the token (the route map downloaded), and the image holds **0** copies; the history records only the
command, not the secret. Now run it:

```bash run
cd /workspace/18-secrets
docker compose up -d --wait 2>&1 | grep -E "Started|rror|failed|yaml|invalid"
docker compose exec feed ls -la /run/secrets/
docker compose exec feed sh -c "env | grep -ci token"
docker compose logs feed 2>&1 | tail -1
```

```text
 Container busboard-feed-1 Started
 Container busboard-migrate-1 Started
total 12
drwxr-xr-x 2 root root 4096 Dec 24 00:55 .
drwxr-xr-x 1 root root 4096 Dec 24 00:55 ..
-rw-rw-r-- 1 1000 1000   23 Dec 23 20:03 feed_token
0
feed-1  | round 1: 40 buses, arrivals published
```

The token is a file at `/run/secrets/feed_token` (mounted from your `secrets/` folder, which is why its owner is
1000, you), not one environment variable mentions it, and the worker is publishing again. Check searches every byte
of `busboard-feed:2.2` for the token.

The usual slip: **the secret under `build:` only.** The image builds, but the container has no
`/run/secrets/feed_token` and stops with the message above. Build secrets and run secrets are separate on purpose.

Press **Check**.
:::

:::step{type=try title="The database has a password too" file="18-secrets/compose.yaml" line="23-24"}
The feed's token is safe. But a second secret stands in the same file, and has stood there since chapter 11: the password of the
database. Ask Docker what it knows about the two containers that get it:

```bash run
for c in busboard-db-1 busboard-migrate-1; do docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" $c | grep PASSWORD; done
```

```text
POSTGRES_PASSWORD=busboard
PGPASSWORD=busboard
```

Here this does little harm: the database answers only on Busboard's own network, and `busboard` is the password of a course. On a real
server the real password would stand in every output of `docker inspect`, and such outputs end up in tickets and chats.

The official Postgres image knows a second way. Put `_FILE` behind the variable's name, and give it the path of a file that holds the
password. (The official images of MySQL, MariaDB and MongoDB do it the same way.) The file is ready:
`18-secrets/secrets/db_password.txt`. In `compose.yaml`, change the environment of `db`, and give `db` the secret:

```yaml
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets: [db_password]
```

Then say at the end of the file where the secret comes from, below your `feed_token`:

```yaml
  db_password:
    file: ./secrets/db_password.txt
```

Save the file, apply it, and ask Docker again:

```bash run
cd /workspace/18-secrets
docker compose up -d --wait 2>&1 | grep -E "db-1 (Recreated|Healthy)|rror|failed|yaml|invalid"
docker inspect -f "{{range .Config.Env}}{{println .}}{{end}}" busboard-db-1 | grep PASSWORD
docker compose exec db psql -U postgres -tAc "SELECT count(*) FROM stops"
```

```text
 Container busboard-db-1 Recreated
 Container busboard-db-1 Healthy
 Container busboard-db-1 Healthy
POSTGRES_PASSWORD_FILE=/run/secrets/db_password
6
```

Now Docker knows where the password lies, and not what it is. Do not keep both variables. With `POSTGRES_PASSWORD` still there, the
container stops, and `docker compose logs db` says why:

```text
db-1  | error: both POSTGRES_PASSWORD and POSTGRES_PASSWORD_FILE are set (but are exclusive)
```

Two more programs know the password:

- **`migrate`** gets it as `PGPASSWORD`. `psql` has no `_FILE` variable, so the job's own shell has to read the file, in front of the
  loop: `export PGPASSWORD=$$(cat /run/secrets/db_password)`.
- **The API** has it in its code, as a default (`api/app/main.py`, line 40). Such a default is handy for a database on your own
  laptop. On a server the API has to read the file instead.

You need not change these two. From chapter 19 on, Busboard's files do both.

One thing to know before you change a real password: the image uses it **only when it creates the database**, on an empty volume,
like the init scripts of chapter 13. A database that exists already keeps the old one until you change it in Postgres itself
(`ALTER USER postgres PASSWORD '...'`), and then in the file.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is a token in an environment variable (`environment: FEED_TOKEN: ...`) worse than a secret file?
:::
- [ ] Compose writes it into a layer of the image when it starts
- [x] It is seen in many more places
- [ ] It can hold only short values, and tokens are often long
:::explain
An environment variable shows in `docker inspect`, every child process inherits it, and it often ends up in crash reports and in
logs that print the environment. It is still far better than baking it into an image, and many platforms pass secrets that way. A file at
`/run/secrets/` is the safer habit, and the one Kubernetes and Docker Swarm use too.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A token was baked into an image that has been in your registry for a year. You rebuild the image without it and delete
the old one. Are you safe?
:::
- [ ] Yes, because the token was only ever in that one image
- [ ] Yes, if the registry shows that nobody started the image
- [x] No, the token must be revoked
:::explain
The image may have been pulled, cached or copied anywhere in that year. A secret that has left your control is not a secret.
Revoke it, and issue a new one. Then make the leak impossible next time with secret
mounts, and catch it with a scanner (chapter 19 scans images; secret scanners look for tokens in layers and in Git).
:::
:::

:::step{type=deep-dive title="Go deeper: a new token, SSH mounts, env secrets and Swarm"}
**A new token, and the cache.** BuildKit does not look into a secret when it decides whether a step has changed. Put a new token into the
file, and `docker compose build feed` still says `CACHED` for the step that uses it: the image keeps what the old token fetched. Tell it
to run every step again: `docker compose build --no-cache feed`. For the same reason, a build that you have forgotten to give the secret can
look fine for weeks. It fails on the first machine that has no cache: `no feed token: the provider refuses to send the route map`.

**SSH agent forwarding.** For a build that clones a private Git repository, `RUN --mount=type=ssh git clone ...` with
`docker build --ssh default` lends the build your SSH agent for that one step; no key file is ever copied.

**A secret as a variable, for one step.** `RUN --mount=type=secret,id=feed_token,env=FEED_TOKEN some-tool` exposes the
secret as an environment variable to that command only, for tools that cannot read a file.

**Docker Swarm and Kubernetes.** Swarm's secrets are stored encrypted in the cluster and mounted into containers on a
memory-backed file system. Kubernetes Secrets are mounted as files or variables, and are only base64-encoded unless the
cluster encrypts them at rest. On a single machine, Compose simply mounts the file you name, as you saw.

**Secret scanners.** Tools such as gitleaks and trufflehog search Git history, and image scanners (chapter 19) can
search image layers, for strings that look like tokens and keys. Run them in CI: they catch the mistake before the
image or commit is shared.
:::

:::step{type=recap}
You can now:

- explain whiteout files, and why `rm` in a Dockerfile never removes anything from an image;
- recover a "deleted" file from an image's layers with `docker save` and `tar`;
- list the ways secrets leak into images: `COPY`, `ENV`, `ARG`, `RUN`, a careless context;
- use a secret at build time with `RUN --mount=type=secret` and at run time with Compose `secrets:`;
- give a database its password from a file, with `POSTGRES_PASSWORD_FILE`;
- prove an image holds no copy of a secret, and know that a leaked secret must be revoked.

Next, chapter 19: scanning and the supply chain. What known vulnerabilities are inside Busboard's image, where they
come from, and how one line removes most of them.
:::
