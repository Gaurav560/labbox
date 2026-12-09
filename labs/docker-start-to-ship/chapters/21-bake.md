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
targets and **variables**:

```hcl
variable "TAG" {
  default = "1.0.0"
}

group "default" {
  targets = ["api", "feed", "web"]
}

target "feed" {
  context = "./feed"
  secret  = ["id=feed_token,src=secrets/feed_token.txt"]
  tags    = ["localhost:5000/busboard-feed:${TAG}"]
}
```

| Command | Does |
|---|---|
| `docker buildx bake` | builds the `default` group, every target in parallel |
| `docker buildx bake api` | only `api` |
| `docker buildx bake --print` | prints the plan as JSON, builds nothing |
| `TAG=1.0.1 docker buildx bake` | a variable from the environment overrides its default |

Every target option is a `docker build` option you already know: `context`, `dockerfile`, `args` (build arguments),
`tags`, `target` (a stage), `secret`, `platforms`. Bake can also read targets from a Compose file. It became generally
available in February 2025, and is how Docker's own projects build their images.

This chapter's web front is an image of its own now: `21-bake/web/Dockerfile` puts the page and the nginx
configuration into `nginx-unprivileged` with two `COPY` steps, and nothing else.
:::

:::step{type=task task=bake_targets title="Your turn: one command, three images" file="21-bake/docker-bake.hcl" line="1-8"}
In `21-bake/docker-bake.hcl`, replace the TODO with the `default` group and three targets:

- `api`: context `./api`, `args = { VERSION = TAG }`, tag `localhost:5000/busboard-api:${TAG}`;
- `feed`: as above (with its secret);
- `web`: context `./web`, tag `localhost:5000/busboard-web:${TAG}`.

Check the plan before building anything:

```bash run
cd /workspace/21-bake
docker buildx bake --print 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['group']); [print(n, t['context'], t['tags']) for n,t in d['target'].items()]"
TAG=1.0.1 docker buildx bake --print 2>/dev/null | grep -o "busboard-[a-z]*:1.0.1" | sort
```

```text
{'default': {'targets': ['api', 'feed', 'web']}}
api api ['localhost:5000/busboard-api:1.0.0']
feed feed ['localhost:5000/busboard-feed:1.0.0']
web web ['localhost:5000/busboard-web:1.0.0']
busboard-api:1.0.1
busboard-feed:1.0.1
busboard-web:1.0.1
```

Then build:

```bash run
time docker buildx bake 2>&1 | grep -E "naming to|ERROR"
```

BuildKit builds the three in parallel, sharing everything it can (the API and its test stage share the builder; the
cache from earlier chapters is reused). The first time on this machine it took about a minute, most of it downloading
the full Python image for the API's builder stage.

The usual slip: **`tags = "..."`** without the brackets. Tags are a list in HCL; write `["..."]` even for one tag.

Press **Check**.
:::

:::step{type=concept title="One tag, several CPUs"}
A program compiled for one kind of processor cannot run on another: an amd64 (x86-64) binary means nothing to an
ARM (arm64) chip. Python itself, and every compiled library inside an image (`pydantic-core`, `psycopg`), is such a
binary. So an image is built **for a platform**: `linux/amd64`, `linux/arm64`, and others.

Railways met the same wall. Where lines of different track widths (gauges) met, nothing could roll on: every load had to be moved by hand from one train to the other. Here, sheep being moved from narrow-gauge to broad-gauge wagons at Terowie, South Australia, in 1921.

