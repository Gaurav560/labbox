:::step{type=story title="How does an image reach the depot?"}
Part 5 is shipping. Busboard 1.0 is built, tested, small, locked down and scanned, on this machine. The servers that
will run it are elsewhere: the depot, the station screens. How does the image get there, and how does each server
know it has exactly the image that was tested?

The answer is a **registry**: a server that stores images and hands them out over HTTP. Docker Hub is one; you have
been pulling from it since chapter 0. Companies run their own, or use their cloud's. Today you run one on this machine,
push Busboard to it, look at what a registry really stores, and write the production Compose file that names the
image by digest.

:::mission
Run a registry, push Busboard's API with a version tag and a moving tag, read the manifest through the registry's
HTTP API, then make production use the image by digest.
:::
:::

:::step{type=concept title="Image names, in full"}
An image name has up to four parts:

```text
localhost:5000/busboard-api:1.0.0
└─registry───┘ └repository┘ └tag┘        (or @sha256:... instead of the tag)
```

| Part | When left out |
|---|---|
| registry (`localhost:5000`, `ghcr.io`, ...) | Docker Hub (`docker.io`) |
| namespace (`library/`, `yourname/`) | `library/` on Docker Hub: the official images |
| tag | `latest` |

So `python:3.15-slim` is really `docker.io/library/python:3.15-slim`. To send an image to another registry, you give
it a name that starts with that registry (`docker tag`), then `docker push` that name. Tagging copies nothing: it
adds a name to the same image.

**Tags people use for releases**:

| Tag | Moves? | Used for |
|---|---|---|
| `1.0.0` | never, by agreement | exactly that release |
| `1.0` | yes, to each 1.0.x | "the latest patch of 1.0" |
| `latest` | yes, to anything | nothing you deploy |
| `sha-3f9a71c` | never | one build of one commit, for tracing |

Only a **digest** cannot move at all (chapter 2). Tags are for people; digests are for deployments.
:::

:::step{type=try title="This machine's own registry settings"}
Docker already knows two registries here:

```bash run
docker info --format "{{json .RegistryConfig.Mirrors}}"
```

```text
["http://mirror:5000/"]
```

Every pull from Docker Hub on this machine first asks `mirror:5000`: the shared cache that LabBox runs for every
lab machine on the server. It fetches an image from Docker Hub once and serves it to everyone after. That matters
because Docker Hub limits pulls: 100 every six hours for an anonymous address, 200 for a signed-in free account. A
server full of learners, all behind one address, would hit that in minutes without the cache. Companies solve the
same problem the same way: a pull-through cache (often the same `registry` program) in front of Docker Hub.

:::diagram{name="docker-pull"}
One pull on this machine, through the shared cache.
:::
:::

:::step{type=task task=push_tags title="Your turn: your own registry" file="20-registries/push.sh" line="1-4"}
The official image `registry:3` is the open-source registry (the CNCF Distribution project) in a container. In
`20-registries/push.sh`, replace the TODO lines with:

1. start it, unless it already runs: `docker inspect registry >/dev/null 2>&1 ||` followed by a `docker run -d` named
   `registry`, `--restart unless-stopped`, publishing `5000:5000`, with a named volume `registry-data` at
   `/var/lib/registry` (where it keeps the images);
2. `docker tag busboard-api:1.0` as `localhost:5000/busboard-api:1.0.0`, and again as `localhost:5000/busboard-api:1.0`;
3. `docker push` both names.

Build the image first, then run it:

```bash run
cd /workspace/20-registries
docker compose build -q api 2>&1 | tail -1
bash push.sh 2>&1 | grep -E "Pushed|digest" | tail -5
curl -s localhost:5000/v2/_catalog; echo; curl -s localhost:5000/v2/busboard-api/tags/list; echo
```

```text
 Image busboard-api:1.0 Built 
ce71dbd9ea9e: Pushed
44e3836ee343: Pushed
54ae9782e24f: Pushed
1.0.0: digest: sha256:63bcf1e0aba77a8e4b7c48085cc1f7068097c2a7f5fdab02faab2f59f607258f size: 2204
1.0: digest: sha256:63bcf1e0aba77a8e4b7c48085cc1f7068097c2a7f5fdab02faab2f59f607258f size: 2204
{"repositories":["busboard-api"]}
{"name":"busboard-api","tags":["1.0","1.0.0"]}
```

