:::step{type=story title="The image that changed overnight"}
On 28 August 2025, thousands of teams around the world found that their deployments had broken, or were about to.
Their files said `image: bitnami/postgresql:16` (a popular packaging of Postgres by a company called Bitnami), exactly
as they had for years. Nothing in their own code had changed. But Bitnami's owner had moved its versioned images to a
new repository called `bitnamilegacy`, where they would get no more updates, and the old names stopped giving teams
what they expected.

The lesson every one of those teams learned: **a name like `postgresql:16` is a promise someone else can change**.

Today you find out what an image actually is (you will open one up and read its files), what a tag is, and what a
**digest** is: the one name for an image that nobody can ever change. Busboard will pin its base image by digest, so
that what ran yesterday is exactly what runs tomorrow.

:::mission
Open `python:3.15-slim` layer by layer, find the layer that holds Python itself, and pin the image to the exact bytes
you have.
:::
:::

:::step{type=predict title="Guess first"}
:::question
`docker images` says `python:3.15-slim` takes 147 MB. What do you think is inside an image?
:::
- [ ] One big compressed copy of a hard disk, like a virtual machine's
- [x] A few ordinary archives of files (tar files), stacked one on top of another, plus a small description in JSON
- [ ] A program that installs Python when the container starts
:::explain
An image is a stack of **layers**, and each layer is a plain tar archive of files: what was added, changed or removed
at one step of building the image. A small JSON file says in which order to stack them and how to run the result.
You are about to see each piece with ordinary tools.
:::
:::

:::step{type=try title="The history of an image"}
Every layer was made by one step of building the image. `docker history` lists those steps, newest first:

```bash run
docker pull -q python:3.15-slim
docker history python:3.15-slim
```

```text
IMAGE          CREATED       CREATED BY                                      SIZE      COMMENT
5b6d5318956d   5 hours ago   CMD ["python3"]                                 0B        buildkit.dockerfile.v0
<missing>      5 hours ago   RUN /bin/sh -c set -eux;  for src in idle3 p…   36B       buildkit.dockerfile.v0
<missing>      5 hours ago   RUN /bin/sh -c set -eux;   savedAptMark="$(a…   56.6MB    buildkit.dockerfile.v0
<missing>      5 hours ago   ENV PYTHON_SHA256=56662f9aa410e0477977b21dcd…   0B        buildkit.dockerfile.v0
<missing>      5 hours ago   ENV PYTHON_VERSION=3.15.3                       0B        buildkit.dockerfile.v0
<missing>      5 hours ago   RUN /bin/sh -c set -eux;  apt-get update;  a…   12MB      buildkit.dockerfile.v0
<missing>      5 hours ago   ENV LANG=C.UTF-8                                0B        buildkit.dockerfile.v0
<missing>      5 hours ago   ENV PATH=/usr/local/bin:/usr/local/sbin:/usr…   0B        buildkit.dockerfile.v0
<missing>      2 weeks ago   # debian.sh --arch 'amd64' out/ 'trixie' '@1…   78.8MB    debuerreotype 0.17
```

Read it from the bottom up, the order it was built:

1. **78.8 MB**: a minimal Debian Linux ("trixie", Debian 13), built two weeks ago by the Debian image's own tool.
2. **12 MB**: `apt-get` installs the few system libraries Python needs.
3. **56.6 MB**: Python 3.15.3 itself, compiled and installed (the `ENV PYTHON_VERSION=3.15.3` line above it is the
   version).
4. **36 bytes**: a few short links, such as `python` pointing to `python3`.
5. **0 bytes**: `ENV` and `CMD` lines change only the description (settings and the default command), not files, so
   they add no layer of files.

78.8 + 12 + 56.6 is about the 147 MB `docker images` reports. Your dates, sizes and ids will differ a little: the
official Python images are rebuilt often (this one was 5 hours old), which matters at the end of this chapter.

`<missing>` is not an error: those steps were built on Docker Hub's machines, so this machine has no separate image
for each step, only the finished one.
:::

:::step{type=concept title="A stack of files"}
Layers stack like the rock of a canyon wall: each one was laid down on top of the ones before it, and you see them
all at once as one cliff.

:::photo{src="/lesson-images/docker/grand-canyon-layers.webp" alt="A wide view down into the Grand Canyon, its walls made of many horizontal bands of red, brown and grey rock, with the Colorado River winding at the bottom" credit="Joseph H. Hartman" license="CC0" source="https://commons.wikimedia.org/wiki/File%3AGrand_Canyon_National_Park_%28GeoDIL_number_-_1337%29.jpg"}
The Grand Canyon from the South Rim: band after band of rock, each laid on the one below.
:::

