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

A registry is a program like any other, and it runs in a container. The official image `registry:3` holds the open-source
registry (the CNCF Distribution project); inside the container it listens on port 5000. Start a small one named `shelf`, on
port 5001 of this machine, and put an image on it:

```bash run
docker pull -q registry:3; docker pull -q busybox:1.38
docker rm -f shelf
docker run -d --name shelf -p 5001:5000 registry:3
curl -s --retry 5 --retry-all-errors localhost:5001/v2/; echo
docker tag busybox:1.38 localhost:5001/tools/sand:2.1.0
docker push localhost:5001/tools/sand:2.1.0
curl -s localhost:5001/v2/_catalog; echo
```

```text
docker.io/library/registry:3
docker.io/library/busybox:1.38
ec5cecda446038415259bcc4eca674b34262b36da9f8132bb2519995ed4ce78a
{}
The push refers to repository [localhost:5001/tools/sand]
4dd7911f7abf: Pushed
2.1.0: digest: sha256:218cca3b6f98673d72077ebdb3464c950eab5a95df6bba4d26ffd10658602b59 size: 527
{"repositories":["tools/sand"]}
```

Line by line:

- `curl` waits until the registry answers. (`/v2/` is the address every registry has; `{}` means "I am here".) Without this
  line, a push right after the start can come too early.
- `docker tag` gives the image a second name. `localhost:5001` says **where** it goes, `tools/sand` **what** it is, `2.1.0`
  **which** one.
- `docker push` sends the layer, and prints the **digest** of what it has pushed. Keep an eye on that line: production will
  need it.
- `/v2/_catalog` lists what the registry holds. A registry is a plain HTTP server, so you can talk to it with `curl`.
:::

:::step{type=task task=push_tags title="Your turn: your own registry" file="20-registries/push.sh" line="1-4"}
Write `20-registries/push.sh`. After it has run, two things are true:

1. **A registry runs on this machine**: a container named `registry`, made from `registry:3`, with its port 5000 published as
   5000. It keeps its images in a named volume `registry-data` (inside the container they are in `/var/lib/registry`), and it
   comes back by itself after a restart of the machine (chapter 15).
2. **Busboard's API is in it under two tags**: the image `busboard-api:1.0` as `localhost:5000/busboard-api:1.0.0` (exactly this
   release) and as `localhost:5000/busboard-api:1.0` (the newest 1.0.x).

The script has to work every time you run it. So it begins like the scripts of chapter 0 and chapter 10: it removes an old
`registry` container first. The images are safe in the volume. (Check runs your script too, and looks at what it made.)

Build Busboard's two images first (the first build takes a minute or two), then run your script. Only the API goes into the registry;
the feed's image is for later, when Busboard starts:

```bash run
cd /workspace/20-registries
docker compose build 2>&1 | grep -E "Image|rror|failed|yaml|invalid"
bash push.sh 2>&1 | grep -E "Pushed|exists|digest|rror|denied|invalid|unknown|requires"
curl -s localhost:5000/v2/_catalog; echo; curl -s localhost:5000/v2/busboard-api/tags/list; echo
```

```text
 Image busboard-api:1.0 Building
 Image busboard-feed:2.2 Building
 Image busboard-api:1.0 Built
 Image busboard-feed:2.2 Built
7a815793bf5f: Pushed
d6e503a4aa6f: Pushed
41ea0da245d9: Pushed
649bb871f7ab: Pushed
298216bf50fe: Pushed
eb72f696257e: Pushed
e4eef4c80026: Pushed
c72472cd28a7: Pushed
5b1103265679: Pushed
1.0.0: digest: sha256:60c2152aa739ed508107637e41567eb0d93ecd5374686e3d4ea3576f838944cf size: 2204
649bb871f7ab: Layer already exists
41ea0da245d9: Layer already exists
d6e503a4aa6f: Layer already exists
7a815793bf5f: Layer already exists
c72472cd28a7: Layer already exists
eb72f696257e: Layer already exists
e4eef4c80026: Layer already exists
298216bf50fe: Layer already exists
5b1103265679: Layer already exists
1.0: digest: sha256:60c2152aa739ed508107637e41567eb0d93ecd5374686e3d4ea3576f838944cf size: 2204
{"repositories":["busboard-api"]}

{"name":"busboard-api","tags":["1.0","1.0.0"]}
```

