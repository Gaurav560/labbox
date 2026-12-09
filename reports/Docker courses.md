# A hands-on Docker course for LabBox: research and syllabus

Research date: **9 December 2026**. Versions come from docs.docker.com, the GitHub release pages and the Docker Hub
API on that day. Course figures come from the course pages or from aggregators, as marked. Sources are listed at the end.

## Summary

The Docker course market is large, but most of it is video. The best sellers on Udemy are 21 to 23 hour lecture
courses. Bret Fisher's Docker Mastery has about 66,000 ratings and 350,000+ students; Stephen Grider's course has about
60,000 ratings and 320,000 students. Both carry Swarm or older CI material. The free leaders are YouTube videos of
3 to 4 hours (TechWorld with Nana, freeCodeCamp) and Docker's own Get started path, which is four guides of about
77 minutes in all. KodeKloud, IBM on Coursera and iximiuz Labs do give learners a machine, but their checks cover
commands and basic Dockerfiles. iximiuz is the closest to LabBox: real VMs and auto-checked challenges, but no single
growing project.

What almost no course does is make the learner *measure* the things that break in production, on a real machine,
with an automatic check. That list includes `docker stop` taking 10 seconds because of shell form, zombie processes
under a non-init PID 1, a cache that rebuilds every dependency on a one-line change, a secret left in a lower layer,
Postgres init scripts that silently skip on an existing volume, a database published on 0.0.0.0, logs with no
rotation, and "running" mistaken for "ready".

Docker itself moved a lot in the last 18 months:

- Engine 29 (November 2025) made the containerd image store the default for fresh installs.
- Compose jumped from v2 to **v5** (2025) and gained jobs in v5.8 (November 2026).
- Docker Hardened Images became free and Apache 2.0 (17 December 2025).
- Bitnami moved its free versioned images to an unsupported legacy repository (August 2025).
- runc had three container-escape CVEs (November 2025).
- Trivy, the leading open-source scanner, had its GitHub Action and one binary release compromised (March 2026).

Courses recorded before 2025 cover none of this.

**Recommendation:** a 24-chapter course (0 to 23), 48 tasks, in five parts. It builds **Busboard**, a live bus
arrivals board for a fictional city's municipal bus service: a Python API, Postgres, Redis, a feed worker and an nginx
front. It ends with a capstone that ships Busboard 1.0 as a production-ready image and Compose stack, checked by a
release checklist and an operations drill. Every task is verified on the learner's own Docker Engine with
`docker inspect`, `docker compose config`, build output, curl, timing and Trivy run offline.

The LabBox machine shapes several choices, detailed in section 8:

- Its overlay2 image store (the containerd snapshotter is switched off).
- Docker Hub as the only registry it can reach.
- Probably no QEMU emulation.
- No PyPI or apt inside builds unless the proxy is passed through.

---

## 1. Existing Docker courses and tutorials

### 1.1 The field at a glance