When Docker starts a container, it stacks the image's layers with a **union file system** (on this machine,
**overlay2**, built on the kernel's OverlayFS). The container sees one ordinary tree of files: a file in a higher layer
hides the same file in lower layers, and a layer can even mark a file as deleted.

Three things follow, and they explain much of how Docker behaves:

| Because layers are... | ...this happens |
|---|---|
| **shared** | ten images built on `python:3.15-slim` store its 147 MB once on the machine, not ten times |
| **read-only** | no container can change an image; each container gets its own thin **writable layer** on top |
| **only ever added** | deleting a file in a later layer hides it but does not remove its bytes from the earlier one (chapter 18 finds a password that way) |

The writable layer is easy to see. Start a container that creates one file and deletes another, then ask Docker what
changed with `docker diff`:

```bash run
docker run --name scratchpad python:3.15-slim sh -c "echo route 21 > /tmp/note.txt; rm /etc/motd"
docker diff scratchpad
```

```text
C /tmp
A /tmp/note.txt
C /etc
D /etc/motd
```

`A` added, `C` changed (a folder whose contents changed), `D` deleted. A new container from the same image knows
nothing about it:

```bash run
docker run --rm python:3.15-slim ls /tmp /etc/motd
```

```text
/etc/motd

/tmp:
```

`/etc/motd` is back and `/tmp` is empty: the image never changed. The changes live only in that one container's
layer, which is tiny:

```bash run
docker ps -a --size --format "table {{.Names}}\t{{.Size}}" --filter name=scratchpad
docker rm scratchpad
```

```text
NAMES        SIZE
scratchpad   9B (virtual 147MB)
```

9 bytes of its own, on top of 147 MB shared with every other container from that image. This is why containers start
in a fraction of a second: nothing is copied.
:::

:::step{type=predict title="Guess first"}
:::question
`docker save` writes an image to one file you can copy anywhere. If you unpack that file, what will you find?
:::
- [ ] One file per container ever started from the image
- [x] The layers as tar files named by their sha256 hash, plus JSON files describing the image
- [ ] A Dockerfile
:::explain
The image format is an open standard (the OCI image specification): files named by the hash of their contents, and
JSON that ties them together. Look for yourself next.
:::
:::

:::step{type=try title="Open an image with tar"}
Write the image to a file and unpack it into `/tmp/py` (in this machine, not your workspace: it is 150 MB):

```bash run
docker save python:3.15-slim -o /tmp/py.tar && ls -la /tmp/py.tar
mkdir -p /tmp/py && tar -xf /tmp/py.tar -C /tmp/py && ls /tmp/py
```

```text
-rw------- 1 learner learner 152024064 Dec  9 03:15 /tmp/py.tar
blobs
index.json
manifest.json
oci-layout
repositories
```

`oci-layout` and `index.json` are the **OCI image layout**: the standard way to store images as files, the same on
every tool and registry. `manifest.json` is the short version Docker also writes. Look at it:

```bash run
cat /tmp/py/manifest.json | head -c 600; echo
```

```text
[{"Config":"blobs/sha256/5b6d5318956d28ccaa181ab83d548b221943e7a03c225247d0e6fcfb487821f1","RepoTags":["python:3.15-slim"],"Layers":["blobs/sha256/54ae9782e24f4abba5eebc5cc388f983b590abb011b69f20e0e592240bb7a698","blobs/sha256/7b3f66af9a88fb92ac318edb35d238906df94c42bba0af83588427b5211fcf7e","blobs/sha256/44e3836ee343faf181f33ece0fd596b379a502017b09dc220d6bf47ddb1feac3","blobs/sha256/a00228c18a1351f8a441da1d69fae325f0214b0ee5cdee47625eeb25f143ff4e"],"LayerSources":{"sha256:44e3836ee343faf181f33ece0fd596b379a502017b09dc220d6bf47ddb1feac3":{"mediaType":"application/vnd.oci.image.layer.v1.tar","s
```

Four layers, bottom first, each a file under `blobs/sha256/` named by the **sha256 hash of its own contents**. (Hash:
a 64-character fingerprint computed from every byte; change one byte and the hash is completely different.) Count the
files in each layer with plain `tar`:

```bash run
cd /tmp/py && for l in $(python3 -c "import json; print(' '.join(json.load(open('manifest.json'))[0]['Layers']))"); do echo "$l: $(tar -tf $l | wc -l) files"; done
```