The first push sent each layer (by its short id) and reported the **digest** of what it pushed. The second push sent nothing new:
`Layer already exists`, one line per layer. It only added a tag, with the same digest. `/v2/_catalog` lists the registry's
repositories, `/v2/NAME/tags/list` the tags of one.

The usual slip: **pushing `busboard-api:1.0`.** Without a registry in the name, Docker pushes to Docker Hub, which refuses:
`denied: requested access to the resource is denied`. You are not signed in, and `library/busboard-api` is not yours. The
registry is part of the name.

Press **Check**.
:::

:::step{type=try title="What a registry stores"}
Ask the registry what each tag points to. The answer is in a response header, `Docker-Content-Digest`:

```bash run
for t in 1.0.0 1.0; do curl -sI -H "Accept: application/vnd.docker.distribution.manifest.v2+json" localhost:5000/v2/busboard-api/manifests/$t | grep -i docker-content-digest; done
```

```text
Docker-Content-Digest: sha256:60c2152aa739ed508107637e41567eb0d93ecd5374686e3d4ea3576f838944cf
Docker-Content-Digest: sha256:60c2152aa739ed508107637e41567eb0d93ecd5374686e3d4ea3576f838944cf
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
        "size": 8426,
        "digest": "sha256:4d62567716bdacb4a916f4f222769d979062bdb5d6c4807500be66b745645984"
    },
    "layers": [
        {
            "mediaType": "application/vnd.docker.image.rootfs.diff.tar.gzip",
            "size": 31705523,
            "digest": "sha256:1007131c4daec1f4ec4c071c1cd5adf2114b75d4b61e1011849bbe7fb5874def"
        },
        {
            "mediaType": "application/vnd.docker.image.rootfs.diff.tar.gzip",
            "size": 1273020,
            "digest": "sha256:eb6c79be2d25912bf30b251b3383c7efcbe8276cde3f8df7f44fbe515bdd9728"
        },
        {
```

A registry stores **blobs**, each named by the hash of its contents (the config, and each layer compressed with
gzip: 31.7 MB for the Debian layer that is 79 MB unpacked), and **manifests** that list blobs by hash. A pull reads
the manifest, then fetches only the blobs the machine does not have, and checks each one against its hash. That is
why the same digest means the same bytes on every machine in the world, and why a damaged download is always
caught.

A library's card catalogue lets you find any book by its entry, without walking every shelf; the card says exactly where the
book is. A registry's manifests do the same for layers: each entry names a blob by its hash.

:::photo{src="/lesson-images/docker/library-card-catalog.webp" alt="Rows of small wooden drawers of a library card catalogue, each with a brass handle and a label holder" credit="MarkBuckawicki" license="CC0" source="https://commons.wikimedia.org/wiki/File%3AWooden_Card_Catalog_Furniture.jpg"}
A library card catalogue: find the item by its entry, then fetch exactly that.
:::

Docker now remembers under which digest a registry has the image:

```bash run
docker image inspect -f '{{range .RepoDigests}}{{println .}}{{end}}' busboard-api:1.0
```

```text
localhost:5000/busboard-api@sha256:60c2152aa739ed508107637e41567eb0d93ecd5374686e3d4ea3576f838944cf
```
:::

:::step{type=history title="Docker Hub and the open registry"}
Docker had a public place for images from its first year, 2013: the Docker Index, where anyone could publish an image and
anyone could pull it. **Docker Hub** took its place on 9 June 2014, together with Docker 1.0, and began with more than
15,000 images. Docker also released the registry program itself as open source. Its second version, written anew in Go,
became the **Distribution** project (the `registry:3` you run here comes from it), now looked after by the Cloud Native
Computing Foundation. Its protocol became the **OCI Distribution Specification**, so Docker Hub, GitHub's registry, every
cloud's registry and Harbor all speak the same API you just used with `curl`. In late 2020 Docker Hub introduced pull limits
for anonymous and free users, and more and more companies put a pull-through cache in front of it.

