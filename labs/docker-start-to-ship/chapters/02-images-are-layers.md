:::step{type=story title="The image that changed overnight"}
In the summer of 2025, teams around the world learned that their deployments were about to break. Their files said
`image: bitnami/postgresql:16` (a popular packaging of Postgres by Bitnami), exactly as they had for years. Nothing in
their own code had changed. But Bitnami announced that its versioned images would leave that address. From 28 August it
published no new ones there, and `latest` became a different, hardened kind of image. As a warning, ten images at a time
could not be downloaded for a day. A month later the old names were to go for good. Ask for `bitnami/postgresql:16`
today, and Docker Hub answers "not found". A last copy, which gets no more updates, has another name:
`bitnamilegacy/postgresql:16`.

The lesson those teams learned: **a name like `postgresql:16` is a promise someone else can change**.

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
`docker images` says `python:3.15-slim` takes 123 MB. What do you think is inside an image?
:::
- [x] A few ordinary archives of files, and a small description
- [ ] One big compressed copy of a hard disk, like a virtual machine's
- [ ] A program that downloads and installs Python when the container starts
:::explain
An image is a stack of **layers**, and each layer is a plain tar archive of files: what was added, changed or removed
at one step of building the image. A small JSON file says in which order to stack them and how to run the result.
You are about to see each piece with ordinary tools.
:::
:::

:::step{type=try title="The history of an image"}
Every layer was made by one step of building the image. The steps stand in a text file, the image's **Dockerfile** (you write your
first one in chapter 5). `docker history` lists them, newest first:

```bash run
docker pull -q python:3.15-slim
docker history python:3.15-slim
```

```text
docker.io/library/python:3.15-slim
IMAGE          CREATED      CREATED BY                                      SIZE      COMMENT
b712a21e16c4   4 days ago   CMD ["python3"]                                 0B        buildkit.dockerfile.v0
<missing>      4 days ago   RUN /bin/sh -c set -eux;  for src in idle3 p…   36B       buildkit.dockerfile.v0
<missing>      4 days ago   RUN /bin/sh -c set -eux;   savedAptMark="$(a…   40.6MB    buildkit.dockerfile.v0
<missing>      4 days ago   ENV PYTHON_SHA256=56662f9aa410e0477977b21dcd…   0B        buildkit.dockerfile.v0
<missing>      4 days ago   ENV PYTHON_VERSION=3.15.3                       0B        buildkit.dockerfile.v0
<missing>      4 days ago   RUN /bin/sh -c set -eux;  apt-get update;  a…   3.67MB    buildkit.dockerfile.v0
<missing>      4 days ago   ENV LANG=C.UTF-8                                0B        buildkit.dockerfile.v0
<missing>      4 days ago   ENV PATH=/usr/local/bin:/usr/local/sbin:/usr…   0B        buildkit.dockerfile.v0
<missing>      5 days ago   # debian.sh --arch 'amd64' out/ 'trixie' '@1…   79.1MB    debuerreotype 0.18
```

Read it from the bottom up, the order it was built:

1. **79.1 MB**: a minimal Debian Linux ("trixie", Debian 13), built five days ago by the Debian image's own tool.
2. **3.67 MB**: `apt-get` installs the few system libraries Python needs.
3. **40.6 MB**: Python 3.15.3 itself, compiled and installed (the `ENV PYTHON_VERSION=3.15.3` line above it is the
   version).
4. **36 bytes**: a few short links, such as `python` pointing to `python3`.
5. **0 bytes**: `ENV` and `CMD` lines change only the description (settings and the default command), not files, so
   they add no layer of files.

79.1 + 3.67 + 40.6 is about 123 MB, and that is the size `docker images` reports:

```bash run
docker images python
```

```text
                                                                                          i Info →   U  In Use
IMAGE              ID             DISK USAGE   CONTENT SIZE   EXTRA
python:3.15-slim   b712a21e16c4        123MB             0B
```