```text
blobs/sha256/54ae9782e24f4abba5eebc5cc388f983b590abb011b69f20e0e592240bb7a698: 3269 files
blobs/sha256/7b3f66af9a88fb92ac318edb35d238906df94c42bba0af83588427b5211fcf7e: 571 files
blobs/sha256/44e3836ee343faf181f33ece0fd596b379a502017b09dc220d6bf47ddb1feac3: 2412 files
blobs/sha256/a00228c18a1351f8a441da1d69fae325f0214b0ee5cdee47625eeb25f143ff4e: 8 files
```

The same four steps as `docker history`: Debian (3269 files), the libraries (571), Python (2412) and the links. The
smallest one is readable whole:

```bash run
cd /tmp/py && tar -tf blobs/sha256/a00228c18a1351f8a441da1d69fae325f0214b0ee5cdee47625eeb25f143ff4e
```

```text
usr/
usr/local/
usr/local/bin/
usr/local/bin/idle
usr/local/bin/pip
usr/local/bin/pydoc
usr/local/bin/python
usr/local/bin/python-config
```

The short names, `python` and `pip`, are added last, as links to the versioned programs. No magic anywhere: an image
is tar files and JSON, and the whole Docker world (every registry, every tool, Kubernetes) agrees on that format.
:::

:::step{type=concept title="Tags move, digests do not"}
An image has three kinds of name, and mixing them up causes real outages:

| Name | Example | What it is | Can it change? |
|---|---|---|---|
| **tag** | `python:3.15-slim` | a label the publisher puts on an image | yes: the publisher moves it to each new build |
| **digest** | `python@sha256:41ffdbb4...` | the hash of the image's **manifest** in the registry, which lists every layer's hash | never: different bytes give a different digest |
| **image ID** | `5b6d5318956d...` | the hash of the image's **config** JSON on this machine | never, but it is not what you pull with |

Ask for the digest and the ID:

```bash run
docker image inspect -f "{{index .RepoDigests 0}}" python:3.15-slim
docker image inspect -f "{{.Id}}" python:3.15-slim
```

```text
python@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381
sha256:5b6d5318956d28ccaa181ab83d548b221943e7a03c225247d0e6fcfb487821f1
```

Yours will almost certainly be different, because `python:3.15-slim` has been rebuilt since this lesson was written
(new security fixes in Debian, a new Python patch release). That is the whole point: **the tag pointed to different
bytes on different days**, while each digest is fixed forever.

You can pull and run by digest, and every machine in the world gets exactly the same bytes:

```bash run
docker pull -q busybox@sha256:a7dbc319b1438115a207e11930dc4bb3e643dcb3ec0bdd694bb36cd8fad289ec
```

```text
docker.io/library/busybox@sha256:a7dbc319b1438115a207e11930dc4bb3e643dcb3ec0bdd694bb36cd8fad289ec
```

The usual practice is both at once: `python:3.15-slim@sha256:41ffdbb4...`. Docker uses the digest and ignores the tag;
people read the tag. When you choose to take a new build, you change the digest on purpose, test it, and ship it. That
is what the Bitnami users could not do: with only a tag, the change was made for them.
:::

:::step{type=task task=pin_digest title="Your turn: pin the base image" file="02-images-are-layers/pins.txt" line="1-3"}
Busboard's images will all be built on `python:3.15-slim`. Pin it to the exact image this machine has.

1. Make sure it is here: `docker pull python:3.15-slim`.
2. Print its digest: `docker image inspect -f "{{index .RepoDigests 0}}" python:3.15-slim`. It prints
   `python@sha256:...`.
3. On the empty line of `02-images-are-layers/pins.txt`, write `python:3.15-slim@` followed by the `sha256:...` part.

Prove the pin works: pull by it, and Docker confirms the same image.

```bash run
cd /workspace/02-images-are-layers
grep -v '^#' pins.txt
docker pull -q "$(grep -v '^#' pins.txt | head -1)"
```

The usual slips:

- **The image ID instead of the digest.** `docker image inspect -f "{{.Id}}"` also starts with `sha256:`, but it is
  the config's hash, and you cannot pull by it. Check says which one you wrote.
- **A digest from a web page.** Docker Hub's page may already show a newer build than the one on this machine. Pin
  what you have, from `docker image inspect`.

Press **Check**.
:::

:::step{type=task task=find_layer title="Your turn: which layer is Python?" file="02-images-are-layers/layer.txt" line="1-3"}
Find, with your own hands, the layer of `python:3.15-slim` that adds the Python program itself,
`/usr/local/bin/python3.15`, and write its sha256 (the long file name under `blobs/sha256/`) on the empty line of
`layer.txt`.

You have every tool you need from the steps above: `docker save`, `tar -xf` to unpack it, and `tar -tf` to list a
layer's files. A loop helps, and `grep -qx` matches a whole line exactly (quietly, only setting the exit code):

