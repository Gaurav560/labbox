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
drwxr-xr-x    1 root     root          4096 Dec  9 05:30 .
drwxr-xr-x    1 root     root          4096 Dec  9 05:30 ..
-rw-r--r--    1 root     root            24 Dec  9 05:30 route-map.json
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

Read it bottom up: copy the token, use it, remove it. Each line is a layer. What does the layer of `rm` contain?
:::

:::step{type=concept title="Deleting is a new layer"}
Parchment was expensive, so medieval scribes scraped old writing off and wrote new text over it. In the 2000s, imaging brought the scraped text back: lost works of Archimedes, under a prayer book. A deleted file in an image is the same: hidden, not gone.

:::photo{src="/lesson-images/docker/archimedes-palimpsest.webp" alt="A page of old parchment covered in faded lines of handwriting, with fainter older writing visible underneath" credit="The Walters Museum" license="CC BY 3.0" source="https://commons.wikimedia.org/wiki/File%3AArPalimTypPage.jpg"}
A page of the Archimedes Palimpsest: the old text was scraped off and written over, and still recovered.
:::

Layers are only ever added (chapter 2). So how does a layer "delete" a file that lives in a layer below it, which it
cannot change? It adds a **whiteout**: an empty marker file named `.wh.` plus the file's name. When the layers are
stacked, the union file system sees the marker and hides the file. Unpack the leaky image and look in every layer
for the token:

```bash run
mkdir -p /tmp/leaky && docker save busboard-feed:leaky | tar -x -C /tmp/leaky
for l in /tmp/leaky/blobs/sha256/*; do tar -tf $l 2>/dev/null | grep -q feed_token && echo "in $l:" && tar -tvf $l | grep feed_token; done
```

```text
in /tmp/leaky/blobs/sha256/5f8b88e66e71d1dfbdf62e28f2fb5d699a88ac144bc64152fbf866614a68b79b:
-rw------- 0/0               0 2026-12-09 05:30 feed/.wh.feed_token.txt
in /tmp/leaky/blobs/sha256/88c5adf3fcf96e7fd20056816c997829d04526047dbaedb3ad841660a0b7499f:
-rw-r--r-- 0/0              26 2026-12-09 05:30 feed/feed_token.txt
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
Finish the job: print the token from the layer that holds it (`tar -xOf LAYER feed/feed_token.txt` prints one file
from an archive), and write it on the empty line of `18-secrets/token.txt`. Use the layer name your own loop printed.

When this lesson was written:

```text
vcb-feed-b120546777c251e3
```

Yours is different (every machine gets its own). Then tidy up: `rm -rf /tmp/leaky`.

In real life, the only fix for a leaked token is to **revoke it** at the provider and issue a new one. Deleting the
image is not enough: it may have been pulled, cached, mirrored or copied long ago.

Press **Check**.
:::

:::step{type=concept title="Secrets done right"}
Two different moments, two tools:

**At build time: a secret mount.** BuildKit can mount a secret into **one** `RUN` step, as a file at
`/run/secrets/ID`, that exists only while that step runs and is never written to a layer:

```dockerfile
RUN --mount=type=secret,id=feed_token python fetch_map.py /run/secrets/feed_token
```

The secret comes from outside the build context, given by the command that builds:
`docker build --secret id=feed_token,src=secrets/feed_token.txt`, or in Compose under `build:`.

**At run time: a secret file.** A Compose secret is a file that Compose mounts into the container at
`/run/secrets/NAME`, read by the program like any file. It is not in the environment (so `docker inspect`, crash
reports and child processes do not see it) and not in the image. Busboard's feed worker reads `/run/secrets/feed_token`.

```yaml
services:
  feed:
    build:
      context: ./feed
      secrets: [feed_token]     # for RUN --mount=type=secret,id=feed_token
    secrets: [feed_token]       # for the running container
secrets:
  feed_token:
    file: ./secrets/feed_token.txt