(`DISK USAGE` is the column to read. `CONTENT SIZE` stays 0 on this machine; the "Go deeper" step at the end says what
it is for.) Your dates, sizes and ids will differ a little: the official Python images are rebuilt often (this one was
4 days old), which matters at the end of this chapter.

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
| **shared** | ten images built on `python:3.15-slim` store its 123 MB once on the machine, not ten times |
| **read-only** | no container can change an image; each container gets its own thin **writable layer** on top |
| **only ever added** | deleting a file in a later layer hides it but does not remove its bytes from the earlier one (chapter 18 finds a password that way) |

The writable layer is easy to see. Start a container that creates one file, deletes another and adds a line to a third
(`/etc/passwd`, the list of users), then ask Docker what changed with `docker diff`:

```bash run
docker rm -f scratchpad
docker run --name scratchpad python:3.15-slim sh -c "echo route 21 > /tmp/note.txt; rm /etc/motd; echo '# route 21' >> /etc/passwd"
docker diff scratchpad
```

```text
C /etc
C /etc/passwd
D /etc/motd
C /tmp
A /tmp/note.txt
```

`A` added, `C` changed (a folder counts as changed when something in it did), `D` deleted. A new container from the same image
knows nothing about it:

```bash run
docker run --rm python:3.15-slim ls /tmp /etc/motd
```

```text
/etc/motd

/tmp:
```

`/etc/motd` is back and `/tmp` is empty: the image never changed. The changes live only in that one container's
layer:

```bash run
docker ps -a --size --format "table {{.Names}}\t{{.Size}}" --filter name=scratchpad
docker rm scratchpad
```

```text
NAMES        SIZE
scratchpad   859B (virtual 123MB)
scratchpad
```

859 bytes of its own, on top of 123 MB shared with every other container from that image. This is why containers start
in a fraction of a second: nothing is copied at the start.

But look at the 859. The note has 9 bytes and the new line 11. The other 839 are the old `/etc/passwd`, all of it. A container
cannot change a file in a layer below, so the whole file is copied up into the writable layer first, and the copy is changed. That is
called **copy-on-write**. With a small text file nobody notices. With a database file of many gigabytes the first change costs
time and disk space, one reason why a database keeps its files in a volume, outside the layers (chapter 4).
:::

:::step{type=predict title="Guess first"}
:::question
`docker save` writes an image to one file you can copy anywhere. If you unpack that file, what will you find?
:::
- [ ] One file for every container that was ever started from the image
- [ ] The Dockerfile the image was built from, and the source code
- [x] The layers as tar files, plus JSON files that describe the image
:::explain
The image format is an open standard (the OCI image specification): files named by the hash of their contents, and
JSON that ties them together. Look for yourself next.
:::
:::

:::step{type=try title="Open an image with tar"}
Write the image to a file and unpack it into `/tmp/py` (in this machine, not your workspace: it is 128 MB):

```bash run
docker save python:3.15-slim -o /tmp/py.tar && ls -la /tmp/py.tar
mkdir -p /tmp/py && tar -xf /tmp/py.tar -C /tmp/py && ls /tmp/py
```

```text
-rw------- 1 learner learner 127667712 Dec 23 21:13 /tmp/py.tar
blobs  index.json  manifest.json  oci-layout  repositories
```

`oci-layout` and `index.json` are the **OCI image layout**: the standard way to store images as files, the same on
every tool and registry. `manifest.json` is the short version Docker also writes. Look at it:

```bash run
cat /tmp/py/manifest.json | head -c 600; echo
```