The first push sent each layer (by its short id) and reported the **digest** of what it pushed. The second push sent
nothing new (it reports each layer as `Layer already exists`) and only added a tag: the same digest. The registry is a plain HTTP API, and you just talked to
it with `curl`: `/v2/_catalog` lists repositories, `/v2/NAME/tags/list` lists tags.

The usual slip: **pushing `busboard-api:1.0`.** Without a registry in the name, Docker pushes to Docker Hub, which
refuses (you are not signed in, and `busboard-api` is not your namespace). The registry is part of the name.

Press **Check**.
:::

:::step{type=try title="What a registry stores"}
Ask the registry what each tag points to. The answer is in a response header, `Docker-Content-Digest`:

```bash run
for t in 1.0.0 1.0; do curl -sI -H "Accept: application/vnd.docker.distribution.manifest.v2+json" localhost:5000/v2/busboard-api/manifests/$t | grep -i docker-content-digest; done
```

```text
Docker-Content-Digest: sha256:63bcf1e0aba77a8e4b7c48085cc1f7068097c2a7f5fdab02faab2f59f607258f
Docker-Content-Digest: sha256:63bcf1e0aba77a8e4b7c48085cc1f7068097c2a7f5fdab02faab2f59f607258f
```

Two tags, one digest. Now the **manifest** itself, the document that digest is the hash of:

```bash run
curl -s -H "Accept: application/vnd.docker.distribution.manifest.v2+json" localhost:5000/v2/busboard-api/manifests/1.0.0 | python3 -m json.tool | head -20
```

```text
{
    "schemaVersion": 2,
    "mediaType": "application/vnd.docker.distribution.manifest.v2+json",
    "config": {
        "mediaType": "application/vnd.docker.container.image.v1+json",
        "size": 8446,
        "digest": "sha256:61f313070108d05cdc21b1b1f9c02981e20babd7b20a573a8cbeefc38e176e62"
    },
    "layers": [
        {
            "mediaType": "application/vnd.docker.image.rootfs.diff.tar.gzip",
            "size": 31613686,
            "digest": "sha256:1a0b02e25a58fa9485c22beb0e9b8e6a39236a76b488e4499e4460bbd707f5ce"
        },
        {
            "mediaType": "application/vnd.docker.image.rootfs.diff.tar.gzip",
            "size": 4360540,
            "digest": "sha256:9043643f342ae89e7fb4ea956a9534bd4ff6cec23ff5a7d9574fb28e4dfbde31"
        },
        {
```

A registry stores **blobs**, each named by the hash of its contents (the config, and each layer compressed with
gzip: 31.6 MB for the Debian layer that is 78 MB unpacked), and **manifests** that list blobs by hash. A pull reads
the manifest, then fetches only the blobs the machine does not have, and checks each one against its hash. That is
why the same digest means the same bytes on every machine in the world, and why a damaged download is always
caught.

A library's card catalogue lets you find any book by its entry, without walking every shelf; the card says exactly where the book is. A registry's manifests do the same for layers: each entry names a blob by its hash.

:::photo{src="/lesson-images/docker/library-card-catalog.webp" alt="Rows of small wooden drawers of a library card catalogue, each with a brass handle and a label holder" credit="MarkBuckawicki" license="CC0" source="https://commons.wikimedia.org/wiki/File%3AWooden_Card_Catalog_Furniture.jpg"}
A library card catalogue: find the item by its entry, then fetch exactly that.
:::

Docker now remembers where the image lives:

```bash run
docker image inspect -f "{{json .RepoDigests}}" busboard-api:1.0
```

```text
["localhost:5000/busboard-api@sha256:63bcf1e0aba77a8e4b7c48085cc1f7068097c2a7f5fdab02faab2f59f607258f"]
```
:::

:::step{type=history title="Docker Hub and the open registry"}
Docker Hub opened with Docker 1.0 on 9 June 2014: the first public place where anyone could publish an image and
anyone could pull it. Docker also released the registry program itself as open source; it became the **Distribution**
project, now looked after by the Cloud Native Computing Foundation, and its protocol became the **OCI Distribution
Specification**, so Docker Hub, GitHub's registry, every cloud's registry and Harbor all speak the same API you just
used with `curl`. In late 2020 Docker Hub introduced pull limits for anonymous and free users, and pull-through caches
became standard in every company that builds with containers.

:::solved
**A store addressed by content.** Blobs named by their hashes, manifests that list them: simple enough to run on a
laptop, strong enough to move the world's software.
:::
:::