:::solved
**A store addressed by content.** Blobs named by their hashes, manifests that list them: simple enough to run on a
laptop, strong enough to move the world's software.
:::
:::

:::step{type=task task=prod_digests title="Your turn: production by digest" file="20-registries/compose.prod.yaml" line="1-5"}
Production must run exactly what was tested and pushed, and never build anything itself. Here is how that looks for the image
`sand` on your small registry. `compose.yaml` is the developers' file: it builds. `compose.prod.yaml` comes on top of it
(chapter 14) and changes two keys:

```bash run
mkdir -p /tmp/sand && cd /tmp/sand
cat > compose.yaml <<'END'
name: sand
services:
  box:
    build: .
    image: sand:dev
    command: echo "sand, exactly as tested"
END
cat > compose.prod.yaml <<END
services:
  box:
    image: $(docker image inspect -f '{{range .RepoDigests}}{{println .}}{{end}}' localhost:5001/tools/sand:2.1.0 | grep 5001)
    build: !reset null
END
cat compose.prod.yaml
echo "== both files, merged:"; docker compose -f compose.yaml -f compose.prod.yaml config | head -8
echo "== run:"; docker compose -f compose.yaml -f compose.prod.yaml run --rm box
docker compose down 2>&1 | grep Removed
```

```text
services:
  box:
    image: localhost:5001/tools/sand@sha256:218cca3b6f98673d72077ebdb3464c950eab5a95df6bba4d26ffd10658602b59
    build: !reset null
== both files, merged:
name: sand
services:
  box:
    command:
      - echo
      - sand, exactly as tested
    image: localhost:5001/tools/sand@sha256:218cca3b6f98673d72077ebdb3464c950eab5a95df6bba4d26ffd10658602b59
    networks:
== run:
[+] run 2/2
 ✔ Network sand_default                Created  0.3s
 ✔ Container sand-box-run-e32d04dffb76 Created  0.2s
sand, exactly as tested
 Network sand_default Removed
```

- After the `@` stands the digest, instead of a tag. (The shell put it there; in your file you copy it from the push.)
- `!reset null` takes a key of the first file away. Without it, `build:` would still be there after the merge. This folder does
  not even have a Dockerfile: Compose can only fetch the finished image.

Now Busboard. Finish `20-registries/compose.prod.yaml`, so that with both files `api`

- runs the image that your registry has as `1.0.0`, named by its digest;
- has no `build` any more.

(The feed is still built on this machine. It takes the same step in chapter 23.) Then start Busboard the way production does:

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
cd /workspace/20-registries
docker compose -f compose.yaml -f compose.prod.yaml config --format json | python3 -c "import sys,json; a=json.load(sys.stdin)['services']['api']; print(a['image']); print('build:', a.get('build'))"
docker compose -f compose.yaml -f compose.prod.yaml up -d --wait 2>&1 | grep -E "Image|api-1 Healthy|rror|failed|yaml|invalid"
docker inspect -f "{{.Config.Image}}" busboard-api-1
```

```text
localhost:5000/busboard-api@sha256:60c2152aa739ed508107637e41567eb0d93ecd5374686e3d4ea3576f838944cf
build: None
 Container busboard-api-1 Healthy
 Container busboard-api-1 Healthy