```text
[{"Config":"blobs/sha256/b712a21e16c43b3be8732e3e844df97e33609db1180fc5e72e2c1272befade02","RepoTags":["python:3.15-slim"],"Layers":["blobs/sha256/5b11032656790007429937b1b817bd11c005fbae30d9dc7733e7fadbe47c8f92","blobs/sha256/eb72f696257edcf2441010cc03b07330119c7310f04b299a1bb28c5dcf31e0bb","blobs/sha256/e4eef4c800260befe027de53b2ef22cff3a8edb5690d8050f2c72cfc1032a2c2","blobs/sha256/298216bf50fe5e3e396eafd7a9605bc387d1b1b3324bfe28fa8ca185d855182c"],"LayerSources":{"sha256:298216bf50fe5e3e396eafd7a9605bc387d1b1b3324bfe28fa8ca185d855182c":{"mediaType":"application/vnd.oci.image.layer.v1.tar","s
```

Four layers, bottom first, each a file under `blobs/sha256/` named by the **sha256 hash of its own contents**. (Hash:
a 64-character fingerprint computed from every byte; change one byte and the hash is completely different.) Count what
is in each layer with plain `tar`, which lists files, folders and links:

```bash run
cd /tmp/py && for l in $(python3 -c "import json; print(' '.join(json.load(open('manifest.json'))[0]['Layers']))"); do echo "$l: $(tar -tf $l | wc -l) entries"; done
```

```text
blobs/sha256/5b11032656790007429937b1b817bd11c005fbae30d9dc7733e7fadbe47c8f92: 3274 entries
blobs/sha256/eb72f696257edcf2441010cc03b07330119c7310f04b299a1bb28c5dcf31e0bb: 546 entries
blobs/sha256/e4eef4c800260befe027de53b2ef22cff3a8edb5690d8050f2c72cfc1032a2c2: 2074 entries
blobs/sha256/298216bf50fe5e3e396eafd7a9605bc387d1b1b3324bfe28fa8ca185d855182c: 8 entries
```

The same four steps as `docker history`: Debian (3274 entries), the libraries (546), Python (2074) and the links. The last
one is small enough to read whole:

