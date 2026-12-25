:::step{type=story title="Three builds and a new screen"}
Releasing Busboard now means three builds (the API, the feed worker and the web front), each with its own folder,
tag and options (the feed needs its secret), typed in the right way every time. A release script would grow; a
release checklist would be skipped one evening.

And the city has ordered new station screens. They are small ARM computers, like the ones in phones and in many cloud
servers today, while the depot's server is an ordinary amd64 machine. An image built here, for amd64, will not run on
them. Should every release build two sets of images, with two sets of tags?

**Buildx**, Docker's build command, and **Bake**, its way of describing many builds in one file, answer both: one
command builds every image, and one tag can hold an image for each kind of CPU.

:::mission
Describe Busboard's three images in a Bake file and build them with one command, then build and push the web front
for amd64 and arm64 under one tag, and measure what emulating another CPU costs.
:::
:::

:::step{type=concept title="Bake: builds as a file"}
A Bake file (`docker-bake.hcl`) lists **targets**, each one `docker build` with all its options, plus **groups** of
targets and **variables**. Here is a complete one, for two small images: a sign that takes build arguments, and the locker of
chapter 18, which needs a secret:

```bash run
mkdir -p /tmp/bakery/sign /tmp/bakery/locker && cd /tmp/bakery
printf 'FROM busybox:1.38\nARG COLOUR=white EDITION=0\nRUN echo "a $COLOUR sign, edition $EDITION" > /sign.txt\nCMD ["cat", "/sign.txt"]\n' > sign/Dockerfile
printf 'FROM busybox:1.38\nRUN --mount=type=secret,id=door_code wc -c < /run/secrets/door_code > /length.txt\nCMD ["cat", "/length.txt"]\n' > locker/Dockerfile
echo "4471-east" > door_code.txt
cat > docker-bake.hcl <<'END'
variable "NUMBER" {
  default = "1"
}

group "default" {
  targets = ["sign", "locker"]
}

target "sign" {
  context = "./sign"
  args    = { COLOUR = "yellow", EDITION = NUMBER }
  tags    = ["sign:${NUMBER}"]
}

target "locker" {
  context = "./locker"
  secret  = ["id=door_code,src=door_code.txt"]
  tags    = ["locker:${NUMBER}"]
}
END
docker buildx bake 2>&1 | grep -E "naming to|ERROR"
docker run --rm sign:1; docker run --rm locker:1
echo "== the plan with another number:"; NUMBER=2 docker buildx bake --print --progress=quiet sign
```

```text
#9 naming to docker.io/library/locker:1 0.0s done
#11 naming to docker.io/library/sign:1 0.0s done
a yellow sign, edition 1
10
== the plan with another number:
{
  "group": {
    "default": {
      "targets": [
        "sign"
      ]
    }
  },
  "target": {
    "sign": {
      "context": "sign",
      "dockerfile": "Dockerfile",
      "args": {
        "COLOUR": "yellow",
        "EDITION": "2"
      },
      "tags": [
        "sign:2"
      ]
    }
  }
}
```

The locker prints how long its door code is: 10 characters, with the end of the line. The code itself is in no image. Now read the
file against the plan that `--print` shows:

- A **variable** stands alone as a value (`NUMBER`), or inside a string (`"sign:${NUMBER}"`).
- **`args`** are the build arguments of chapter 8, **`secret`** is the option `--secret` of chapter 18, **`tags`** is a list,
  also for one tag.
- The **group** `default` is what `docker buildx bake` builds when you name nothing.

| Command | Does |
|---|---|
| `docker buildx bake` | builds the `default` group, every target in parallel |
| `docker buildx bake api` | only `api` |
| `docker buildx bake --print` | prints the plan as JSON, builds nothing |
| `TAG=1.0.1 docker buildx bake` | a variable from the environment overrides its default |

Every target option is a `docker build` option you already know: `context`, `dockerfile`, `args` (build arguments),
`tags`, `target` (a stage), `secret`, `platforms`. Bake became generally available in February 2025, and is how Docker's own
projects build their images.