:::photo{src="/lesson-images/docker/break-of-gauge-terowie.webp" alt="A black and white photograph of sheep walking over a wooden ramp from small narrow-gauge wagons to larger broad-gauge wagons, a railwayman watching" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ATrans-shipping_sheep_from_narrow_to_broad_gauge_at_Terowie%2C_1921_%28SLSA_B_48875%2C_H_Reed%29.jpg"}
Break of gauge at Terowie, 1921: the same sheep, moved by hand from one gauge to the other.
:::

You have already used images that serve several platforms under one name. `python:3.15-slim` is an **image index**
(also called a manifest list): one digest that lists one image per platform, and every machine pulls the entry that
fits it. You can build the same for Busboard:

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t localhost:5000/busboard-web:1.0 --push web
```

Two requirements, which this machine's default builder does not meet:

1. a builder that can hold several platforms at once: the **`docker-container` driver** runs BuildKit in a container
   of its own;
2. a registry to push the result to (an index cannot be loaded into this machine's classic image store), which you have
   from chapter 20.

`21-bake/buildkitd.toml` configures that builder: it pulls from Docker Hub through this machine's shared cache, and
pushes to `localhost:5000` over plain HTTP. `--driver-opt network=host` puts the builder on this machine's network, so
`localhost:5000` means your registry.
:::

:::step{type=task task=two_platforms title="Your turn: the web front for two CPUs" file="21-bake/platforms.sh" line="1-4"}
In `21-bake/platforms.sh`, replace the TODO lines with:

1. create the builder once: `docker buildx inspect multi >/dev/null 2>&1 ||` followed by
   `docker buildx create --name multi --driver docker-container --driver-opt network=host --buildkitd-config buildkitd.toml`;
2. `docker buildx build --builder multi --platform linux/amd64,linux/arm64 -t localhost:5000/busboard-web:1.0 --push web`.

Make sure the registry from chapter 20 is running (`docker start registry` if not; or start it as in chapter 20), then
run it and look at what arrived:

```bash run
cd /workspace/21-bake
bash platforms.sh 2>&1 | grep -E "ERROR|exporting manifest list" | tail -2
docker buildx imagetools inspect localhost:5000/busboard-web:1.0 2>&1 | head -14
```

```text
#12 exporting manifest list sha256:284b9ac19acdf0d0438a0b7311b2dbf3c41aa855fd8ae0527f2f4bdd1d4b1c79 done
Name:      localhost:5000/busboard-web:1.0
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:284b9ac19acdf0d0438a0b7311b2dbf3c41aa855fd8ae0527f2f4bdd1d4b1c79
           
Manifests: 
  Name:        localhost:5000/busboard-web:1.0@sha256:d4616b37dac28dabba77cf9651ee0a8588ad973b914ae8178b60bc3dce09d89e
  MediaType:   application/vnd.oci.image.manifest.v1+json
  Platform:    linux/amd64
               
  Name:        localhost:5000/busboard-web:1.0@sha256:576c7ad350f74398aeec101f350ed794fb01817ab6e6be3c7e7287eb9feaaf4b
  MediaType:   application/vnd.oci.image.manifest.v1+json
  Platform:    linux/arm64
               
  Name:        localhost:5000/busboard-web:1.0@sha256:683e520e3cd6fb609bdb92e4c50e49f242fcd1ba820bc570d30339b631ee7239
```

The build itself took about 22 seconds here (creating the builder the first time adds about 14). One tag (an
index, `oci.image.index`), two images: amd64 and arm64. The third entry (its platform is `unknown/unknown`
further down) is an **attestation**: the provenance record BuildKit attaches by default, saying how the image was
built (chapter 19's deep dive). The web image is only `COPY` steps on top of nginx's own arm64 image, so nothing had to
run on an ARM CPU.

The usual slip: **`--load` instead of `--push`.** This machine's image store cannot hold an index for two platforms;
BuildKit refuses, and says so. Push it.

Press **Check**.
:::

:::step{type=try title="What emulation costs"}
And the API, which has `RUN` steps (creating the virtual environment, pip installing packages)? Those must run as
arm64 programs. BuildKit's own image carries **QEMU** emulators and uses them when a step needs another CPU, so it
works, even here. It is not free. The builder stage's two `RUN` steps, timed on each platform when this lesson was
written:

```text
== linux/amd64
   1.9 s  RUN python -m venv /opt/venv
   4.4 s  RUN --mount=type=cache,target=/root/.cache/p
== linux/arm64
  26.5 s  RUN python -m venv /opt/venv
  33.0 s  RUN --mount=type=cache,target=/root/.cache/p
```

**About 14 times slower** for creating the environment, and 7 for pip (which spends part of its time downloading).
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
- [ ] The image is damaged
- [x] `docker build` builds for the machine it runs on, so the image is arm64 only; the server needs amd64
- [ ] The server's Docker is too old
:::explain
Build for the platforms you deploy to, explicitly: `--platform linux/amd64` (or both, as an index). Many teams build
release images only in CI, on known machines, for exactly this reason.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why could the web image be built for arm64 in seconds, while the API's builder took about 14 times longer per step?
:::
- [ ] nginx is smaller than Python
- [x] The web image only copies files onto a base that already exists for arm64; the API runs programs (Python, pip) during the build, which had to be emulated
- [ ] The web image was cached
:::explain
`COPY` moves bytes; it does not care about the CPU. `RUN` executes code, which must run as the target CPU's
instructions.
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
- explain what emulation costs (measured: about 14 times slower) and how pipelines avoid it.

Next, chapter 22: the production Compose file. Two copies of the API behind the web front, a rolling update, and a
backup that is proven by restoring it.
:::