```bash run
cd /tmp/py && tar -tf $(python3 -c "import json; print(json.load(open('manifest.json'))[0]['Layers'][-1])")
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

Three folders and five links. The short names, `python` and `pip`, are added last, as links to the versioned programs. No magic anywhere: an image
is tar files and JSON, and the whole Docker world (every registry, every tool, Kubernetes) agrees on that format.

One more question you can answer with these files: **which layer brought a certain file?** Take `bash`, the shell. Ask
every layer whether its list has exactly that line:

```bash run
cd /tmp/py
for l in blobs/sha256/*; do
  if tar -tf $l 2>/dev/null | grep -qx "usr/bin/bash"; then echo "bash is in $l"; fi
done
```

```text
bash is in blobs/sha256/5b11032656790007429937b1b817bd11c005fbae30d9dc7733e7fadbe47c8f92
```

Read the loop slowly, because you will need one like it soon. For each file in `blobs/sha256`, `tar -tf` lists what is
inside, and `grep -qx` looks for a line that is **exactly** `usr/bin/bash` (`-x`: the whole line; `-q`: print nothing,
only say yes or no). On a yes, `echo` prints the name of the file. The folder also holds a few small JSON files, which
`tar` cannot read; `2>/dev/null` throws away its complaints about those. The answer is the first layer in the list
above, Debian: that is where a shell comes from.
:::

:::step{type=concept title="Tags move, digests do not"}
An image has three kinds of name, and mixing them up causes real outages:

| Name | Example | What it is | Can it change? |
|---|---|---|---|
| **tag** | `python:3.15-slim` | a label the publisher puts on an image | yes: the publisher moves it to each new build |
| **digest** | `python@sha256:0f67aa50...` | the hash of the image's **manifest**: the short JSON text with which the registry describes it | never: different bytes give a different digest |
| **image ID** | `b712a21e16c4...` | the hash of the image's **config** JSON on this machine | never, but it is not what you pull with |

The manifest names every layer by its hash. An image that exists for several kinds of CPU, like `python:3.15-slim`, has a manifest
for each, and one list of them on top; its digest is the hash of that list (you open one in chapter 21). Either way, each hash is made
from the hashes below it, so no byte of the image can change without changing the digest.

Ask for the digest and the ID of `busybox`:

```bash run
docker pull -q busybox:1.38
docker image inspect -f "{{index .RepoDigests 0}}" busybox:1.38
docker image inspect -f "{{.Id}}" busybox:1.38
```

```text
docker.io/library/busybox:1.38
busybox@sha256:850f8d5ddea5167d5818f023fbbf809d9dcffc9d3c844e597e26b27b401ab7d5
sha256:62fb3ecf4ae7be92598fb8f9baabdfe99be22799b3785ae9eb8e84969982ecc8
```

Two long hashes, and only the first one names the image everywhere: `RepoDigests` holds what the registry calls it, the
digest. Yours may already be different, because the people behind an image rebuild it whenever something inside it gets
a fix.

How often does a tag move? On 9 December 2026, `python:3.15-slim` was the image `sha256:41ffdbb4...`, 147 MB. On
24 December the same tag gave `sha256:0f67aa50...`, 123 MB, with the same Python 3.15.3 inside. Nobody at Busboard had
changed a letter. **A tag points to different bytes on different days**, while a digest always means the same bytes.

You can test that. Pull by a digest instead of a tag, and ask for the image of 9 December:

```bash run
docker pull -q python@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381
docker images --all
```

```text
docker.io/library/python@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381
                                                                                                    i Info →   U  In Use
IMAGE              ID             DISK USAGE   CONTENT SIZE   EXTRA
busybox:1.38       62fb3ecf4ae7       4.44MB             0B
python:3.15-slim   b712a21e16c4        123MB             0B
<untagged>         5b6d5318956d        147MB             0B
```

There it is again, all 147 MB of it. It is `<untagged>`, because its old tag now belongs to a newer image: the digest is
the only name it has left. (`docker images` hides images without a tag; `--all` shows them.) You do not need it any
more, so give the space back:

```bash run
docker image rm python@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381
```

```text
Untagged: python@sha256:41ffdbb4535cfbbf0217721cee1e491b961b3e72f2bd53b5504317a11f3ad381
Deleted: sha256:5b6d5318956d28ccaa181ab83d548b221943e7a03c225247d0e6fcfb487821f1
Deleted: sha256:bb335a41223e8e04148bf43ef384e1c9f7f21b9c6efb009865e4434d0226d538
Deleted: sha256:2ce64845b6d4b0255300a05bfa02ca1694ee464cc4332560ffedf7c5542177d3
Deleted: sha256:25d1843f4834b198103f00b961a1cd56bcbd4b493ec64e1300ca3eaef88d4edc
Deleted: sha256:54ae9782e24f4abba5eebc5cc388f983b590abb011b69f20e0e592240bb7a698
```

The usual practice is both names at once: `python:3.15-slim@sha256:0f67aa50...`. Docker uses the digest and ignores the tag;
people read the tag. When you choose to take a new build, you change the digest on purpose, test it, and ship it. With
only a tag, somebody else makes the change for you, on a day of their choice.

One thing a digest cannot do: keep the image there. When a publisher deletes an image, as Bitnami did, its digest finds
nothing either. Against that only a copy of your own helps, in a registry of your own. You run one in chapter 20.
:::

:::step{type=task task=pin_digest title="Your turn: pin the base image" file="02-images-are-layers/pins.txt" line="1-3"}
Busboard's images will all be built on `python:3.15-slim`. Pin it to the exact image this machine has.

On the empty line of `02-images-are-layers/pins.txt`, write one name that holds both parts: the tag, so people can read
it, and the digest, so it can never change. Ask for the digest the way you just did for `busybox`.

Then prove that the pin works. This prints your line and pulls by it; Docker answers with the name it pulled:

```bash run
cd /workspace/02-images-are-layers
grep "^python" pins.txt
docker pull -q "$(grep '^python' pins.txt)"
```

```text
python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
docker.io/library/python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
```

`invalid reference format` means that Docker cannot read the name: the line is still missing, or a part of it is.

The usual slips:

- **The image ID instead of the digest.** `docker image inspect -f "{{.Id}}"` also starts with `sha256:`, but it is
  the config's hash, and you cannot pull by it. Check says which one you wrote.
- **A digest from a web page.** Docker Hub's page may already show a newer build than the one on this machine. Pin
  what you have, from `docker image inspect`.

Press **Check**.
:::

:::step{type=task task=find_layer title="Your turn: which layer is Python?" file="02-images-are-layers/layer.txt" line="1-3"}
Find, with your own hands, the layer of `python:3.15-slim` that adds the Python program itself,
`/usr/local/bin/python3.15`. Write its sha256 (the long file name under `blobs/sha256/`) on the empty line of
`layer.txt`.

You found the layer that brings `bash` a moment ago, and this is the same question about another file. Two things to
remember: a tar lists its files without the first `/`, and the name has to match a whole line, because many files have
`python3.15` somewhere in their path. If `/tmp/py` is gone, unpack the image again:

```bash run
rm -rf /tmp/py && mkdir -p /tmp/py
docker save python:3.15-slim | tar -x -C /tmp/py && ls /tmp/py/blobs/sha256 | wc -l
```

```text
10
```

(`docker save` without `-o` writes the image to its output, and `tar -x` reads it from there: no file in between. Ten
files: the four layers and six small JSON files.)

When the hash is in `layer.txt`, let this command open the layer you found and show Python's program and its library:

```bash run
cd /tmp/py && tar -tvf blobs/sha256/$(grep -oE "[0-9a-f]{64}" /workspace/02-images-are-layers/layer.txt) | grep -E "usr/local/bin/python3.15$|usr/local/lib/libpython"
```

```text
-rwxr-xr-x 0/0           14472 2026-12-19 03:00 usr/local/bin/python3.15
lrwxrwxrwx 0/0               0 2026-12-19 03:00 usr/local/lib/libpython3.15.so -> libpython3.15.so.1.0
-rwxr-xr-x 0/0         6051456 2026-12-19 03:00 usr/local/lib/libpython3.15.so.1.0
-rwxr-xr-x 0/0           13992 2026-12-19 03:00 usr/local/lib/libpython3.so
```

The program is only 14 KB. Python's real work is in the 6 MB library beside it. Then tidy up the 250 MB you made:

```bash run
cd /workspace/02-images-are-layers && rm -rf /tmp/py /tmp/py.tar
```

The usual slip: **a file that is no layer.** `blobs/sha256/` also holds the small JSON files (the config and the
manifests), which have long names too. Check says so if you picked one of those.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A Dockerfile's last step deletes a 200 MB file that an earlier step downloaded. How big is the image?
:::
- [ ] As big as before the download: the file was deleted, so its bytes are gone
- [x] Still 200 MB bigger: the last step only hides the file
- [ ] Half as big, because Docker compresses a file that a later step deletes
:::explain
Layers are only ever added: the earlier layer keeps the file's bytes for ever. To keep a big file out of an image, never
put it in a layer at all (chapter 9's multi-stage builds), and never put secrets in one (chapter 18).
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Which line makes sure a server runs exactly the image you tested?
:::
- [x] `image: python:3.15-slim@sha256:0f67aa50...`
- [ ] `image: python:3.15-slim`
- [ ] `image: python:latest`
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
older **overlay2** store, which keeps only unpacked layers. If you try this chapter on a laptop with a new Docker 29,
you will notice two differences. In `docker images`, `CONTENT SIZE` is no longer 0: it is the size of the compressed
layers, and `DISK USAGE` counts both forms, so it is bigger than here. And the image ID **is** the digest there, so the
two `docker image inspect` commands print the same hash. More differences appear in chapters 19 and 21.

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
- tell the Bitnami story of 2025: what pinning by digest protects you from, and what it does not.

Next, chapter 3: debugging a container that will not work. Two broken copies of the board are waiting for you.
:::