localhost:5000/busboard-api@sha256:60c2152aa739ed508107637e41567eb0d93ecd5374686e3d4ea3576f838944cf
```

The running API is the image with that digest. (Docker still had it from the build, so it did not have to fetch it.) A real depot
server has only the Compose files, the files that they mount, and access to the registry: no source code, no builder. It fetches the
image from the registry. In chapter 23 you make that move.

The usual slip: **the image ID instead of the digest.** `docker images` shows the hash of the image's config. The registry does
not know it as a manifest, and the pull fails:
`received unexpected HTTP status: 500 Internal Server Error`. Use the digest from the push, or from `RepoDigests`.

Press **Check**.
:::

:::step{type=try title="A registry that asks for a password"}
Your registry lets everybody in. On this machine that does no harm. A real one holds your company's programs, so it asks who you are:
always before a push, and for private images before a pull too.

Put a lock on the small registry `shelf`. It needs a password file, with one line for each user: the name, a colon, and a **bcrypt hash**
of the password. (From a hash nobody gets the password back.) The usual tool for such a file is `htpasswd`, from the Apache web server.
This machine does not have it, but its Python writes the same line:

```bash run
mkdir -p /tmp/lock && cd /tmp/lock
python3 -W ignore -c "import crypt; print('depot:' + crypt.crypt('harbour-42', crypt.mksalt(crypt.METHOD_BLOWFISH)))" > htpasswd
cat htpasswd
docker rm -f shelf
docker run -d --name shelf -p 5001:5000 -v "$PWD/htpasswd":/auth/htpasswd:ro -e REGISTRY_AUTH=htpasswd \
  -e REGISTRY_AUTH_HTPASSWD_REALM=shelf -e REGISTRY_AUTH_HTPASSWD_PATH=/auth/htpasswd registry:3
curl -s --retry 5 --retry-all-errors -o /dev/null -w "without a name: %{http_code}\n" localhost:5001/v2/
docker tag busybox:1.38 localhost:5001/tools/sand:2.1.0
docker push localhost:5001/tools/sand:2.1.0
```

```text
depot:$2b$12$6ISL.PjxFo3g.XLI/0B9je6F/jzAtA9AJb9FxutZTpmB52v8LqGba
shelf
7c98d1115abd46290f165e4b500dae66650768b21b986d62448a45c6962bdf97
without a name: 401
The push refers to repository [localhost:5001/tools/sand]
4dd7911f7abf: Preparing
no basic auth credentials
```

`401` is HTTP's way to say "who are you?", and the push ends before it has sent anything. So sign in. `docker login` takes the registry
and the name, and `--password-stdin` reads the password from the input. That way it never stands on the command line of `docker`, where
other users of the machine could see it with `ps`:

```bash run
echo "harbour-42" | docker login localhost:5001 -u depot --password-stdin
docker push localhost:5001/tools/sand:2.1.0 | tail -1
docker rmi localhost:5001/tools/sand:2.1.0 | head -1
docker pull localhost:5001/tools/sand:2.1.0 | tail -1
```

```text
WARNING! Your credentials are stored unencrypted in '/home/learner/.docker/config.json'.
Configure a credential helper to remove this warning. See
https://docs.docker.com/go/credential-store/

Login Succeeded
2.1.0: digest: sha256:218cca3b6f98673d72077ebdb3464c950eab5a95df6bba4d26ffd10658602b59 size: 527
Untagged: localhost:5001/tools/sand:2.1.0
localhost:5001/tools/sand:2.1.0
```

(Leave `--password-stdin` away, and `docker login` asks for the password at a prompt.) Push and pull work now. But read the warning. Where
did your password go?

```bash run
grep -A 4 auths ~/.docker/config.json
grep -o '"auth": "[^"]*"' ~/.docker/config.json | cut -d '"' -f 4 | base64 -d; echo
```

```text
	"auths": {
		"localhost:5001": {
			"auth": "ZGVwb3Q6aGFyYm91ci00Mg=="
		}
	},