One thing surprises people: when the folder also has a `compose.yaml`, Bake reads that file first, and makes a target of every
service with a `build:`. Then it reads `docker-bake.hcl`, which has the last word. So in Busboard's folder `api` and `feed` are
targets before you have written anything, with the tags from `compose.yaml`.

Busboard's web front is an image of its own in this chapter: `21-bake/web/Dockerfile` puts the page and the nginx
configuration into `nginx-unprivileged` with two `COPY` steps, and nothing else.
:::

:::step{type=task task=bake_targets title="Your turn: one command, three images" file="21-bake/docker-bake.hcl" line="1-7"}
In `21-bake/docker-bake.hcl`, replace the TODO with a `default` group and its three targets, `api`, `feed` and `web`:

- each target is built from the folder of its name, and tagged `localhost:5000/busboard-NAME:` plus the variable `TAG`, which
  the file already has;
- `api` gets the build argument `VERSION`, with the value of `TAG`;
- `feed` gets its secret: the id is `feed_token`, the file `secrets/feed_token.txt`.

Write all three completely, as if there were no `compose.yaml`. (Check reads your file alone, as `docker buildx bake -f
docker-bake.hcl` does.) Look at the plan before you build anything:

```bash run
cd /workspace/21-bake
docker buildx bake --print --progress=quiet | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['group']); [print(n, t['context'], t['tags'], t.get('args', '')) for n,t in d['target'].items()]"
TAG=1.0.1 docker buildx bake --print --progress=quiet | grep -o "busboard-[a-z]*:1.0.1" | sort
```

```text
{'default': {'targets': ['api', 'feed', 'web']}}
api api ['localhost:5000/busboard-api:1.0.0'] {'VERSION': '1.0.0'}
feed feed ['localhost:5000/busboard-feed:1.0.0']
web web ['localhost:5000/busboard-web:1.0.0']
busboard-api:1.0.1
busboard-feed:1.0.1
busboard-web:1.0.1
```

Then build. The first time it may have to download the full Python image for the API's builder stage, and takes a minute or two:

```bash run
cd /workspace/21-bake
time docker buildx bake 2>&1 | grep -E "RUN|naming to|ERROR"
```

```text
#15 naming to localhost:5000/busboard-web:1.0.0 0.0s done
#20 [feed stage-0 4/6] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#24 [feed stage-0 6/6] RUN --mount=type=secret,id=feed_token python fetch_map.py /run/secrets/feed_token
#27 [api runtime 2/6] RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin busboard
#28 [api builder 4/4] RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
#30 [api runtime 4/6] RUN pip uninstall --yes pip && /opt/venv/bin/pip uninstall --yes pip
#32 [api builder 2/4] RUN python -m venv /opt/venv
#25 naming to localhost:5000/busboard-feed:1.0.0 0.1s done
#34 naming to localhost:5000/busboard-api:1.0.0 0.3s done

real    0m3.935s
user    0m0.152s
sys     0m0.056s
```

BuildKit builds the three at the same time, and what its cache has from earlier chapters is not built again. Here it had nearly
everything, so four seconds were enough. (The API's test stage is missing in the list: no image needs it, so BuildKit leaves it out,
as in chapter 9.)

The usual slip: **`tags = "..."`** without the brackets. Bake shows the line and stops: `Unsuitable value: list of string
required, but have string`. Tags are a list; write `["..."]` even for one tag.

Press **Check**.
:::

:::step{type=concept title="One tag, several CPUs"}
A program compiled for one kind of processor cannot run on another: an amd64 (x86-64) binary means nothing to an
ARM (arm64) chip. Python itself, and every compiled library inside an image (`pydantic-core`, `psycopg`), is such a
binary. So an image is built **for a platform**: `linux/amd64`, `linux/arm64`, and others.