| Course | Platform | Length | Price | Hands-on? | Topics and notes |
|---|---|---|---|---|---|
| Get started with Docker containers (learning path) | docs.docker.com | 4 guides, about 77 min (12 + 20 + 20 + 25) | Free | On your own Docker Desktop; no checks | What a container is, first container, volumes and bind mounts, multi-container app with Compose. Next path: "Build and share your own images" (Dockerfile, faster and smaller builds, push to Hub). |
| Docker Labspaces | Docker (dockersamples) | Short labs | Free | Yes, but on your own Docker: started with `docker compose -f oci://dockersamples/labspace-...`, opened on localhost:3030 | Getting started, Compose quickstart (Flask + Redis), Docker Sandboxes. Needs Docker Desktop for the extension catalog. |
| Play with Docker | labs.play-with-docker.com | Sessions of 4 h per the docs; testers report 2 h | Free | Browser sandbox, Docker-in-Docker; no checks, everything is deleted at the end | Playground only; the old training site is not maintained. |
| Docker for the Absolute Beginner (Mumshad Mannambeth) | KodeKloud (also Coursera, O'Reilly) | About 3.7 h video, 11 modules, 55 lessons, **10 labs** | KodeKloud subscription (Standard, Pro, AI plans; prices not shown on the scraped page) | Yes: browser labs with checks | Commands, run, images, CMD vs ENTRYPOINT, env vars, Compose, storage, networking, registry, Swarm/Kubernetes intro. Coursera listing: about 4.6 from about 148 ratings. Reviews praise the labs; one says the labs "drifted out of sync" with the lessons from module 5. |
| Docker Mastery: with Kubernetes + Swarm (Bret Fisher, Docker Captain) | Udemy | 21 h (author site) to 23 h (listings), 225 lectures | Udemy list price, frequently discounted | Assignments and quizzes on your own machine; no automatic checks | Docker, Compose, Swarm, Kubernetes, registry, secrets, volumes, CI with GitHub Actions (2023 update: scanning, multi-platform). Rated 4.6 from about 66,600 ratings; 350,000+ students. First "major update in 2025" covered ENTRYPOINT and SHELL. Swarm is the part most often called dated. |
| Docker and Kubernetes: The Complete Guide (Stephen Grider) | Udemy | About 22 h | Udemy pricing | Follow-along | Docker CLI, Compose, CI/CD with **Travis CI** and **AWS Elastic Beanstalk**, Kubernetes on Google Cloud. 4.65 to 4.7 from about 60,000 ratings, about 322,600 students, last updated July 2025. A course note calls its Travis to Beanstalk flow "a poor approach" (images built several times). |
| Introduction to Containers w/ Docker, Kubernetes & OpenShift (IBM) | Coursera | 5 modules, about 2 weeks at 10 h/week | Free to audit; certificate paid (or Coursera Plus) | Yes: IBM Skills Network browser labs; final project deploys a guestbook on OpenShift | **4.4 from 1,069 reviews, 169,655 enrolled.** About 10% of reviews are 1 or 2 stars. Praise: clear explanations, the labs. Complaint: wants "more in-depth material" and everyday use cases. Docker is only one third of it. |
| Docker Tutorial for Beginners (TechWorld with Nana) | YouTube | About 3 h | Free | Follow-along demos | The usual Reddit recommendation for a quick overview ("docker crash course from TechWorld with Nana"), with the official docs as reference. |
| Docker and Kubernetes full course (Amigoscode + TechWorld with Nana) | freeCodeCamp YouTube | About 4 h, published 15 Oct 2020 | Free | Follow-along | Images, containers, ports, volumes, Dockerfiles, Node/Express, Alpine, tags, Hub, debugging with inspect/logs/exec; then Kubernetes. Six years old. |
| Getting Started with Docker / Docker Deep Dive (Nigel Poulton, Docker Captain) | Pluralsight | 1 h 38 min (May 2023 edition) | Pluralsight subscription | Video | Author average 4.7 from 18,382 ratings. His book *Docker Deep Dive* (2025 edition) adds Wasm, `docker init`, Docker Debug, Scout and a multi-container LLM chatbot. |
| Complete Intro to Containers, v2 (Brian Holt) | Frontend Masters | 4 h 53 min | Subscription (a third-party page says $39/month; unverified) | Follow-along; open-source notes | Starts from **chroot, namespaces and cgroups by hand**, then Docker, Dockerfiles, Buildah, Podman, intro to Kubernetes. The best "what a container really is" opener found. |
| Docker for Developers | Educative | About 6 h, intermediate | Educative subscription | Text with in-browser widgets | Breaking apart running containers, monitoring, disk reclamation, orchestration basics. |
| Containers Fundamentals (LFS253) | Linux Foundation | 40 h, 10 chapters | **$299** (or THRIVE-ONE) | Labs need your own Linux VM or cloud account | Virtualization, OCI standards and runtimes, images, operations, building, networking, storage, runtime security. Page modified 25 Nov 2026. |
| iximiuz Labs (Ivan Velichko) | labs.iximiuz.com | Docker roadmap, tutorials, 200+ challenges | Free: one playground, **1 h/day**, 2 CPU / 4 GB. Complete Bundle **$48/year** or **$144 lifetime** (the page says the prices shown carry a 60% regional discount; lifetime offer to end 31 Dec 2026) | **Yes: real VMs plus auto-checked challenges** | The closest competitor to LabBox. Deep on internals. Challenges are bite-sized, not one growing app. |
| The Ultimate Docker Course (Mosh Hamedani) | codewithmosh.com | About 5 h, 7 sections, 100 lessons | Course price or All-Access | Video, "highly practical" | Fundamentals, images, Compose, deploying; still lists **Docker Machine** (long discontinued). |
| Dive into Docker (Nick Janetakis) | diveintodocker.com | Not stated | $79 (seen at $49) | Video | One review: "starting to show its age". |
| Docker Certified Associate | Mirantis | 55 questions, 90 min | $199 | Exam only | Still sold by Mirantis; some sellers of rival certificates claim it is gone. |

### 1.2 What learners praise and complain about

The pattern below comes from Coursera reviews, aggregators and a r/docker thread. Reddit pages could not be fetched
directly, so this evidence is thinner than the rest.

- **Praised:** clear explanations (IBM, Grider), labs that run in the browser with no setup (KodeKloud, IBM), and a
  teacher who is an industry practitioner (Fisher). Short free videos are praised for a quick overview.
- **Complaints:**
  - Material falls out of date: Swarm in Docker Mastery, Travis CI and Elastic Beanstalk in Grider, Docker Machine in
    Mosh.
  - Labs drift away from the lessons (KodeKloud on Coursera).
  - Courses lack depth and everyday use cases (IBM).
  - Video courses have no checked practice.
  - Hosted sandboxes vanish after 1 to 4 hours (Play with Docker, the iximiuz free tier).
- **No course grows one realistic multi-service app** through build, debug, harden and ship, with a machine that
  keeps state between sessions and checks the learner's real result.

---

## 2. Docker as of December 2026

### 2.1 Versions on 9 December 2026

| Component | Current | Notes |
|---|---|---|
| Docker Engine | **29.10.1** (24 Nov 2026); 29.10.0 (16 Nov) | 29.0.0 was released 10 Nov 2025. |
| Docker Compose | **v5.8.1** (27 Nov 2026) | v5 (2025) is "functionally identical to Compose v2" plus an official Go SDK, renumbered to avoid confusion with the old v2/v3 *file formats*. v5.8.0 (17 Nov) adds scheduled and one-shot `jobs` (scheduling needs Engine 29.10 with the jobs extension). |
| Buildx | **v0.39.1** (19 Nov 2026) | Bundles BuildKit v0.35.1. |
| BuildKit | **v0.35.1** (19 Nov 2026) | Built-in Dockerfile frontend 1.29.0. |
| Dockerfile frontend | **docker/dockerfile:1.29.0** (11 Nov 2026) | 1.29.0-labs adds `--unset` on ENV/LABEL/VOLUME and `FROM --reset`. |
| runc | **v1.6.0** (27 Nov 2026) | 1.6.0 fixes CVE-2026-135844 (huge /etc/passwd exhausts runc init); CVE-2026-119101 affects checkpoint/restore only. |
| OCI image spec | **v1.1.1** (latest release, 3 March); v1.1.0 (15 February) | v1.1.0 shipped with distribution-spec v1.1.0 (artifacts, `subject` for referrers). |
| Trivy | **v0.77.0** (1 Dec 2026) | `aquasec/trivy` on Docker Hub. |
| Grype | **v0.122.1** (18 Nov 2026) | `anchore/grype` and `anchore/syft` on Docker Hub. |
| uv (Python) | 0.13.13 | Docs use `ghcr.io/astral-sh/uv`; a Docker Hub copy exists at `astral/uv`. |
| dive (layer explorer) | v0.13.1 | Hub image last updated March 2025. |

Official images on Docker Hub that day (compressed size, linux/amd64, from the Hub API):

| Image | Size |
|---|---|
| `python:3.15` | 425.0 MB |
| `python:3.15-slim` | 53.7 MB |
| `python:3.15-alpine` | 19.9 MB |
| `python:3.14` | 422.1 MB |
| `python:3.14-slim` | 53.0 MB |
| `python:3.14-alpine` | 18.1 MB |
| `postgres:19` (= `latest`) | 169.9 MB |
| `postgres:18` | 168.5 MB |
| `postgres:18-alpine` | 123.0 MB |
| `redis:8` (8.8.6) | 68.1 MB |
| `redis:8-alpine` | 45.4 MB |
| `nginx:1.30` (stable 1.30.8) | 63.6 MB |
| `nginx:mainline` (1.31.10) | 63.9 MB |
| `nginx:stable-alpine` | 28.5 MB |
| `registry:3` | 3.1.3 (size not recorded) |

`python:3.14-slim` is an index of 8 Linux platforms (amd64, arm64, arm v6/v7, 386, ppc64le, s390x, riscv64), which
makes a good live example of a multi-platform image.

### 2.2 Engine 29: what changed

- **containerd image store is the default for fresh installs.** Installs configured with `userns-remap` are excluded.
  It enables multi-platform images and attestations in the local store.
- **nftables** support is experimental (`firewall-backend: nftables`) and cannot be enabled on a node with Swarm.
- **Minimum API v1.44** in 29.0, lowered back to v1.40 in 29.3.0.
- **cgroup v1 deprecated**, supported until at least May 2029. **Docker Content Trust removed** from the CLI (now a
  separate plugin).
- Changes in later 29.x releases:

  | Release | Change |
  |---|---|
  | 29.2 | Experimental NRI; `Identity` in image inspect. |
  | 29.3 | `bind-create-src` for `--mount`. |
  | 29.4.2 | Default seccomp blocks `AF_ALG` and `socketcall(2)`. |
  | 29.5 | gvisor-tap-vsock is the default rootless network driver; private time namespaces by default. |
  | 29.6 | `GET /images/{name}/attestations`. |
  | 29.7 | `default-stop-timeout` daemon option; `--mount type=image` no longer experimental. |
  | 29.8 | `--umask`. |
  | 29.9 | `lazy-pull`. |
  | 29.10 | Experimental jobs extension; customizing containerd through `/etc/docker/containerd.d/`; loopback registries no longer treated as insecure. |

### 2.3 Feature by feature: what a 2026 course must teach

**Compose (Compose Specification, v2/v5 CLI):**

- The top-level `version:` is ignored and only produces a warning. File format 1 (no `services:` key) no longer runs.
- `depends_on` with `condition: service_healthy | service_started | service_completed_successfully`, plus
  `restart: true`.
- `docker compose up --wait`.
- `include` (Compose 2.20, August 2023) solves the relative-path problem of `extends` and `-f` merges.
- `profiles` for optional services.
- **Compose Watch** (`docker compose watch` or `up --watch`):
  - Actions are `sync`, `rebuild` and `sync+restart`, with `ignore` and `initial_sync`.
  - It needs `stat`, `mkdir` and `rmdir` in the image, and a `USER` that can write the target (use `COPY --chown`).
  - It only works for services built with `build:`.
- `secrets:` mounted at `/run/secrets/<name>`.
- `jobs` (v5.8).

**BuildKit and Buildx:**

- The legacy builder for Linux images is **deprecated since Engine 23.0**.
- Multi-stage builds, `--target`, `COPY --link` (Dockerfile 1.4+).
- `RUN --mount=type=cache|secret|ssh|bind|tmpfs`. Cache mounts are not included in exported build cache. Secret mounts
  appear at `/run/secrets/<id>`, or as an environment variable with `env=`.
- **Build checks:** `docker build --check`, and `# check=error=true` to fail on violations (Dockerfile 1.8 / Buildx
  0.15+). Rules include `JSONArgsRecommended`, which warns about shell-form CMD and signals.
- **Bake** (GA February 2025): HCL, JSON or Compose files, targets and groups.
- Builder drivers: `docker`, `docker-container`, `kubernetes`, `remote`.
- Multi-platform builds need either native nodes or QEMU (`tonistiigi/binfmt`).

**Attestations:**

- Provenance `mode=min` is added **by default**. Use `--provenance=mode=max` for more detail, `--sbom=true` to add an
  SBOM, and `--provenance=false` or `BUILDX_NO_DEFAULT_ATTESTATIONS` to opt out.
- With the `docker` driver, attestations need the containerd image store. Without it the build fails with "Attestation
  is not supported for the docker driver".
- `docker-container` and `remote` drivers keep attestations when pushing.
- The predicate is SLSA provenance (v0.2 in the docs example).

**`docker init`:**

- Generates `.dockerignore`, `Dockerfile`, `compose.yaml` and `README.Docker.md`, with templates for ASP.NET Core, Go,
  Java, Node, PHP, Python, Rust and Other.
- It is shipped as a **Docker Desktop** CLI plugin. A Docker forum answer says it is not open source and cannot be
  installed with plain Docker Engine.

**Image scanning:**

- **Docker Scout** analyses images, builds an SBOM and matches it to a vulnerability database. A Personal subscription
  includes 1 repository. The CLI plugin installs manually on Linux.
- Open-source alternatives:
  - **Trivy** (v0.77.0). Its DB comes from `mirror.gcr.io/aquasec/trivy-db`, then GHCR. For offline use:
    `--skip-db-update --skip-java-db-update --offline-scan`, or a self-hosted DB repository.
  - **Grype** with **Syft** for SBOMs.

**Minimal and hardened bases:**

- `-slim` and `-alpine` official images (Alpine uses musl, so some wheels differ).
- Google distroless images live on `gcr.io`.
- **Docker Hardened Images:**
  - Free and open source (Apache 2.0) since **17 December 2025**.
  - "Over 1,000 images and helm charts", Debian and Alpine based, distroless runtimes.
  - Non-root by default, dev and runtime variants.
  - Every image has an SBOM and SLSA Build Level 3 provenance.
  - Pulled from **`dhi.io`** after `docker login dhi.io` with a Docker account.
  - Paid tiers: DHI Enterprise (FIPS/STIG, CVE fixes in under 7 days) and Extended Lifecycle Support.
- **Bitnami** (Broadcom) moved its versioned public images to `bitnamilegacy` on 28 August 2025. Those images get no
  updates, and only `:latest` stays free, for development use. This is a fresh, real lesson in owning your base images.

**Rootless and user namespaces:**

- Rootless mode runs the daemon *and* containers without root. It needs `newuidmap`/`newgidmap` and 65,536
  subordinate IDs, and is set up with `dockerd-rootless-setuptool.sh install`.
- With `userns-remap`, the daemon itself still runs as root.
- Sysbox, which runs LabBox's Docker labs, is a live example: root inside the machine is host uid 165536.

**Healthchecks:**

- `HEALTHCHECK` defaults: interval 30 s, timeout 30 s, start-period 0 s, start-interval 5 s (Engine 25+), retries 3.
- States: `starting`, `healthy`, `unhealthy`.
- The slim Python images have no `curl`, so the check is a one-line `python -c` with urllib. That is a teachable
  moment.

**Stopping and PID 1:**

- `docker stop` sends `STOPSIGNAL` (default SIGTERM), waits **10 s** (30 s for Windows containers), then SIGKILL.
  Engine 29.7 adds a daemon-wide `default-stop-timeout`.
- Shell form runs the command under `/bin/sh -c`, "which does not pass signals".
- `--init` (tini) forwards signals and reaps zombies.

**Restart policies and resource limits:**

- Restart policies: `no`, `on-failure[:N]`, `always`, `unless-stopped`.
- **No resource limits by default.** Flags: `--memory` (minimum 6m), `--memory-swap`, `--memory-reservation` (soft),
  `--cpus`, `--cpu-shares` (1024 default, relative), `--cpuset-cpus`.
- The OOM killer prefers containers over the daemon.

**Logging:**

- `json-file` is the default and does **no rotation by default**. The docs recommend the `local` driver, which rotates.
- Other drivers: syslog, journald, gelf, fluentd, awslogs, splunk, gcplogs, none.
- Delivery is blocking by default; non-blocking mode uses a 1 MB buffer and drops messages when it is full.

**Networking:**

- On the default bridge, containers "cannot refer to each other by name". User-defined networks get the embedded DNS
  at **127.0.0.11**.
- Drivers: bridge, host, none, overlay, ipvlan, macvlan.
- Publishing a port binds **all host addresses (0.0.0.0 and [::]) by default**: "Publishing container ports is insecure
  by default". Use `-p 127.0.0.1:8080:80` or the `host_binding_ipv4` network option.
- Legacy `--link` (deprecated since v1.10, removal targeted for v30) and the link environment variables (deprecated
  28.4) are on their way out.

**Storage:**

- Named volumes vs bind mounts vs tmpfs; `--mount type=image` (GA in 29.7).
- A 2026 measurement found writing into the container's writable OverlayFS layer at about 1.1 MB/s median against
  194 MB/s for a volume on the same SSD VM. That is one benchmark, but it is a vivid reason why databases live on
  volumes.

**Build context and caching:**

- `.dockerignore` uses `.gitignore`-like patterns. Combine `apt-get update` and `install` in one `RUN`.
- Order instructions from least to most frequently changed.
- Rebuild often with `--pull`.
- Pin base images by digest, because "Image tags are mutable" (official best practices).

**Security best practices:**

- Non-root `USER` with explicit UID/GID.
- `--read-only` with tmpfs for writable paths.
- `--cap-drop ALL` and add back only what is needed.
- `--security-opt no-new-privileges`.
- Never mount `/var/run/docker.sock` into an app, because membership of the `docker` group is root-equivalent.
- Secrets only through build secret mounts or runtime secrets, never through `ENV` or `ARG`. The docs warn that
  `ENV` "embeds" values and that proxy credentials leak into images.

**Proxies:**

- `~/.docker/config.json` `proxies` sets `HTTP_PROXY` and `http_proxy` in new containers and **pre-populates them as
  build args** (not as ENV, so they are not baked into the image).
- This is how corporate networks, and the LabBox machine, reach package registries.

**Docker Hub limits:**

- **100 pulls per 6 hours per IPv4 address or IPv6 /64** unauthenticated; **200 per 6 hours** for Personal accounts;
  Pro, Team and Business unlimited under fair use.
- A multi-arch pull counts once per architecture pulled. HEAD requests do not count.
- Check the remaining count with a HEAD request to `ratelimitpreview/test` (headers `ratelimit-limit: 100;w=21600`
  and `ratelimit-remaining`).
- The stricter limits announced for April 2025 were **not enforced**.

**Deprecated or historical (teach only as "you will see this in old tutorials"):**

| Item | Status |
|---|---|
| `docker-compose` (v1, Python) | Historical |
| Compose `version:` | Ignored |
| Legacy builder | Deprecated in 23.0 |
| `--link` | Removal target v30 |
| AuFS and `overlay` storage drivers | Removed in 24.0 |
| devicemapper | Removed in 25.0 |
| Docker Machine | Discontinued |
| Docker Content Trust | Removed from the CLI in 29 |
| `docker commit --pause` | Deprecated in 29 |
| `docker stop --time` | Renamed `--timeout` |
| Swarm | Still shipped, but commentary in 2026 notes little new development |
| Kubernetes dockershim | Removed in Kubernetes 1.24 (May 2022); Docker Engine works through `cri-dockerd` |

### 2.4 Security incidents worth a lesson

| When | What | Lesson |
|---|---|---|
| 31 Jan 2024 | **Leaky Vessels**: runc CVE-2024-21626 (WORKDIR and a leaked fd escape to the host via a malicious image or Dockerfile), plus three BuildKit CVEs; fixed in runc 1.1.12 | Never build or run untrusted images on a host you care about; keep the engine patched. |
| 5 Nov 2025 | runc CVE-2025-31133, CVE-2025-52565, CVE-2025-52881: escapes through masked paths, `/dev/console` and procfs write redirection that bypasses AppArmor/SELinux; exploitable via `RUN --mount` in Dockerfiles; fixed in 1.2.8, 1.3.3, 1.4.0-rc.3 | Same; user namespaces (rootless, Sysbox) limit the damage. |
| Aug 2025 | Bitnami versioned images moved to the unsupported `bitnamilegacy` | Pin by digest, mirror what you depend on, plan base-image ownership. |
| 19 to 20 Mar 2026 | Trivy supply-chain compromise: 75 of 76 `trivy-action` tags and the v0.69.4 binary carried a credential stealer for about 12 hours (CVE-2026-33634); safe versions included v0.69.2 and v0.69.3 | Pin tools by digest or commit SHA too, not only base images. |

---

## 3. History, with dates

| Year | Event | Source |
|---|---|---|
| 1979 | The `chroot` system call is introduced during development of Version 7 Unix (Bill Joy is said to have added it to BSD on 18 March 1982) | Wikipedia, chroot |
| 2000 | FreeBSD jails | Red Hat history |
| 2001 | Linux-VServer (Jacques Gelinas), a patched kernel running "several general purpose Linux server on a single box" | Red Hat history |
| 2002 | First Linux namespace (mount) in kernel 2.4.19 | Wikipedia, Linux namespaces |
| Feb 2004 | Solaris Zones in Solaris 10 build 51 beta (full release 2005) | Wikipedia, Solaris Containers |
| 2006 | UTS and IPC namespaces (2.6.19); Google engineers start "process containers" (Paul Menage, Rohit Seth) | Wikipedia, cgroups; namespaces |
| Late 2007 to Jan 2008 | Renamed control groups; merged into Linux 2.6.24 (January 2008), with the PID namespace | Wikipedia, cgroups |
| ~2008 | LXC created by IBM engineers (LXC 1.0 in early 2014) | Red Hat history |
| 2008 to 2010 | dotCloud founded in Paris (Kamel Founadi, Solomon Hykes, Sebastien Pahl), incorporated in the US in 2010 | Wikipedia, Docker, Inc. |
| 2009 / 2013 | Network namespace largely complete (2.6.29); user namespaces complete in 3.8 | Wikipedia, namespaces |
| Jan 2013 | Docker begins as an internal dotCloud project | dotCloud slides |
| 20 to 21 Mar 2013 | Solomon Hykes' PyCon US lightning talk "The future of Linux Containers"; open-sourced 27 March 2013 | pyvideo.org; dotCloud slides; HN |
| 29 Oct 2013 | dotCloud renames itself Docker, Inc.; the PaaS business is later sold to cloudControl | Business Wire; InfoQ; eWeek |
| 10 Mar 2014 | Docker 0.9: libcontainer replaces LXC as the default execution driver | Docker blog; InfoQ |
| 9 Jun 2014 | Docker 1.0 and Docker Hub at the first DockerCon, San Francisco | The Register; LWN; SiliconANGLE |
| 23 Jul 2014 | Docker acquires Orchard (makers of Fig, which became Compose; Compose v1 in 2014) | Wikipedia; Compose history |
| 22 Jun 2015 | Open Container Initiative founded (Docker, CoreOS, appc maintainers); Docker donates runc | OCI; Docker blog |
| 2016 | cgroup v2 merged in Linux 4.5 (March); cgroup namespace in 4.6 | Wikipedia |
| 15 to 29 Mar 2017 | Docker donates containerd to the CNCF (accepted 29 March); graduated 28 Feb 2019 | CNCF |
| 2017 | Moby project: Docker Engine and BuildKit become open-source parts under the Moby umbrella | Wikipedia, Docker, Inc. |
| 13 Nov 2019 | Mirantis acquires Docker Enterprise (Engine Enterprise, Trusted Registry, UCP; about 300 staff); Docker refocuses on developers | TechCrunch; Mirantis |
| 2020 | Compose v2 (Go, `docker compose`) announced; Kubernetes deprecates dockershim | Compose history; kubernetes.io |
| 31 Aug 2021 | Docker Desktop requires a paid subscription for companies with 250+ employees or $10M+ revenue (grace period to 31 Jan 2022) | Docker press release; The Register |
| 31 Mar 2022 | $105M Series C at a $2.1B valuation; Kubernetes 1.24 removes dockershim (May) | TechCrunch; kubernetes.io |
| 2023 | Docker acquires Mutagen and AtomicJar (Testcontainers) | Wikipedia |
| 12 Feb 2025 | Don Johnson (founder of Oracle Cloud Infrastructure) succeeds Scott Johnston as CEO; still CEO in August 2026 | Docker press releases |
| Feb 2025 | Bake GA; Compose v5 later in 2025 | Docker blog; Compose history |
| 10 Nov 2025 | Engine 29.0 | Docker release notes |
| 17 Dec 2025 | Docker Hardened Images free and Apache 2.0 | Docker blog |

---

## 4. What it is worth: measured numbers

### 4.1 Startup and density versus VMs

- **IBM Research (Felter, Ferreira, Rajamony, Rubio, RC25482, July 2014; ISPASS 2015).** Docker vs KVM vs native:
  - "containers can start much faster than VMs (less than 1 second compared to 11 seconds on our hardware)".
  - Containers equal or beat KVM in almost every test. On PXZ compression, native and Docker are very similar while
    KVM is 22% slower.
  - Docker's **NAT doubles network round-trip latency** in their test, and KVM adds 30 microseconds (80%).
  - For MySQL, AUFS and NAT cost throughput, while volumes and `--net=host` remove most of it.
  - Teaching value: it is real evidence for "use volumes for data" and "published ports go through NAT".
- **Khan, "Decomposing Docker Container Startup Performance" (arXiv 2602.15214, Feb 2026), Docker 28, 50 runs each.**
  - Warm `docker run` lifecycle on an Azure SSD VM: **554 to 568 ms** for alpine, nginx and python:3.11-slim, so image
    size barely matters once pulled (2.5% spread).
  - The same on a standard HDD: 1,157 to 1,334 ms. On macOS Docker Desktop: 1,528 to 1,859 ms (2.7 to 3.3 times
    slower than native Linux).
  - **Namespace creation is only 7.9 ms**, under 1.5% of startup. Bridge vs host networking adds 0.04 ms.
  - Most of the time is the CLI, daemon, runtime and storage, not "the container".
- Older comparisons in big-data settings: 256 instances took 479 s as Docker containers against 24,295 s as VMs
  (arXiv 1807.01842). Google Cloud's guide says "seconds" for containers and "minutes" for VMs.
- **Density:** a container shares the host kernel, so there is no guest OS per app. Sysbox on the LabBox laptop:
  an idle inner Docker uses about 26 MB, and a whole k3s node about 310 MB (deploy/SYSBOX.md, measured 9 Dec 2026).

### 4.2 Image size

| Example | Before | After | Source |
|---|---|---|---|
| Python base (compressed, amd64, Docker Hub, 9 Dec 2026) | `python:3.15` 425 MB | `-slim` 53.7 MB (8x smaller); `-alpine` 19.9 MB | Hub API |
| Go web server, multi-stage to scratch | 815 MB | 6.71 MB | GitHub write-up |
| Go service, step by step | 1.25 GB | 26.2 MB (alpine) to 20.1 MB (`-s -w`) to 12 MB (scratch) | Medium guide |
| Distroless static base | | about 2 MB (`base-debian12` about 20 MB) | DigitalOcean |
| Docker Hardened Images | | "up to 95%" smaller attack surface (vendor claim) | Docker |

The worked example below is an illustration with stated assumptions, not a measurement. A deploy that pulls a
425 MB layer set onto 20 nodes at 100 Mbit/s (12.5 MB/s) spends about 34 s per node on the pull. The same with
54 MB spends 4.3 s. Over 10 deploys a day that is about 1.6 node-hours of pull time saved daily, plus registry egress
and disk. Scanners also report far fewer CVEs on slim bases, because there are fewer packages.

### 4.3 Case studies (vendor-published unless noted)

| Company | Result | Source |
|---|---|---|
| PayPal | 700+ applications moved to Docker Enterprise, 200,000+ containers, **50% productivity increase** in build, test and deploy (other talks cite 150,000 containers or 2,500 apps at other dates) | Mirantis case study |
| MetLife | Containerized legacy apps: **66% total cost reduction across 593 applications**; elsewhere "70% reduction in infrastructure costs" and up to 70% VM consolidation | Docker/Mirantis talks |
| Siimpl | Replaced Buildx with QEMU by Docker Build Cloud and self-hosted runners: **90% faster multi-arch builds**, DORA lead time and time to restore about 50% better | Docker customer story |
| Unnamed collaboration-software company | Builds from 15 to 20 min to under 2 min (Docker Build Cloud) | Docker blog |
| Netflix (Titus) | Peak of **3 million container launches a week** (2018); 450K a day average, 750K peak in a 2018 deck; in 2026 "millions of containers a week across tens of thousands of EC2 instances" | QCon SF 2018; InfoQ Oct 2026 |

### 4.4 Adoption and waste (independent or survey data)

- **Stack Overflow 2025:** Docker used by about **71%** of respondents, a +17 point jump from 2024 and the largest
  single-year jump of any technology (secondary reports of the survey). For 2026, Docker's own reading is "most-used
  tool in the category at 59%, most wanted at 38%". The categories differ between years, so compare with care.
- **Docker Hub:** 20 billion+ pulls a month and 20 million+ monthly developers (Docker, 2024); later Docker pages say
  25 to 26 billion.
- **Sysdig 2023:**
  - **87% of container images have high or critical vulnerabilities**.
  - 85% of critical and high vulnerabilities have a fix available.
  - **69% of requested CPU is unused**.
  - 2021: 49% of containers live under 5 minutes, 21% under 10 seconds.
  - 2025: critical and high vulnerabilities in use at runtime fell below 6%, while "image bloat has quintupled".
- So the money is in three places: smaller images (time and egress), right-sized limits (69% unused CPU), and fixable
  CVEs never fixed (85%).

---

## 5. What employers ask for

| Source | Sample | Docker | Context |
|---|---|---|---|
| InterviewStack.io (updated 21 Nov 2026) | 6,645 DevOps and platform postings, global (37.7% US) | **39.1%** name Docker; containerization 15.4% | Kubernetes 58.6%, Helm 14.3%, EKS 11.3%, OpenShift 6.0%. Keyword counts: "skills that postings assume but don't name are undercounted". |
| Scoutify (17 Nov 2026) | 2,000 newest of 18,230 DevOps postings | **28%** | Automation 68%, CI/CD 63%, Python 55%, Kubernetes 54%, Terraform 51%, AWS 50%, Linux 30%, Bash 29%. |
| ITJobsWatch UK (6 months to 8 Dec 2026) | 1,939 permanent ads naming Docker (1.57% of all IT ads; up 66% on 2025, 24% below 2024) | Median **GBP 67,500** | In Docker ads: CI/CD 71.2%, Kubernetes 68.1%, AWS 60.0%, Azure 50.3%, Python 48.1%. |
| India, Bengaluru backend (Scimplify, mid-level) | Single posting | "Familiarity with Docker and containerized deployments" (required) | Next to PostgreSQL/MySQL and MongoDB/Redis; CI/CD (GitHub Actions, GitLab CI, Jenkins) nice to have. FastAPI + Docker + Postgres + Redis recurs across Bengaluru backend listings. |
| India, DevOps (PuneOps board, 800+ listings, June 2026) | Author's job board | Not counted | Kubernetes "effectively table stakes", Terraform expected. Pay: junior INR 6 to 12 LPA, mid 12 to 22, senior 22 to 40. |

**Reading:** Docker is now *assumed*. It is named in 28 to 39% of DevOps postings, against 54 to 59% for Kubernetes,
and two thirds of UK Docker ads also want Kubernetes and CI/CD. Backend postings in India list "Docker and
containerized deployments" next to Postgres and Redis.

In practice, interviews and take-home tasks test these skills:

- writing a lean, cached, non-root Dockerfile (multi-stage);
- a Compose file for an app plus Postgres and Redis with health-gated startup;
- debugging a container that exits or cannot be reached;
- volumes and backups;
- image scanning in CI;
- tagging and pushing to a registry.

All of these can be practised on a LabBox machine. Kubernetes is the natural next course (LabBox already has
`labbox/kube:v1`).

---

## 6. Gaps: what no course teaches well hands-on

These gaps come from the published curricula reviewed above. None of them auto-checks these skills on the learner's
own engine.

1. **Debugging a failing container.**
   - Video courses show `logs`, `exec` and `inspect` once.
   - None plant a broken container and ask the learner to find the cause: exit 127 for a typo'd command, 137 for an
     OOM kill or SIGKILL, an app listening on 127.0.0.1 *inside* the container, a missing env var, a wrong `WORKDIR`.
   - None teach `docker events`, `docker diff`, or a debug container that joins the target's namespaces
     (`--pid container:x --network container:x`). That last technique matters because `docker debug` is a Desktop
     feature.
2. **Layer cache invalidation, measured.** Everyone says "order matters". Few make the learner watch `pip install`
   re-run on a one-line code change, fix the order, then prove the step is `CACHED` and add a cache mount.
3. **PID 1 and signals.**
   - Docs and blogs explain that shell form "does not pass signals".
   - Courses rarely make the learner time `docker stop` (10 s, exit 137) and fix it (under 1 s, exit 0 or 143).
   - Zombie reaping with `--init` / `init: true` is almost never practised.
4. **"Running" vs "ready".** Healthchecks, `service_healthy` and `up --wait` are mentioned, but the race (API
   crash-loops while Postgres initialises) is rarely reproduced.
5. **Postgres and Redis as real dependencies.** Init scripts in `/docker-entrypoint-initdb.d` run only on an empty data
   directory. Redis AOF persistence needs a volume. Backups mean `pg_dump` from a sidecar, then a restore drill.
6. **Image security in practice.**
   - Non-root with a fixed UID, read-only root filesystem, `cap_drop: [ALL]`, `no-new-privileges`.
   - A secret "deleted" in a later layer is still in the image (`docker save`).
   - `docker` group membership is root-equivalent. LabBox can demonstrate this safely inside Sysbox.
   - Publishing defaults to 0.0.0.0.
7. **Supply chain.**
   - Pin by digest; scan offline with a fixed DB; compare base images; attach SBOM and provenance; inspect them.
   - Tell the Bitnami and Trivy stories of 2025 and 2026.
8. **Compose for a real multi-service app.** Five or more services, a one-shot migration job, profiles for tools,
   override vs `include`, scaling a stateless service behind nginx, and Compose Watch for the dev loop. Watch dates
   from 2023, and Compose v5 and jobs from 2025 and 2026, so no recorded course covers them.
9. **Production readiness as a checklist.**
   - Restart policies, memory, CPU and PID limits, log rotation (`json-file` has none by default).
   - Structured logs, graceful shutdown, image labels (OCI annotations), tags plus digests.
   - Registry mirrors and Hub rate limits.
10. **Modern Buildx.** Builders and drivers, Bake, build checks as a lint gate, cache export, and multi-platform
    indexes.

---

## 7. Recommended syllabus

### 7.1 Three candidate running projects

| Project | What it is | Services | Strengths | Weaknesses |
|---|---|---|---|---|
| **Busboard** (recommended) | Live bus arrivals board for a fictional mid-sized city's municipal bus service (for example "Varunpur City Bus", 6 routes, 40 buses) | `api` (Python, FastAPI + uvicorn), `feed` (worker that simulates GPS pings and computes arrival estimates), `db` (Postgres 18: stops, routes, timetable), `cache` (Redis 8: live positions with a 90 s TTL), `web` (unprivileged nginx serving a departure-board page and proxying `/api`), plus `migrate` (one-shot job) and `adminer` (tools profile) | The board is *visible* in LabBox's Preview and updates every few seconds, so a broken service shows on screen ("arrivals frozen", "board blank"). The TTL makes Redis natural, the feed worker is a natural second process (signals, zombies, restarts), and the app is easy to grasp with no domain knowledge | Needs PyPI inside builds (see 8.2) |
| Rivergauge | Flood-gauge readings for a district disaster-management cell: river level sensors, danger-mark alerts | `api`, `ingest` worker, Postgres (history), Redis (latest reading, alert de-duplication), nginx dashboard | Strong production stakes (alerts must not stop); healthchecks and restart policies feel vital | A darker theme; charts need more front-end work |
| Shelterboard | Winter night-shelter bed availability across a city's shelters | `api`, Postgres (beds, shelters), Redis (30-minute bed holds with TTL), nginx | Simple domain, kind purpose; TTL holds make Redis concrete | Less live motion on screen; smaller worker story |

Busboard follows the house rules: a plain English name for its job; not a person, a drink, food delivery or anything
like the Chai aur Code projects. It also does not clash with existing LabBox projects (Windwatch, Parcel, Hivelog,
Gridpay, Pinpoint and others).

### 7.2 Shape

- **24 chapters (0 to 23), 48 tasks, five parts of 4 or 5 chapters**, 35 to 60 minutes each, chapter 0 with the
  history (CONTENT_STANDARD).
- Each chapter's starter lives in its own folder (`07-the-layer-cache/`), and the chapter's starter TODOs name their
  task.
- Check scripts run under Sysbox as root through `labbox-machine`, using the learner's own engine.
- Each chapter uses fixed names for checks to find: Compose project `busboard`, images `busboard-api`,
  `busboard-feed`, `busboard-web`.
- Starters must fail and solutions pass in `test-lab`.

Conventions for checks used below:

| Shorthand | Meaning |
|---|---|
| `inspect` | `docker inspect -f '{{...}}'` or `docker image inspect` |
| `cfg` | `docker compose -p busboard config --format json \| jq` |
| `plain build` | `docker build --progress=plain` with its output parsed for `CACHED` |
| `run-curl` | start the container on a check-only port, poll until it answers or 30 s pass, then `curl` |

Check containers carry the label `labbox.check=1` and are removed at the end.

### Part 1: Containers are processes (chapters 0 to 4)

**0. Welcome: why containers exist, and a first run**
- **History:** "works on my machine"; chroot 1979, jails 2000, Zones 2004, cgroups 2006 to 2008, LXC, the PyCon
  2013 lightning talk, OCI 2015.
- **Learner builds:** runs `hello-world`, then the one-file Busboard prototype in `python:3.14-slim` with the folder
  bind-mounted and `-p 8080:8080`; opens the board in Preview.
- **Aha:** the first run downloads 50 MB, while the second start takes about half a second (measured in the lesson
  with `time`).
- **Task A:** run container `board-proto` from the prototype, publishing 8080.
  Check: `inspect` State.Running, the port binding, and `curl /api/arrivals` returns JSON with 6 routes.
- **Task B:** stop, remove and recreate it with `--restart unless-stopped` and the name `board-proto`; then edit the
  route list in the bind-mounted file.
  Check: RestartPolicy, and curl shows the learner's added route.

**1. Inside the box: namespaces and cgroups**
- **Learner builds:** sees PID 1 and its own hostname inside, and its cgroup limits in `/sys/fs/cgroup`.
- **Aha:** `--memory 64m` shows up as `memory.max = 67108864`, and a Python script that allocates 200 MB dies with exit
  code 137 and `OOMKilled=true`. The isolation is ordinary Linux features.
- **Task A:** start `boxed` with `--hostname depot-7 --memory 64m --cpus 0.5 --pids-limit 50`.
  Check: `inspect` HostConfig.Memory, NanoCpus and PidsLimit, and `docker exec boxed cat /sys/fs/cgroup/memory.max`.
- **Task B:** run the provided `memhog.py` as `memhog` under a 64 MB limit and record why it died.
  Check: `inspect` OOMKilled true and ExitCode 137; the answer file says "OOM".

**2. Images are layers of files**
- **Learner builds:** pulls, inspects and exports images: `docker history`, `docker save | tar t`, `docker export` of
  a container's root filesystem.
- **Aha:** an image is a stack of tarballs plus a JSON config; a tag is a movable pointer and a digest is not (the
  Bitnami 2025 story).
- **Task A:** write `pins.txt` with `python:3.14-slim@sha256:...` as resolved on this machine.
  Check: compares with `docker image inspect --format '{{index .RepoDigests 0}}'`.
- **Task B:** find which layer of `python:3.14-slim` adds `/usr/local/bin/python3.14` and write its `docker history`
  line.
  Check: recomputes from `docker save` output.

**3. Debugging a container that will not work**
- **Learner builds:** a debugging routine: `ps -a`, exit codes, `logs`, `inspect` (State, Config.Cmd, Env), `exec`,
  `diff`, `events`, and a netshoot container joined to the broken one (`--network container:x --pid container:x`).
- **Aha:** "connection refused" from the host, yet the app works inside. It is listening on 127.0.0.1 *inside* the
  container.
- **Task A:** the planted `board-broken-1` exits with 127 (typo'd entrypoint). Fix it with a corrected `docker run`.
  Check: running, curl ok.
- **Task B:** the planted `board-broken-2` runs but is unreachable. Fix the bind address through the env var the app
  reads.
  Check: curl from a check container on the same network, and the answer file names the cause.

**4. Data that survives: volumes, bind mounts, tmpfs**
- **Learner builds:** `busdb` on `postgres:18-alpine` with the named volume `busdb-data`, seeded with stops; a tmpfs
  `/tmp` for the prototype.
- **Aha:** delete the container and recreate it, and the stops are still there. Then the measured OverlayFS vs volume
  write gap.
- **Task A:** Postgres with the volume; insert the 3 stops from the task.
  Check: `inspect` Mounts type volume; the check removes and recreates the container from the learner's recorded
  command (`run.sh`) and counts rows through `docker exec psql`.
- **Task B:** run `board-proto` with `--read-only` plus `--tmpfs /tmp:size=16m`.
  Check: `inspect` ReadonlyRootfs and Tmpfs; the app still writes its cache file to /tmp.

### Part 2: Building images (chapters 5 to 9)

**5. Your first Dockerfile**
- **Learner builds:** a Dockerfile for the FastAPI `api` (FROM, WORKDIR, COPY, RUN pip, EXPOSE, CMD), and a
  `.dockerignore`. A note says `docker init` would draft this on Docker Desktop, while here the learner writes it.
- **Aha:** the first build sends a 300 MB context (a planted `recordings/` GPS dump plus `.env`); with
  `.dockerignore` it sends a few kB.
- **Task A:** build `busboard-api:0.1`.
  Check: the image exists, and `run-curl /health` returns 200.
- **Task B:** add `.dockerignore`.
  Check: a `plain build` shows the context transfer under 1 MB, and `docker run --rm busboard-api:0.1 test ! -e .env`.

**6. The layer cache: order matters**
- **Learner builds:** reorders the Dockerfile (requirements first), then adds `RUN --mount=type=cache,target=/root/.cache/pip`.
- **Aha:** a one-line code change rebuilt every dependency; after the fix only the last layer rebuilds.
- **Task A:** cache-friendly order.
  Check: the script appends a comment to `app/main.py`, runs a `plain build`, and asserts the pip step is `CACHED` and
  only the COPY of the app ran.
- **Task B:** cache mount.
  Check: `docker build --check` passes; the Dockerfile parse finds `--mount=type=cache`; after a requirements change
  the rebuild reports pip cache hits.

**7. CMD, ENTRYPOINT, PID 1 and signals**
- **Learner builds:** switches shell form to exec form, adds a SIGTERM handler so the `feed` worker finishes the
  current batch, and adds `init: true` / `--init` for the worker that spawns fetch subprocesses.
- **Aha:** `docker stop` was waiting the full 10 seconds every time (exit 137). Now it takes 0.3 s with exit 0. And
  `ps` showed `<defunct>` zombies piling up.
- **Task A:** the API stops cleanly.
  Check: `docker build --check` has no `JSONArgsRecommended`; `time docker stop` is under 2 s; ExitCode is 0 or 143,
  never 137.
- **Task B:** no zombies.
  Check: run the feed image for 20 s, then `docker top` / `ps -o stat` shows 0 processes in state `Z`, and PID 1 is
  `tini` or `docker-init`.

**8. Configuration: ENV, ARG, labels, proxies**
- **Learner builds:** the API reads `DATABASE_URL`, `REDIS_URL` and `BOARD_CITY` from the environment, and a build
  arg `VERSION` feeds an OCI label and `/version`. The lesson shows how this machine's `~/.docker/config.json` proxy
  reaches builds as build args.
- **Aha:** `ARG` values are visible in `docker history`; environment variables are for configuration, never for
  secrets.
- **Task A:** env-driven config with defaults.
  Check: run with `-e BOARD_CITY=Testpur`, and curl shows it.
- **Task B:** `--build-arg VERSION=0.2.0`.
  Check: `inspect` Labels `org.opencontainers.image.version` equals 0.2.0, and curl `/version` returns it.

**9. Multi-stage builds and small images**
- **Learner builds:** a `builder` stage creates a venv (wheels, compilers if needed); `runtime` on `python:3.14-slim`
  copies only the venv and app; a `test` stage runs pytest.
- **Aha:** compare `python:3.14` (about 1.1 GB on disk) with the final image of about 150 MB, which has no compiler.
- **Task A:** final image under the size budget (for example 200 MB uncompressed, tuned on capture) with no compiler.
  Check: `inspect .Size`; `docker run --rm img sh -c 'command -v gcc'` fails.
- **Task B:** `docker build --target test .` passes, and a planted failing test makes it fail.
  Check: runs both.

### Part 3: Many containers (chapters 10 to 14)

**10. Container networking**
- **Learner builds:** network `busnet`, with `db`, `cache` and `api` reaching each other by name. Only the API is
  published, on 127.0.0.1.
- **Aha:** on the default bridge, names do not resolve, while the user-defined network has DNS at 127.0.0.11. Also
  `-p 5432:5432` had opened the database to every interface.
- **Task A:** wire the three containers by name.
  Check: `docker exec api python -c "import socket;socket.getaddrinfo('db',5432)"`; `docker network inspect busnet`
  lists all three.
- **Task B:** publish only the API, on 127.0.0.1.
  Check: `docker port db` and `docker port cache` are empty; `docker port api` is `127.0.0.1:8080`.

**11. Compose: the whole Busboard in one file**
- **Learner builds:** `compose.yaml` with api, feed, db, cache and web, plus volumes; uses
  `up -d`, `ps`, `logs -f`, `exec`, `down` vs `down -v`.
- **Aha:** five long `docker run` commands become one file; project names prefix everything; the board goes live in
  Preview.
- **Task A:** all five services running.
  Check: `docker compose ps --format json` shows 5 running; curl through `web` returns arrivals updated within the
  last 10 s.
- **Task B:** remove `version:`, use named volumes, and publish no database port.
  Check: `cfg` has no `version` warning in `config` output, `.services.db.ports` is empty, and `.volumes` has
  `busdb-data`.

**12. Running is not ready: healthchecks and startup order**
- **Learner builds:** `HEALTHCHECK` in the API Dockerfile (a Python urllib one-liner, since slim has no curl);
  `pg_isready` and `redis-cli ping` healthchecks; `depends_on: service_healthy`; a `migrate` job with
  `service_completed_successfully`.
- **Aha:** the API crash-looped because Postgres was still initialising, and `up --wait` turns that into a clean
  start.
- **Task A:** healthchecks on db, cache and api.
  Check: `docker compose up --wait` succeeds within 90 s, and `inspect` `.State.Health.Status` is healthy for each.
- **Task B:** startup conditions.
  Check: `cfg` has the conditions; the script stops `db`, then checks that api turns `unhealthy` within
  interval × retries plus a margin, and healthy again after db restarts.

**13. Postgres and Redis as real dependencies**
- **Learner builds:** init SQL in `/docker-entrypoint-initdb.d`, a migration for the new route, and Redis with
  `appendonly yes` on a volume.
- **Aha:** the new init script "did nothing". Init scripts only run on an empty data volume, which is why migrations
  exist.
- **Task A:** add route 7 through `migrate`, not init.
  Check: route count is 7 after `down` then `up` (without `-v`).
- **Task B:** Redis persistence.
  Check: `redis-cli CONFIG GET appendonly` returns yes; set a marker key, `docker compose restart cache`, and the key is
  still there.

**14. The development loop: Compose Watch, overrides, profiles, include**
- **Learner builds:** `develop.watch` (`sync` for `app/`, `rebuild` for `requirements.txt`, `sync+restart` for
  `nginx.conf`); `compose.override.yaml` for dev settings; a `tools` profile with `adminer`; `include` of a shared
  `observability.yaml`.
- **Aha:** edit the board's title and Preview changes in about 1 s with no rebuild.
- **Task A:** watch rules.
  Check: `cfg` `.services.api.develop.watch` has the three actions; a live test starts `docker compose watch` in the
  background, edits a file, and curls the change within 15 s.
- **Task B:** profiles and include.
  Check: `docker compose config --services` excludes adminer, includes it with `--profile tools`, and lists the
  included service.

### Part 4: Running it like production (chapters 15 to 19)

**15. Restarts, limits and failure**
- **Learner builds:** restart policies per service; `mem_limit`, `cpus` and `pids_limit`; `docker stats`.
- **Aha:** the planted leak in `feed` gets OOM-killed and restarted, and the board recovers by itself.
- **Task A:** limits on every service.
  Check: `inspect` Memory, NanoCpus and PidsLimit are non-zero for all.
- **Task B:** feed restarts on failure.
  Check: the script kills the main process inside (`docker exec feed kill 1` or the planted crash endpoint); within
  20 s RestartCount has gone up and arrivals update again.

**16. Logs you can use**
- **Learner builds:** JSON structured logs with a request id; the `local` log driver with `max-size` for all services
  through an `x-logging` anchor; `docker logs --since`, `docker events`.
- **Aha:** by default `json-file` keeps logs forever. The lesson shows the file growing under
  `/var/lib/docker/containers/...`.
- **Task A:** JSON logs.
  Check: `docker compose logs api --no-log-prefix` lines parse as JSON with `level`, `msg` and `request_id`.
- **Task B:** rotation.
  Check: `inspect` HostConfig.LogConfig.Type is `local` and max-size is set, on all services.

**17. Locking the container down**
- **Learner builds:**
  - The API runs as uid 10001 with `read_only: true`, tmpfs `/tmp`, `cap_drop: [ALL]` and `no-new-privileges`.
  - nginx switches to `nginxinc/nginx-unprivileged` on 8080.
  - The lesson covers the runc CVEs of 2024 and 2025, and how Sysbox's user namespace protects this very machine.
- **Aha:** being in the `docker` group means being root. The learner reads a root-only file with
  `docker run -v /root:/x alpine cat /x/...`, safely inside Sysbox.
- **Task A:** a hardened api and web that are still healthy.
  Check: `inspect` Config.User non-root, ReadonlyRootfs true, CapDrop contains ALL, SecurityOpt contains
  no-new-privileges, and health is healthy.
- **Task B:** write the contents of the planted root-only `/root/depot-key.txt` to an answer file.
  Check: string match. The lesson ends with "never mount docker.sock into an app".

**18. Secrets without leaks**
- **Learner builds:**
  - Finds the feed's API token in a planted image where it was `rm`'d in a later layer.
  - Rebuilds with `RUN --mount=type=secret,id=feed_token`.
  - Supplies the token at runtime through Compose `secrets:` at `/run/secrets/feed_token`.
- **Aha:** "deleted" files live on in lower layers, and `docker save` exposes them.
- **Task A:** recover the leaked token.
  Check: the answer matches.
- **Task B:** no leak.
  Check: `docker save busboard-feed | tar -xO | grep -c TOKEN` finds 0; `docker history --no-trunc` and `inspect`
  Env have no token; `/run/secrets/feed_token` exists in the running container; the feed is healthy.

**19. Scanning and the supply chain**
- **Learner builds:**
  - Scans with Trivy (`aquasec/trivy:0.77.0` pinned by digest, offline DB baked into the lab image).
  - Builds an SBOM with Syft.
  - Pins the base by digest and changes the base to cut fixable CVEs.
  - Builds with `--sbom=true --provenance=mode=max` on a `docker-container` builder, pushes to a local `registry:3`,
    and inspects the attestations.
  - Covers the Trivy March 2026 compromise (pin tools too), Bitnami, and Docker Hardened Images on `dhi.io`.
- **Aha:** the full `python:3.14` base had many more CVEs than slim, and most went away by changing one line.
- **Task A:** zero fixable CRITICAL and HIGH.
  Check: `trivy image --skip-db-update --offline-scan --severity CRITICAL,HIGH --ignore-unfixed --format json busboard-api:1.0`
  shows 0 results.
- **Task B:** attestations.
  Check: `docker buildx imagetools inspect localhost:5000/busboard-api:1.0 --format '{{json .SBOM}}'` and
  `'{{json .Provenance}}'` are both non-empty.

### Part 5: Shipping (chapters 20 to 23)

**20. Registries, tags and digests**
- **Learner builds:** a local `registry:3`; tags with semver plus git short SHA; push and pull; a tour of the OCI
  manifest, index and config through the registry API. The lesson covers Docker Hub limits (100 or 200 pulls per
  6 h) and the pull-through mirror this machine uses (`docker info` shows it).
- **Aha:** the same digest is the same bytes anywhere, and the mirror is why pulls here are fast and not rate-limited.
- **Task A:** push `busboard-api:1.0.0` and `:sha-<7>`.
  Check: `curl localhost:5000/v2/busboard-api/tags/list`.
- **Task B:** `compose.prod.yaml` references images by digest.
  Check: `cfg -f compose.prod.yaml` image fields match `@sha256:` and equal the registry's digests.

**21. Buildx, Bake and multi-platform**
- **Learner builds:**
  - A `docker-bake.hcl` with targets api, feed and web, a `TAG` variable and a default group.
  - A lint gate with `# check=error=true`.
  - A two-platform build of the `web` image, which is COPY-only on `nginx-unprivileged`, so it needs no emulator.
  - The lesson reads `python:3.14-slim`'s 8-platform index.
- **Aha:** one command builds three images in parallel. A RUN step for another CPU needs an emulator; COPY does not.
- **Task A:** Bake.
  Check: `docker buildx bake --print` JSON has the three targets with the expected tags, and `docker buildx bake` exits 0.
- **Task B:** the web image for amd64 and arm64.
  Check: `docker buildx imagetools inspect localhost:5000/busboard-web:1.0` lists both platforms.

**22. The production Compose file**
- **Learner builds:** prod overrides (merge with `-f` vs `include`), two API replicas behind nginx (Compose DNS
  round-robin), a rolling recreate with `up -d --no-deps api`, a `pg_dump` backup job, and a restore drill into a
  fresh volume.
- **Aha:** scaling the API to two replicas needs no nginx change, because both resolve under one name.
- **Task A:** two replicas.
  Check: `docker compose ps api` shows 2; 20 requests through web return two distinct `X-Served-By` hostnames.
- **Task B:** backup and restore.
  Check: the dump file exists; the script restores it into a scratch Postgres and compares row counts.

**23. Conclusion: ship Busboard 1.0**
- **Learner builds:** the release itself. Learners run a provided `release-check.sh` (the same checks the grader
  uses), fix what fails, then tag 1.0.0. The chapter closes with what they can now do, what Docker does not do
  (orchestration across hosts), and the next course (Kubernetes on `labbox/kube`).
- **Aha:** the learner sees one checklist turn green: the same list a platform team reviews.
- **Task A: the image.** `busboard-api:1.0.0` must pass all of these:
  - under the size budget;
  - non-root;
  - a `HEALTHCHECK`;
  - OCI labels (version, source, revision);
  - no secret strings in any layer;
  - zero fixable CRITICAL or HIGH (offline Trivy);
  - an SBOM attached in the local registry;
  - a base pinned by digest;
  - `docker build --check` clean.
- **Task B: the stack.** `docker compose -f compose.yaml -f compose.prod.yaml up --wait` must be healthy within 90 s,
  and the drill must pass:
  - only `web` published;
  - limits and log rotation on every service;
  - `docker stop` of api under 3 s;
  - db killed, then auto-recovered with the board updating again within 60 s;
  - data intact after `down` and `up`;
  - `restore.sh` restores the latest backup.

### 7.3 What each part ends with

| Part | Chapters | The learner can now | Running project state |
|---|---|---|---|
| Containers are processes | 0 to 4 | Run, inspect, debug and persist any container; explain namespaces, cgroups, layers and digests | Prototype board in one container, Postgres on a volume |
| Building images | 5 to 9 | Write lean, cached, multi-stage Dockerfiles that stop cleanly | `busboard-api` and `busboard-feed` images |
| Many containers | 10 to 14 | Wire services by DNS and run a five-service app with health-gated startup and a fast dev loop | Full Busboard in Compose with live board |
| Running it like production | 15 to 19 | Set limits, restarts, logs, hardening, secrets and scanning | Hardened, scanned images with attestations |
| Shipping | 20 to 23 | Tag, push, bake, scale, back up and release | Busboard 1.0 on a local registry, release checklist green |

---

## 8. LabBox-specific notes for building it

Read from `images/docker/`, `deploy/SYSBOX.md` and the lab-machine design as of 9 December 2026.

### 8.1 What the machine is

- `labbox/docker:v1` on Ubuntu noble runs `docker-ce`, `docker-buildx-plugin` and `docker-compose-plugin` from
  download.docker.com. Inside Sysbox the engine is 29.10.1, so the course matches current Docker.
- The learner is in the docker group. Check containers run as root under Sysbox and call `labbox-machine <cmd>`.
- `daemon.json`:
  - `"features": {"containerd-snapshotter": false}`, so the machine uses the **classic overlay2 image store**, not the
    Engine 29 default.
  - Log rotation (`json-file`, 5m x 2) is preset.
  - Registry mirror `http://mirror:5000`, a shared `registry:3` pull-through cache.
  - Private address pools.

### 8.2 Consequences to design around

1. **Attestations and multi-platform images** cannot be loaded into the overlay2 store with the `docker` driver.
   - Plan chapters 19 and 21 on a `docker-container` builder (it pulls `moby/buildkit` from Hub) pushing to a local
     `registry:3`.
   - Or decide to enable the containerd image store for this course's machine, so learners see the fresh-install
     default. Test that under Sysbox first, since it was switched off for a reason worth recording.
2. **Only Docker Hub is reachable.**
   - No `ghcr.io` (uv's documented image; use `astral/uv`), no `gcr.io` (Google distroless), no `quay.io`, no
     `dhi.io` (which also needs a login). Teach DHI and distroless as reading plus an optional exercise, not a check.
   - Pre-warm the mirror with every course image, pinned by digest:
     - `python:3.14-slim` and `python:3.14`
     - `postgres:18-alpine`, `redis:8-alpine`
     - `nginxinc/nginx-unprivileged`
     - `registry:3`, `moby/buildkit`
     - `aquasec/trivy:0.77.0`, `anchore/syft`
     - `adminer`, `nicolaka/netshoot`, `busybox`, `alpine`, `hello-world`
   - The mirror is what keeps 100 anonymous pulls per 6 hours, shared by every machine on the server's one IP, from
     becoming a problem. Give it `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (200 pulls per 6 h, or a paid plan) before
     launch.
3. **Builds need PyPI.** `pip install` inside `docker build` runs in a build container on the inner engine. Two
   options:
   - **Recommended:** add `pypi` to the lab's `workspace.packages` and write the learner's `~/.docker/config.json`
     `proxies` entry, so every build and container gets `HTTP(S)_PROXY` automatically. Chapter 8 teaches exactly this
     corporate-proxy pattern.
   - **Fallback:** a vendored wheelhouse in the starter (`pip install --no-index --find-links wheels/`), which also
     makes checks deterministic.
   - **Avoid `apt-get` in Dockerfiles**, since Debian mirrors are not reachable. `python:3.14-slim` plus binary wheels
     (`psycopg[binary]`, `redis`, `fastapi`, `uvicorn`) needs none.
4. **Trivy's DB** comes from `mirror.gcr.io` or GHCR, both unreachable.
   - Bake a dated DB snapshot into the lab image (for example `/opt/trivy-cache`) and run with
     `--cache-dir /opt/trivy-cache --skip-db-update --skip-java-db-update --offline-scan`.
   - A frozen DB also keeps CVE counts stable, so checks never flip on their own. Refresh it when the image is rebuilt.
   - Grype needs its DB from grype.anchore.io, so the same applies. Use Syft only for SBOMs.
5. **QEMU (`tonistiigi/binfmt`) needs a privileged container and the host kernel's binfmt_misc.** Under Sysbox this
   is probably unavailable or unsafe. Verify before building. The syllabus avoids it: the arm64 build in chapter 21 is
   COPY-only.
6. **Desktop-only tools:** `docker init`, `docker debug` and Docker Scout (which needs a login and a repository) are
   not used. Each gets a one-paragraph "on Docker Desktop you would also see" note.
7. **Memory:** Postgres (tuned small, as in `postgres-indexing-incident`), Redis, two API replicas, feed, nginx, the
   inner dockerd and a BuildKit container. Give the lab `resources.memory: 2g` and measure on capture.
8. **Disk:** the inner Docker's layers live in `/var/lib/sysbox` on the host and are not yet counted in the 2 GB
   folder quota. The course pulls about 1 GB of images (the full `python:3.14` only in chapter 9, then removed). Add a
   "clean up with `docker system df` / `prune`" step to chapters 9 and 23, which is also a real skill.
9. **Checks:**
   - Use `LABBOX_CHAPTER` so only the chapter's checks run.
   - Build with `--progress=plain` and parse the output.
   - Allow generous margins on timing checks: stop under 2 to 3 s against the 10 s failure; health within interval x
     retries plus 30 s.
   - Label and remove every check container.
   - Never `prune` the learner's images.
10. **Quoted output must be real:** capture every command output in the lesson on the lab image itself, so sizes,
    digests and timings match what the learner sees.

---

## Sources

**Docker documentation and releases**
- Docker Engine 29 release notes: https://docs.docker.com/engine/release-notes/29/
- Engine v29 blog: https://www.docker.com/blog/docker-engine-version-29/
- Deprecated Engine features: https://docs.docker.com/engine/deprecated/
- Compose history: https://docs.docker.com/compose/intro/history/
- Compose releases: https://github.com/docker/compose/releases
- Compose Watch: https://docs.docker.com/compose/how-tos/file-watch/
- Compose startup order: https://docs.docker.com/compose/how-tos/startup-order/
- Compose include: https://docs.docker.com/compose/how-tos/multiple-compose-files/include/ and https://www.docker.com/blog/improve-docker-compose-modularity-with-include/
- Buildx releases: https://github.com/docker/buildx/releases
- BuildKit releases: https://github.com/moby/buildkit/releases
- Build attestations: https://docs.docker.com/build/metadata/attestations/
- Build checks: https://docs.docker.com/build/checks/
- Bake: https://docs.docker.com/build/bake/ and GA: https://www.docker.com/blog/ga-launch-docker-bake/
- Dockerfile reference: https://docs.docker.com/reference/dockerfile/
- Build best practices: https://docs.docker.com/build/building/best-practices/
- docker init: https://docs.docker.com/reference/cli/docker/init/ ; forum: https://forums.docker.com/t/docker-init-command-without-installing-docker-desktop/139847
- Docker Scout: https://docs.docker.com/scout/ and https://docs.docker.com/scout/install/
- Docker Hub pull limits: https://docs.docker.com/docker-hub/usage/pulls/ ; https://www.docker.com/blog/revisiting-docker-hub-policies-prioritizing-developer-experience/
- docker stop: https://docs.docker.com/reference/cli/docker/container/stop/
- Networking: https://docs.docker.com/engine/network/ ; port publishing: https://docs.docker.com/engine/network/port-publishing/
- Logging: https://docs.docker.com/engine/logging/configure/
- Resource constraints: https://docs.docker.com/engine/containers/resource_constraints/
- Rootless: https://docs.docker.com/engine/security/rootless/
- Proxy config: https://docs.docker.com/engine/cli/proxy/
- Docker Hardened Images: https://docs.docker.com/dhi/ , https://docs.docker.com/dhi/get-started/ , https://www.docker.com/blog/docker-hardened-images-for-every-developer/
- Bitnami change: https://www.docker.com/blog/broadcoms-new-bitnami-restrictions-migrate-easily-with-docker/
- Get started workshop: https://docs.docker.com/get-started/workshop/
- Labspaces: https://hub.docker.com/extensions/dockersamples/labspace-extension
- Docker Hub API (image sizes, tags, 9 Dec 2026): https://hub.docker.com/v2/repositories/library/python/tags/3.15-slim (and the same endpoint for the other images listed)

**Other tools and specs**
- OCI image spec releases: https://github.com/opencontainers/image-spec/releases
- runc releases: https://github.com/opencontainers/runc/releases
- Trivy releases: https://github.com/aquasecurity/trivy/releases
- Trivy DB and air gap: https://trivy.dev/docs/dev/configuration/db/
- Grype releases: https://github.com/anchore/grype/releases
- uv in Docker: https://docs.astral.sh/uv/guides/integration/docker/
- tini: https://github.com/krallin/tini

**Security incidents**
- runc November 2025: https://openwall.com/lists/oss-security/2025/11/05/3 ; https://www.cncf.io/blog/2025/11/28/runc-container-breakout-vulnerabilities-a-technical-overview/
- Leaky Vessels: https://labs.snyk.io/resources/leaky-vessels-docker-runc-container-breakout-vulnerabilities/
- Trivy compromise: https://github.com/aquasecurity/trivy/security/advisories/GHSA-69fq-xp46-6x23 ; https://www.aquasec.com/blog/trivy-supply-chain-attack/ ; https://snyk.io/articles/trivy-github-actions-supply-chain-compromise/

**History**
- chroot: https://en.wikipedia.org/wiki/Chroot
- cgroups: https://en.wikipedia.org/wiki/Cgroups
- Linux namespaces: https://en.wikipedia.org/wiki/Linux_namespaces
- Solaris Containers: https://en.wikipedia.org/wiki/Solaris_Containers
- Red Hat history of containers: https://www.redhat.com/en/blog/history-containers
- PyCon 2013 talk: https://pyvideo.org/pycon-us-2013/the-future-of-linux-containers.html ; https://news.ycombinator.com/item?id=5408002 ; https://www.infoq.com/news/2013/03/Docker
- dotCloud renamed: https://www.businesswire.com/news/home/20131029005746/en/dotCloud-Docker ; https://www.infoq.com/news/2013/10/dotcloud-renamed-docker
- Docker 0.9 and libcontainer: https://www.docker.com/blog/docker-0-9-introducing-execution-drivers-and-libcontainer/
- Docker 1.0: https://www.theregister.com/2014/06/09/docker_milestone_release/ ; https://lwn.net/Articles/602596/
- Docker, Inc.: https://en.wikipedia.org/wiki/Docker,_Inc.
- OCI: https://opencontainers.org/about/overview/ ; https://www.docker.com/blog/open-container-project-foundation
- containerd to CNCF: https://www.cncf.io/announcements/2017/03/29/containerd-joins-cloud-native-computing-foundation/ ; graduation: https://www.cncf.io/announcements/2019/02/28/cncf-announces-containerd-graduation/
- Mirantis: https://techcrunch.com/2019/11/13/mirantis-acquires-docker-enterprise/
- Desktop licensing: https://www.docker.com/press-release/docker-updates-product-subscriptions/ ; https://www.theregister.com/2021/08/31/docker_desktop_no_longer_free
- Series C: https://techcrunch.com/2022/03/31/as-docker-gains-momentum-it-hauls-in-105m-series-c-on-2b-valuation
- New CEO: https://www.docker.com/press-release/docker-announces-don-johnson-as-new-ceo-succeeding-scott-johnston/ ; https://www.docker.com/press-release/docker-strengthens-leadership-team-with-appointments-of-mat-velloso-as-cpo-and-vinh-le-as-cfo/
- dockershim removal: https://kubernetes.io/blog/2022/02/17/dockershim-faq

**Value and adoption**
- IBM, Felter et al. 2014: https://www.read.seas.harvard.edu/~kohler/class/cs260r-s19/containerperf14.pdf
- Container startup 2026: https://arxiv.org/html/2602.15214v1
- Big-data comparison: https://arxiv.org/pdf/1807.01842
- Isolation platforms: https://arxiv.org/pdf/2110.11462
- Google Cloud containers vs VMs: https://cloud.google.com/discover/containers-vs-vms
- Go multi-stage: https://github.com/harisheoran/Multi-stage-docker-build-GO-web-server/blob/main/README.md ; https://medium.com/code-beyond/dockerizing-golang-apps-a-step-by-step-guide-to-reducing-docker-image-size-306898e7359e ; https://www.digitalocean.com/community/tutorials/distroless-containers-buildkit
- PayPal: https://www.mirantis.com/cloud-case-studies/paypal/
- MetLife: https://www.slideshare.net/slideshow/modernizing-traditional-applications/104387695 ; https://classcentral.com/course/youtube-metlife-modernizes-traditional-apps-to-reduce-total-costs-by-66-222368
- Siimpl: https://www.docker.com/customer-stories/siimpl/ ; Build Cloud: https://www.docker.com/blog/introducing-docker-build-cloud/
- Netflix Titus: https://infoq.com/presentations/netflix-titus-2018 ; https://www.datacenterknowledge.com/management/netflix-s-container-management-system-is-now-open-source ; https://infoq.com/news/2026/10/netflix-titus-kubernetes-microvm
- Stack Overflow 2025: https://survey.stackoverflow.co/2025/technology/ ; https://byteiota.com/docker-hits-71-adoption-largest-tech-surge-in-2025-survey/ ; 2026: https://www.docker.com/blog/stack-overflow-survey-2026-ai-agent-trust/ ; https://stackoverflow.blog/2026/10/06/the-results-of-the-2026-developer-survey-are-here/
- Docker Hub usage: https://www.docker.com/blog/docker-index-shows-continued-massive-developer-adoption-and-activity-to-build-and-share-apps-with-docker/
- Sysdig 2023: https://www.sysdig.com/press-releases/sysdig-2023-usage-report ; https://sysdig.com/blog/2023-cloud-native-security-usage-report/ ; Sysdig 2025: https://sysdig.com/blog/sysdig-2025-cloud-native-security-and-usage-report ; 2021 report: https://sysdig.com/wp-content/uploads/2021-container-security-and-usage-report.pdf

**Jobs**
- InterviewStack.io: https://interviewstack.io/blog/devops-engineer-skills-companies-want-2026
- Scoutify: https://scoutify.com/jobs/devops-engineer/skills/
- ITJobsWatch Docker: https://www.itjobswatch.co.uk/jobs/uk/docker.do
- India DevOps listings: https://dev.to/irfan1117/devops-salaries-hiring-in-india-2026-what-800-live-job-listings-reveal-4klj
- Bengaluru backend posting: https://scimplify.keka.com/careers/jobdetails/13661
- DCA exam: https://training.mirantis.com/certification/dca-certification-exam/ ; https://kodekloud.com/blog/docker-certification/

**Courses**
- Bret Fisher: https://www.udemy.com/course/docker-mastery/ ; https://www.bretfisher.com/docker-mastery ; https://www.bretfisher.com/swarms-future-and-docker-mastery-updates
- Stephen Grider: https://classcentral.com/course/udemy-docker-and-kubernetes-the-complete-guide-24764 ; https://comidoc.com/udemy/docker-and-kubernetes-the-complete-guide ; https://asafahmadov.gitbook.io/cloud-and-devops/devops-bootcamp/extra/complete-guide-docker-and-kubernetes-from-stephen-grider
- KodeKloud: https://kodekloud.com/courses/docker-for-the-absolute-beginner ; https://kodekloud.com/pricing ; https://www.coursera.org/learn/docker-for-the-absolute-beginner
- IBM on Coursera: https://www.coursera.org/learn/ibm-containers-docker-kubernetes-openshift
- freeCodeCamp: https://www.freecodecamp.org/news/course-on-docker-and-kubernetes/
- TechWorld with Nana: https://classcentral.com/course/youtube-docker-tutorial-for-beginners-full-course-in-3-hours-108867
- Pluralsight / Nigel Poulton: https://www.pluralsight.com/courses/docker-getting-started-2023 ; https://www.pluralsight.com/authors/nigel-poulton ; https://books.apple.com/us/book/docker-deep-dive/id6450788683
- Frontend Masters: https://frontendmasters.com/courses/complete-intro-containers-v2/
- Educative: https://www.educative.io/courses/docker-for-developers
- Linux Foundation LFS253: https://training.linuxfoundation.org/training/containers-fundamentals/
- iximiuz Labs: https://labs.iximiuz.com/pricing ; https://labs.iximiuz.com/docs/learning-materials/challenges
- Mosh: https://codewithmosh.com/p/the-ultimate-docker-course
- Dive into Docker: https://nickjanetakis.com/courses
- Play with Docker: https://www.datacamp.com/tutorial/play-with-docker
- Reddit (via mirror): https://libreddit.winscloud.net/r/docker/comments/1ns5vc3/which_course_should_i_pick_to_learn_docker_from