depot:harbour-42
```

It lies in your home folder. Base64 hides nothing, it only writes the text in another way: whoever can read this file has your password.
Two habits follow from that:

- **Give it a token, not your password.** Hosted registries make you **access tokens**: extra passwords for one purpose. A token may do only
  what you allow, ends on a day you choose, and can be deleted while your real password stays as it is. A server that only fetches images gets
  a token that can only read.
- **Do not leave it lying around.** Docker Desktop keeps logins in the keychain of the Mac or of Windows. On a server, sign out when the
  images are there. (A server that fetches each release by itself stays signed in: one more reason for a token that can only read.)

```bash run
docker logout localhost:5001
docker pull localhost:5001/tools/sand:2.1.0
docker rm -f shelf
```

```text
Removing login credentials for localhost:5001
Error response from daemon: Head "http://localhost:5001/v2/tools/sand/manifests/2.1.0": no basic auth credentials
shelf
```

One more thing belongs to it in real life: **HTTPS**. The name and the password travel with the requests, so a registry with a password
must have TLS. Here nothing leaves the machine.
:::

:::step{type=concept title="On your own computer: Docker Hub and GitHub"}
The commands are the same for a registry on the internet. Try them on your own computer. (Chapter 0 shows how to install Docker there.) This
machine reaches Docker Hub too, but your token would then lie on a computer that is not yours, and you have just seen how readable it is. Other
registries, such as GitHub's, it does not reach at all. For a first try any small image will do. Here it is busybox, and it goes to your
account under a new name, `box`.

**Docker Hub.** Make a free account at hub.docker.com; it has room for as many public repositories as you like, and for one private one. Then
get a token: in Docker Home, choose your picture, **Account settings**, **Personal access tokens**, **Generate new token**, with an end date and the
permission **Read & Write**. The token is shown only once. Then, with your own name instead of YOURNAME:

```bash
docker login -u YOURNAME                          # paste the token at "Password:"
docker pull busybox:1.38
docker tag busybox:1.38 YOURNAME/box:1.0.0        # no registry in the name: Docker Hub
docker push YOURNAME/box:1.0.0
```

A repository that does not exist yet is created by the push, public or private as your account's settings say. If it must be private, create
it on the website first. (`docker login` without `-u` opens your browser instead, and needs no token.)

**GitHub.** Every GitHub account has the Container registry, `ghcr.io`. It wants a **personal access token (classic)** with the scope
`write:packages`. The address `github.com/settings/tokens/new?scopes=write:packages` opens the form with exactly this scope. With the token
in the variable `CR_PAT`:

```bash
echo $CR_PAT | docker login ghcr.io -u YOURNAME --password-stdin
docker pull busybox:1.38
docker tag busybox:1.38 ghcr.io/yourname/box:1.0.0        # small letters only
docker push ghcr.io/yourname/box:1.0.0
```

The first push makes a private package. In its settings you can make it public, or say who may read it. A server gets a token of its own,
with `read:packages` only.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You push `busboard-api:1.0.1` and move the `1.0` tag to it. A server whose Compose file names the API by the digest of 1.0.0
restarts. Which image does it run?
:::
- [ ] 1.0.1, because the tag has moved to it
- [x] Still 1.0.0
- [ ] None, because the digest is out of date
:::explain
It asked for those exact bytes, and moving a tag does not change a digest. That is the point of deploying by digest: nothing
changes on a server until someone changes the file that names the digest, reviewed and recorded like any other change.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does the second push (`busboard-api:1.0`, same image) send no layers?
:::
- [x] The registry already has them all
- [ ] Docker remembers for an hour what it has pushed
- [ ] The second tag exists only on this machine
:::explain
Blobs are named by their hashes, so the registry knows what it has, and only the new tag is written. A blob is never sent
twice, whichever image or tag refers to it. Base image layers shared by many images are stored once.
:::
:::

:::step{type=deep-dive title="Go deeper: TLS, other registries, cleaning up and caches"}
**Plain HTTP only where it is allowed.** Docker speaks plain HTTP only to registries that are listed under `insecure-registries`
in its `daemon.json`. This machine lists `localhost:5000`, `localhost:5001` and the mirror. (Where there is no such list, Docker
allows it for registries on the machine itself.) A real registry uses TLS, usually behind a reverse proxy like nginx or
Caddy.

**More registries.** Amazon ECR, Google Artifact Registry, Azure ACR, GitLab's registry and self-hosted Harbor speak the same API as Docker
Hub and GitHub's, and add access control, scanning on push and retention rules.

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
- run your own registry in a container, push to it, and talk to it with `curl` (catalog, tags, manifests, digest headers);
- lock a registry with a password file, sign in with `docker login`, find where the login is kept, and sign out;
- push to Docker Hub or GitHub's registry from your own computer, with an access token instead of your password;
- explain what a registry stores: blobs and manifests named by their hashes;
- deploy by digest with a production override file and `build: !reset null`;
- explain Docker Hub's pull limits and the pull-through cache this machine uses.

Next, chapter 21: Buildx and Bake. Build all of Busboard's images with one command, and an image for two kinds of
CPU.
:::