:::step{type=task task=prod_digests title="Your turn: production by digest" file="20-registries/compose.prod.yaml" line="1-6"}
Production must run exactly what was tested and pushed, and never build anything itself. In
`20-registries/compose.prod.yaml`, replace the TODO under `api` with two keys:

- `image:` set to `localhost:5000/busboard-api@` followed by the digest your push printed;
- `build: !reset null`: the `!reset` tag removes the `build:` that `compose.yaml` gives `api`, so Compose will never
  build on the server.

Compose merges the two files in order (chapter 14):

```bash run
cd /workspace/20-registries
docker compose -f compose.yaml -f compose.prod.yaml config --format json | python3 -c "import sys,json; a=json.load(sys.stdin)['services']['api']; print(a['image']); print('build:', a.get('build'))"
docker compose -f compose.yaml -f compose.prod.yaml up -d --wait 2>&1 | grep -E "api" | tail -2
docker inspect -f "{{.Config.Image}}" busboard-api-1
```

```text
localhost:5000/busboard-api@sha256:63bcf1e0aba77a8e4b7c48085cc1f7068097c2a7f5fdab02faab2f59f607258f
build: None
 Container busboard-api-1 Waiting 
 Container busboard-api-1 Healthy 
localhost:5000/busboard-api@sha256:63bcf1e0aba77a8e4b7c48085cc1f7068097c2a7f5fdab02faab2f59f607258f
```

The running API is the image with that digest, pulled from the registry. A real depot server would have only
`compose.yaml`, `compose.prod.yaml` and access to the registry: no source code, no builder.

The usual slip: **the image ID instead of the manifest digest.** `docker images` and `docker image inspect -f "{{.Id}}"`
show the image's config hash, which the registry does not know as a manifest. Use the digest from the push output or
from `RepoDigests`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You push `busboard-api:1.0.1` and move the `1.0` tag to it. A server whose Compose file says
`localhost:5000/busboard-api@sha256:63bcf1e0...` restarts. Which image does it run?
:::
- [ ] 1.0.1: the tag moved
- [x] The 1.0.0 image: it asked for those exact bytes, and tags do not affect a digest
- [ ] It fails: the digest is out of date
:::explain
That is the point of deploying by digest: nothing changes on a server until someone changes the file that names the
digest, reviewed and recorded like any other change.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the second push (`busboard-api:1.0`, same image) send no layers?
:::
- [ ] Docker caches pushes for an hour
- [x] The registry already has every blob of that image (named by their hashes), so only the new tag is written
- [ ] The second tag is a link on this machine only
:::explain
Content addressing again: a blob the registry already has is never sent twice, whichever image or tag refers to it. Base
image layers shared by many images are stored once.
:::
:::

:::step{type=deep-dive title="Go deeper: TLS, authentication, cleaning up and other registries"}
**Plain HTTP only on localhost.** Docker refuses plain HTTP to a registry unless it is on this machine or listed as an
"insecure registry" in `daemon.json` (this machine lists `localhost:5000` and the mirror). A real registry uses TLS,
usually behind a reverse proxy like nginx or Caddy, and authentication (`docker login`).

**Hosted registries.** GitHub Container Registry (`ghcr.io`), Amazon ECR, Google Artifact Registry, Azure ACR, GitLab's
registry, and self-hosted Harbor all speak the same API, and add access control, scanning on push and retention rules.

**Deleting.** A registry never deletes blobs just because a tag moved; old images pile up. Registries have retention
policies (keep the last 20 builds), and the open-source registry has a garbage collector (`registry
garbage-collect`) to run while it is read-only.

**Pull-through caches.** `REGISTRY_PROXY_REMOTEURL=https://registry-1.docker.io` turns `registry:3` into a cache of
Docker Hub: exactly how `mirror:5000` on this machine works.
:::

:::step{type=recap}
You can now:

- read a full image name: registry, namespace, repository, tag or digest;
- choose release tags (`1.0.0`, `1.0`, a commit tag) and know which ones move;
- run your own registry and push to it, and talk to it with `curl` (catalog, tags, manifests, digest headers);
- explain what a registry stores: blobs and manifests named by their hashes;
- deploy by digest with a production override file and `build: !reset null`;
- explain Docker Hub's pull limits and the pull-through cache this machine uses.

Next, chapter 21: Buildx and Bake. Build all of Busboard's images with one command, and an image for two kinds of
CPU.
:::