Railways met the same wall. Where lines of different track widths (gauges) met, nothing could roll on: every load had to be
moved by hand from one train to the other. Here, sheep being moved from narrow-gauge to broad-gauge wagons at Terowie, South
Australia, in 1921.

:::photo{src="/lesson-images/docker/break-of-gauge-terowie.webp" alt="A black and white photograph of sheep walking over a wooden ramp from small narrow-gauge wagons to larger broad-gauge wagons, a railwayman watching" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ATrans-shipping_sheep_from_narrow_to_broad_gauge_at_Terowie%2C_1921_%28SLSA_B_48875%2C_H_Reed%29.jpg"}
Break of gauge at Terowie, 1921: the same sheep, moved by hand from one gauge to the other.
:::

You have already used images that serve several platforms under one name. `python:3.15-slim` is an **image index**
(also called a manifest list): one digest that lists one image per platform, and every machine pulls the entry that
fits it.

To build such an index yourself you need two things that this machine's default builder does not have:

1. a builder that can hold several platforms at once: the **`docker-container` driver** runs BuildKit in a container
   of its own;
2. a registry to push the result to, because an index cannot be loaded into this machine's classic image store.

Start both. The registry is the one of chapter 20; its images are in the volume, so a new container still has them:

```bash run
docker pull -q registry:3
docker rm -f registry
docker run -d --name registry --restart unless-stopped -p 5000:5000 -v registry-data:/var/lib/registry registry:3
cd /workspace/21-bake
docker buildx inspect multi || docker buildx create --name multi --driver docker-container --driver-opt network=host --buildkitd-config buildkitd.toml
```

```text
docker.io/library/registry:3
registry
96ccbd1976c373a71491f3753ed30c0771c0af3141ca098646c41691286abdb0
ERROR: no builder "multi" found
multi
```

The last line asks for a builder named `multi`. The first time there is none, Docker says so, and the command behind `||` makes
it. Its options: `--driver-opt network=host` puts the builder on this machine's network, so that `localhost:5000` means your
registry. `buildkitd.toml` tells it to pull from Docker Hub through this machine's shared cache, and to speak plain HTTP with
your registry.

Now one small image for two kinds of CPU:

```bash run
mkdir -p /tmp/plate && cd /tmp/plate
echo "Platform 3" > plate.txt
printf 'FROM busybox:1.38\nCOPY plate.txt /plate.txt\nCMD ["cat", "/plate.txt"]\n' > Dockerfile
docker buildx build --builder multi --platform linux/amd64,linux/arm64 -t localhost:5000/plate:1.0 --push . 2>&1 | grep -E "^#[0-9]+ \[linux|exporting manifest list|ERROR"
docker buildx imagetools inspect localhost:5000/plate:1.0 | grep -E "^(Name|MediaType)|Platform"
docker run --rm localhost:5000/plate:1.0
```

```text
#3 [linux/arm64 internal] load metadata for docker.io/library/busybox:1.38
#4 [linux/amd64 internal] load metadata for docker.io/library/busybox:1.38
#6 [linux/amd64 1/2] FROM docker.io/library/busybox:1.38@sha256:850f8d5ddea5167d5818f023fbbf809d9dcffc9d3c844e597e26b27b401ab7d5
#8 [linux/arm64 1/2] FROM docker.io/library/busybox:1.38@sha256:850f8d5ddea5167d5818f023fbbf809d9dcffc9d3c844e597e26b27b401ab7d5
#6 [linux/amd64 1/2] FROM docker.io/library/busybox:1.38@sha256:850f8d5ddea5167d5818f023fbbf809d9dcffc9d3c844e597e26b27b401ab7d5
#8 [linux/arm64 1/2] FROM docker.io/library/busybox:1.38@sha256:850f8d5ddea5167d5818f023fbbf809d9dcffc9d3c844e597e26b27b401ab7d5
#6 [linux/amd64 1/2] FROM docker.io/library/busybox:1.38@sha256:850f8d5ddea5167d5818f023fbbf809d9dcffc9d3c844e597e26b27b401ab7d5
#9 [linux/amd64 2/2] COPY plate.txt /plate.txt
#10 [linux/arm64 2/2] COPY plate.txt /plate.txt
#11 exporting manifest list sha256:139f08711f6be0818c50c2a74f428c82df061261884a00ca8b00e3622cf69fb6 0.0s done
Name:      localhost:5000/plate:1.0
MediaType: application/vnd.oci.image.index.v1+json
  Platform:    linux/amd64
  Platform:    linux/arm64
  Platform:    unknown/unknown
  Platform:    unknown/unknown
Unable to find image 'localhost:5000/plate:1.0' locally
1.0: Pulling from plate
0fbb91084aa0: Already exists
b90a6bd56dee: Pull complete
Digest: sha256:139f08711f6be0818c50c2a74f428c82df061261884a00ca8b00e3622cf69fb6
Status: Downloaded newer image for localhost:5000/plate:1.0
Platform 3
```

`--platform` names both, `--builder` says who builds, and `--push` sends the result to the registry instead of this machine.
Every step ran twice, once for each platform. The registry has one name with two images, `linux/amd64` and `linux/arm64`, and
`docker run` took the one that fits this machine.

The two entries `unknown/unknown` are **attestations**, one for each image: the provenance record that BuildKit attaches by
default, saying how the image was built (chapter 19's deep dive).
:::

:::step{type=task task=two_platforms title="Your turn: the web front for two CPUs" file="21-bake/platforms.sh" line="1-3"}
Write `21-bake/platforms.sh`. It makes sure that the builder `multi` exists, as above. Then it builds the web front, the folder
`web`, for amd64 and arm64, and pushes it to your registry as `localhost:5000/busboard-web:1.0`. (Check runs your script too, and
looks at what it pushed.)

Run it, and look at what arrived:

```bash run
cd /workspace/21-bake
time bash platforms.sh 2>&1 | grep -E "exporting manifest list|ERROR"
docker buildx imagetools inspect localhost:5000/busboard-web:1.0 | grep -E "^(Name|MediaType|Digest)|Platform"
```

```text
#12 exporting manifest list sha256:ba1ec6d696ca6032b833569638a76c8665003449667ca995aa96ae97d49d51e4
#12 exporting manifest list sha256:ba1ec6d696ca6032b833569638a76c8665003449667ca995aa96ae97d49d51e4 0.1s done

real    0m15.278s
user    0m0.179s
sys     0m0.100s
Name:      localhost:5000/busboard-web:1.0
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:ba1ec6d696ca6032b833569638a76c8665003449667ca995aa96ae97d49d51e4
  Platform:    linux/amd64
  Platform:    linux/arm64
  Platform:    unknown/unknown
  Platform:    unknown/unknown
```

One tag (an index, `oci.image.index`), two images: amd64 and arm64. A station screen with an ARM chip and the depot's server
can now pull the same name. The web image is only `COPY` steps on top of nginx's own arm64 image, so nothing had to run on an ARM
CPU.

The usual slips:

- **No `--builder multi`.** The default builder can only build for one platform at a time, and says so:
  `Multi-platform build is not supported for the docker driver.`
- **`--load` instead of `--push`.** This machine's image store cannot hold an index for two platforms, and the build stops at the
  end: `docker exporter does not currently support exporting manifest lists`. Push it.

Press **Check**.
:::

:::step{type=concept title="What emulation costs"}
And the API, which has `RUN` steps (creating the virtual environment, pip installing packages)? Those must run as
arm64 programs. BuildKit's own image carries **QEMU** emulators and uses them when a step needs another CPU, so it
works, even here. It is not free. These are the builder stage's two `RUN` steps, timed for each platform when this lesson was
written:

```text
== linux/amd64
    4.9 s  RUN python -m venv /opt/venv
    8.9 s  RUN --mount=type=cache,target=/root/.cache/pip
== linux/arm64
   40.9 s  RUN python -m venv /opt/venv
   62.1 s  RUN --mount=type=cache,target=/root/.cache/pip
```

**About 8 times slower** for creating the environment, and 7 for pip (which spends part of its time downloading). The seconds change
with the machine and the day; in every run for this lesson the factor stayed between 7 and 10.
Python, emulated instruction by instruction, is slow; a big build becomes very slow. Three ways out, used in real
pipelines:

| Way | How | Cost |
|---|---|---|
| keep the RUN steps platform-free | only `COPY` onto a base that exists for both (as the web image does) | nothing, when possible |
| cross-compile | compile for the other CPU on this one (Go and Rust do it well, using `TARGETARCH`) | a little Dockerfile work |
| native builders | a real arm64 machine as a second builder node (`docker buildx create --append`) | a second machine |
:::

:::step{type=history title="One image, many machines"}
**QEMU**, which BuildKit used to run arm64 steps here, was written by Fabrice Bellard and first released in 2003: an
emulator that translates one CPU's instructions into another's as the program runs.

For a long time almost every server ran amd64, and multi-platform images were a niche. Two things changed that: Amazon
launched its own ARM server processors, **Graviton**, in November 2018, cheaper for many workloads, and Apple moved
its laptops to its own ARM chips, starting with the M1 in November 2020. Overnight, developers' laptops and many
servers spoke a different language from each other. Docker had introduced Buildx in 2019, and multi-platform images
went from niche to normal.

:::solved
**One name for every machine.** An image index lets the same tag, and the same digest, serve every CPU; each machine
takes the image that fits.
:::
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A teammate builds `busboard-api` on their ARM laptop with `docker build` and pushes it, and the depot's amd64 server
fails to start it with `exec format error`. Why?
:::
- [ ] The image was damaged while it was pushed
- [x] The image is for arm64 only
- [ ] The server's Docker is older than the laptop's
:::explain
`docker build` builds for the machine it runs on, and the server needs amd64. Build for the platforms you deploy to, explicitly: `--platform linux/amd64` (or both, as an index). Many teams build
release images only in CI, on known machines, for exactly this reason.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why could the web image be built for arm64 in seconds, while the API's builder took about 8 times longer per step?
:::
- [ ] nginx is a much smaller program than Python
- [ ] The web image was in the cache already
- [x] Building it runs no programs
:::explain
The web image only copies files onto a base that already exists for arm64. `COPY` moves bytes; it does not care about the CPU.
The API runs programs during its build (Python, pip), and `RUN` needs the target's CPU, so they had to be emulated.
:::
:::

:::step{type=deep-dive title="Go deeper: Bake and Compose, CI caches, and the image store"}
**Bake from Compose.** `docker buildx bake -f compose.yaml` builds every service that has a `build:` section, so a
project can keep one source of truth. A separate Bake file is worth it when builds need options Compose does not have
(several platforms, groups for CI, inheritance between targets).

**Caches in CI.** A CI runner starts empty. `cache-from` and `cache-to` in a target (for example to the registry,
`type=registry,ref=localhost:5000/busboard-api:cache`) carry the build cache between runs.

**The containerd image store.** Docker Engine 29's default for new installations can hold image indexes and
attestations locally, so `--load` of a multi-platform build works there. This machine uses the classic store, which is
why the result went to the registry.

**Clean up builders.** `docker buildx ls` lists them; `docker buildx rm multi` removes one, with its container and cache.
:::

:::step{type=recap}
You can now:

- describe several builds in a Bake file with targets, a group and a variable, and run them with one command;
- read and check a plan with `docker buildx bake --print`;
- explain platforms, image indexes, and why a binary for one CPU cannot run on another;
- create a `docker-container` builder and push one tag for linux/amd64 and linux/arm64;
- read an index with `docker buildx imagetools inspect`, attestation included;
- explain what emulation costs (measured: about 8 times slower) and how pipelines avoid it.

Next, chapter 22: the production Compose file. Two copies of the API behind the web front, a rolling update, and a
backup that is proven by restoring it.
:::