```

The token file lives in `18-secrets/secrets/`, outside the feed's build context (`./feed`), so not even a careless
`COPY . .` could reach it. In real projects that folder is also in `.gitignore`, and on servers the file comes from a
secret store (a vault, the cloud's secret manager), never from the repository.
:::

:::step{type=try title="Busboard's feed leaks too" file="18-secrets/feed/Dockerfile" line="6-10"}
Open `18-secrets/feed/Dockerfile`: version 2.2 of the feed worker makes exactly the old CI job's mistake (lines 8
and 9), with a copy of the token in its build folder (`feed/feed_token.txt`). Build it and count the copies of the
token inside the image:

```bash run
cd /workspace/18-secrets
docker compose build -q feed 2>&1 | tail -1
docker save busboard-feed:2.2 | grep -a -c "vcb-live-feed-3f9a71c2"
```

```text
 Image busboard-feed:2.2 Built 
1
```

One copy in the image. And at run time the worker cannot even start: nobody gave it its token.

```bash run
docker compose up -d --wait >/dev/null 2>&1; docker compose logs feed 2>&1 | tail -1
```

```text
feed-1  | feed: no GPS provider token at /run/secrets/feed_token: give the container the feed_token secret
```
:::

:::step{type=task task=no_leak title="Your turn: no copies left" file="18-secrets/compose.yaml" line="73-80"}
1. In `18-secrets/feed/Dockerfile`, replace the TODO, the `COPY feed_token.txt ...` line and the `RUN ... && rm ...`
   line with the single `RUN --mount=type=secret,...` line above.
2. Delete `18-secrets/feed/feed_token.txt`.
3. In `18-secrets/compose.yaml`, give `feed` the secret twice, as shown above (its `build:` becomes the long form with
   `context` and `secrets`), and replace the TODO near the end with the top-level `secrets:` key.

Build and look:

```bash run
cd /workspace/18-secrets
docker compose build feed 2>&1 | grep -E "fetch_map|secret" | head -3
docker save busboard-feed:2.2 | grep -a -c "vcb-live-feed-3f9a71c2"
docker history --no-trunc --format "{{.CreatedBy}}" busboard-feed:2.2 | grep fetch_map
```

```text
#10 [stage-0 5/6] COPY feed.py routes.json fetch_map.py ./
#11 [stage-0 6/6] RUN --mount=type=secret,id=feed_token python fetch_map.py /run/secrets/feed_token
#11 0.253 fetch_map: route map for 6 routes downloaded
0
RUN /bin/sh -c python fetch_map.py /run/secrets/feed_token # buildkit
COPY feed.py routes.json fetch_map.py ./ # buildkit
```

The step used the token (the route map downloaded), and the image holds **0** copies; the history records only the
command, not the secret. Now run it:

```bash run
docker compose up -d --wait >/dev/null 2>&1
docker compose exec feed ls -la /run/secrets/
docker compose exec feed sh -c "env | grep -ci token"
docker compose logs feed 2>&1 | tail -1
```

```text
total 12
drwxr-xr-x 2 root root 4096 Dec  9 05:32 .
drwxr-xr-x 1 root root 4096 Dec  9 05:32 ..
-rw-rw-r-- 1 1000 1000   23 Dec  9 05:30 feed_token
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

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Why is a token in an environment variable (`environment: FEED_TOKEN: ...`) worse than a secret file?
:::
- [ ] Environment variables are slower
- [x] It shows in `docker inspect`, is inherited by every child process, and often ends up in crash reports and logs that print the environment
- [ ] Programs cannot read environment variables
:::explain
It is still far better than baking it into an image, and many platforms pass secrets that way. A file at
`/run/secrets/` is the safer habit, and the one Kubernetes and Docker Swarm use too.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
A token was baked into an image that has been in your registry for a year. You rebuild the image without it and delete
the old one. Are you safe?
:::
- [ ] Yes: the old image is gone
- [x] No: it may have been pulled, cached or copied anywhere in that year; revoke the token and issue a new one
- [ ] Only if nobody ran it
:::explain
A secret that has left your control is not a secret. Rotate it. Then make the leak impossible next time with secret
mounts, and catch it with a scanner (chapter 19 scans images; secret scanners look for tokens in layers and in Git).
:::
:::

:::step{type=deep-dive title="Go deeper: SSH mounts, env secrets and Swarm"}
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
- prove an image holds no copy of a secret, and know that a leaked secret must be revoked.

Next, chapter 19: scanning and the supply chain. What known vulnerabilities are inside Busboard's image, where they
come from, and how one line removes most of them.
:::