```bash run
cd /tmp/py 2>/dev/null || { mkdir -p /tmp/py && docker save python:3.15-slim | tar -x -C /tmp/py && cd /tmp/py; }
for l in blobs/sha256/*; do tar -tf $l 2>/dev/null | grep -qx "usr/local/bin/python3.15" && echo "found in $l"; done
```

When this lesson was written it printed:

```text
found in blobs/sha256/44e3836ee343faf181f33ece0fd596b379a502017b09dc220d6bf47ddb1feac3
```

Yours will have its own hash. Look inside that layer to see Python's program and its library:

```bash run
cd /tmp/py && tar -tvf blobs/sha256/44e3836ee343faf181f33ece0fd596b379a502017b09dc220d6bf47ddb1feac3 | grep -E "usr/local/bin/python3.15$|usr/local/lib/libpython"
```

```text
-rwxr-xr-x 0/0           14472 2026-12-08 22:15 usr/local/bin/python3.15
lrwxrwxrwx 0/0               0 2026-12-08 22:15 usr/local/lib/libpython3.15.so -> libpython3.15.so.1.0
-rwxr-xr-x 0/0         6051456 2026-12-08 22:15 usr/local/lib/libpython3.15.so.1.0
-rwxr-xr-x 0/0           13992 2026-12-08 22:15 usr/local/lib/libpython3.so
```

The program is only 14 KB; Python's real work is in the 6 MB library beside it. Write the hash (with or without
`sha256:` in front), then tidy up the 300 MB you made: `rm -rf /tmp/py /tmp/py.tar`.

The usual slip: **a non-layer blob.** `blobs/sha256/` also holds the small JSON files (the config and manifests).
`tar -tf` fails on those, which is why the loop sends its errors to `/dev/null`.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A Dockerfile's last step deletes a 200 MB file that an earlier step downloaded. How big is the image?
:::
- [ ] 200 MB smaller than before the download: the file is gone
- [x] Still 200 MB bigger: the earlier layer keeps the file's bytes, and the later layer only hides it
- [ ] It depends on the tag
:::explain
Layers are only ever added. To keep a big file out of an image, never put it in a layer at all (chapter 9's
multi-stage builds), and never put secrets in one (chapter 18).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which line makes sure a server runs exactly the image you tested?
:::
- [ ] `image: python:3.15-slim`
- [ ] `image: python:latest`
- [x] `image: python:3.15-slim@sha256:41ffdbb4...`
:::explain
Only the digest names fixed bytes. `latest` is just the default tag, moved by the publisher like any other tag; it
does not even mean "newest" unless the publisher keeps it so.
:::
:::

:::step{type=deep-dive title="Go deeper: compressed layers, registries and the store"}
**Two hashes per layer.** On this machine a layer is named by the hash of its uncompressed tar (its **diff ID**,
listed by `docker image inspect -f "{{json .RootFS.Layers}}"`). In a registry, the same layer is stored compressed and
named by the hash of the compressed file. The manifest lists the compressed ones; the config lists the uncompressed
ones. Both are checked on every pull, so a layer damaged or changed on the way is refused.

**The OCI standards.** Since 2015 the Open Container Initiative keeps three specifications: the image format (the
layout you unpacked; version 1.1.1 in 2025), the runtime (how to start a container from it; `runc` follows it) and
distribution (how registries serve images over HTTP). Docker Hub, GitHub's and every cloud's registry speak the same
protocol, so an image moves between them unchanged. Chapter 20 talks to a registry directly.

**Two image stores.** Docker Engine 29 keeps images in **containerd's image store** by default on new installations,
which also keeps the compressed layers and can hold images for several kinds of CPU at once. This machine uses the
older **overlay2** store, which keeps only unpacked layers. Everything in this chapter works the same in both; the
differences appear in chapters 19 and 21.

**Cleaning up.** Layers stay on the machine until no image uses them. `docker system df` shows how much space images,
containers and the build cache take, and `docker image prune` removes images nothing uses. A busy build machine can
fill its disk with old layers: cleaning up on a schedule is part of running Docker.
:::

:::step{type=recap}
You can now:

- read an image's history and explain each layer's size;
- explain layers, the union file system and the writable layer, and see a container's changes with `docker diff`;
- open an image with `docker save` and `tar`, and find what each layer contains;
- tell a tag, a digest and an image ID apart, and pin an image by digest;
- tell the Bitnami story of August 2025, and why pinning matters.

Next, chapter 3: debugging a container that will not work. Two broken copies of the board are waiting for you.
:::
