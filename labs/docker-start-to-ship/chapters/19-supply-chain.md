:::step{type=story title="Five years ago today"}
On 9 December 2021, exactly five years before this lesson was written, a flaw called **Log4Shell** was made public: a
small Java logging library, Log4j, would run code sent to it inside an ordinary log message. Log4j was inside a huge
share of the world's Java software, usually not because anyone chose it, but because something they chose used
something that used it. Companies spent weeks answering one question: **is it in anything we run?** Those who could
answer in an hour had a list of every package inside every image. Most did not.

Every image you build carries hundreds of packages you never chose: a Linux distribution, its libraries, Python, and
everything your dependencies depend on. Some of them have **known vulnerabilities**, published with an id (a CVE) and,
usually, a fixed version. Industry surveys keep finding the same picture: most images in production carry high or
critical vulnerabilities (87% in Sysdig's 2023 report), and most of those already have a fix that nobody applied.

Today you scan Busboard's API for known vulnerabilities, cut them to zero where a fix exists, and produce the list
the Log4Shell week needed: a **software bill of materials**.

:::mission
Scan the API image with Trivy, find why it has hundreds of findings, get the fixable HIGH and CRITICAL ones to zero,
then generate a CycloneDX SBOM of the image with Syft.
:::
:::

:::step{type=concept title="Vulnerability scanners"}
A **vulnerability scanner** reads an image's contents (the Debian packages list, Python's installed packages, the
versions of binaries) and compares every package and version with a database of known vulnerabilities: the national
CVE databases, Debian's own security tracker, GitHub's advisories for Python packages, and others.

Customs at a port checks shipping containers without opening every box: an X-ray unit looks through the whole container for what should not be there. A scanner looks through an image the same way, against a list of known dangers.

:::photo{src="/lesson-images/docker/customs-container-xray.webp" alt="A large white customs truck with an X-ray inspection unit parked on a container port, cranes and stacked containers behind it" credit="Ingolfson" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ACustoms_New_Zealand_Container.jpg"}
A container X-ray inspection unit of New Zealand Customs at the Ports of Auckland.
:::

**Trivy**, from Aqua Security, is the most used open-source one, and it is installed on this machine (version 0.77.0).
It normally downloads its database (1.9 GB on disk) from the internet before each scan. This machine cannot reach
that server, so a copy was downloaded when the machine's image was built, and Trivy is set to use it as it is. A
frozen database has one more advantage here: the same image gives the same answer every time, until the database is
updated.

Each finding has:

| Field | Means |
|---|---|
| vulnerability id | `CVE-2025-47273`: the published flaw |
| severity | CRITICAL, HIGH, MEDIUM, LOW: how bad it is if exploited |
| installed version | what the image has |
| fixed version | the first version without the flaw, or none yet |

Findings with a fixed version are the ones you can act on today: `--ignore-unfixed` shows only those.

A scanner only knows **known** flaws in **known** packages. Clean does not mean safe; it means no one has published a
problem with what is inside. That is still the cheapest protection there is.
:::

:::step{type=try title="Scan the API" file="19-supply-chain/api/Dockerfile" line="19-22"}
Open `19-supply-chain/api/Dockerfile`: its runtime stage was switched to the full `python:3.15` image last week, "to
have `ps` for debugging". Build version 1.0 and scan it, HIGH and CRITICAL only:

```bash run
cd /workspace/19-supply-chain
docker compose build -q api 2>&1 | tail -1; docker images busboard-api:1.0 --format "{{.Size}}"
time trivy image --severity CRITICAL,HIGH --quiet busboard-api:1.0 2>&1 | grep -E "^Total|Report Summary"
```

```text
 Image busboard-api:1.0 Built 
1.19GB
Report Summary
Total: 484 (HIGH: 478, CRITICAL: 6)
Total: 1 (HIGH: 1, CRITICAL: 0)

real	0m6.747s
```

**485** findings: 484 in the Debian packages of the full image, 1 in Python's packages. And how many have a fix
available today?

```bash run
trivy image --severity CRITICAL,HIGH --ignore-unfixed --quiet --format json busboard-api:1.0 | python3 -c "import sys,json; v=[x for r in json.load(sys.stdin).get('Results',[]) for x in (r.get('Vulnerabilities') or [])]; print(len(v), 'fixable HIGH or CRITICAL'); print(sorted({x['PkgName'] for x in v})[:8])"
```

```text
162 fixable HIGH or CRITICAL
['linux-libc-dev', 'setuptools']
```

162 you could fix, almost all in `linux-libc-dev`: the Linux kernel's header files, which are in the full image so
that C programs can be compiled. Busboard compiles nothing at run time. The vulnerability is not in Busboard; it is
in something Busboard carries for no reason.
:::

:::step{type=task task=zero_high_cves title="Your turn: zero fixable HIGH and CRITICAL" file="19-supply-chain/api/Dockerfile" line="19-23"}
1. In `19-supply-chain/api/Dockerfile`, put the runtime stage back on `python:3.15-slim` (chapter 9's whole point).
   Rebuild and scan with `--ignore-unfixed`. You will find one finding left:

```text
Python (python-pkg)
===================
Total: 1 (HIGH: 1, CRITICAL: 0)
│ setuptools │ CVE-2025-47273 │ HIGH     │ fixed  │ 70.3.0            │ 78.1.1        │ setuptools: Path Traversal Vulnerability in setuptools │
```

2. Where is setuptools 70.3.0? There is no such package installed. Look inside **pip**:

```bash run
docker run --rm busboard-api:1.0 sh -c "grep -i setuptools /usr/local/lib/python3.15/site-packages/pip/_vendor/vendor.txt"
```

```text
setuptools==70.3.0
```

pip carries ("vendors") its own copy of part of setuptools, and Trivy reads pip's list. pip is a tool for installing
packages: the builder stage needs it, the running API never does.

3. In the runtime stage, right after `COPY --from=builder /opt/venv /opt/venv`, remove pip from both Pythons (the
   image's own and the virtual environment's):

```dockerfile
RUN pip uninstall --yes --quiet pip && /opt/venv/bin/python -m pip uninstall --yes --quiet pip
```

Rebuild, rescan, and check the API still works:

```bash run
docker compose build -q api 2>&1 | tail -1; docker images busboard-api:1.0 --format "{{.Size}}"
trivy image --severity CRITICAL,HIGH --ignore-unfixed --quiet busboard-api:1.0 2>&1 | grep -E "Total|Clean|setuptools" | head -4
docker compose up -d --wait api >/dev/null 2>&1; docker compose ps --format "{{.Service}} {{.Status}}" | grep api
```

```text
 Image busboard-api:1.0 Built 
203MB
- '0': Clean (no security findings detected)
api Up 5 seconds (healthy)
```

**Clean**, and healthy. From 162 fixable findings to 0 with one changed line and one removed tool. (The image is 5 MB
bigger than without the uninstall: removing files in a later layer adds whiteouts, it never shrinks the layer below,
as chapter 18 showed. Removing pip in a stage that copies only what it needs would avoid even that.)

The usual slip: **trivy says the image cannot be found.** Trivy scans the image by its exact name; build it first
(`docker compose build api`) and scan `busboard-api:1.0`.

Press **Check**.
:::

:::step{type=concept title="Accepting a risk, on the record"}
Sometimes a finding cannot be fixed by you: it is in the base image and the fix is not released yet, or the vulnerable
code is never reached by your program. Then you do not ignore it silently. Trivy reads a `.trivyignore` file:

```text
# setuptools path traversal in pip's vendored copy: pip is not used at run time.
# Accepted by the platform team on 9 December 2026; review when python:3.15-slim is rebuilt.
CVE-2025-47273
```

The id, the reason, who decided, and when to look again. A reviewer can read and challenge it; an auditor can see it
was a decision, not an oversight. Busboard did not need one today, because removing the tool was better.
:::

:::step{type=history title="Tools are dependencies too"}
In March 2026, Trivy itself was attacked. For about twelve hours on 19 and 20 March, someone who had gained access to
its release process published a Trivy binary (version 0.69.4) and rewrote 75 of the 76 version tags of its GitHub
Action to carry code that stole credentials from the build machines that ran it (CVE-2026-33634). Teams that pinned
Trivy to an exact, checked version were safe; teams that ran "the latest" were not.

That is why this machine's Trivy is version 0.77.0, downloaded once, and checked against its published SHA-256
checksum before it was installed. The same week's lesson for every team: pin your **tools** (scanners, build actions,
base images) by version and checksum or digest, exactly as you pin your code's dependencies (chapter 2).

:::solved
**Trust, but pin.** A supply chain is only as safe as its least checked link, and the scanner is a link.
:::
:::

:::step{type=concept title="A software bill of materials"}
A **software bill of materials** (SBOM) is the full list of what an image contains: every package, its version, its
source and its license, in a standard format that tools can read. Two formats are common: **SPDX** (started at the
Linux Foundation in 2010) and **CycloneDX** (from the OWASP security community, 2017). After Log4Shell, and a US
executive order of May 2021 that called for SBOMs from software sold to the US government, SBOMs became normal in
release pipelines.

**Syft** (from Anchore, which also makes the Grype scanner) reads an image and writes its SBOM. Run it from its own
image, on a saved copy of Busboard's image, so it needs no access to the Docker socket at all (chapter 17):

```bash
docker save busboard-api:1.0 -o /tmp/busboard-api.tar
docker run --rm --user "$(id -u)" --tmpfs /tmp:mode=1777 -e HOME=/tmp -v /tmp/busboard-api.tar:/in/api.tar:ro \
  -v "$PWD":/out anchore/syft:v1.57.2 docker-archive:/in/api.tar -o cyclonedx-json=/out/sbom.cdx.json
```

| Part | Why |
|---|---|
| `--user "$(id -u)"` | runs Syft as you, so the file it writes in your folder is yours, not root's |
| `--tmpfs /tmp:mode=1777 -e HOME=/tmp` | Syft needs scratch space and a home folder it can write as that user |
| `docker-archive:/in/api.tar` | read the saved image file, no engine needed |
| `-o cyclonedx-json=/out/sbom.cdx.json` | write CycloneDX JSON into your folder |
:::

:::step{type=task task=sbom title="Your turn: Busboard's bill of materials" file="19-supply-chain/sbom.sh" line="1-3"}
In `19-supply-chain/sbom.sh`, replace the TODO lines with the three commands above (save, run Syft, then
`rm -f /tmp/busboard-api.tar`), and run it. Read what it found:

```bash run
cd /workspace/19-supply-chain && time bash sbom.sh 2>&1 | tail -3; ls -la sbom.cdx.json
python3 -c "import json; d=json.load(open('sbom.cdx.json')); c=d['components']; print(d['bomFormat'], d['specVersion'], len(c), 'components'); [print(x['name'], x.get('version'), x.get('purl','')[:50]) for x in c if x['name'] in ('fastapi','uvicorn','pydantic','psycopg-binary','openssl','libc6','pip')]"
```

```text
real	0m2.384s
-rw-r--r-- 1 learner root 1020766 Dec  9 06:00 sbom.cdx.json
CycloneDX 1.7 2798 components
fastapi 0.166.0 pkg:pypi/fastapi@0.166.0
libc6 2.41-12+deb13u6 pkg:deb/debian/libc6@2.41-12%2Bdeb13u6?arch=amd64&
openssl 3.5.10-1~deb13u1 pkg:deb/debian/openssl@3.5.10-1~deb13u1?arch=amd64
psycopg-binary 3.3.10 pkg:pypi/psycopg-binary@3.3.10
pydantic 2.14.4 pkg:pypi/pydantic@2.14.4
uvicorn 0.56.0 pkg:pypi/uvicorn@0.56.0
```

2,798 entries (packages and the files that belong to them), from the C library to FastAPI, each with a **package URL**
(`purl`) that names it exactly across ecosystems. `pip` is not in the list: the SBOM describes the image as it ships.
The next time a Log4Shell happens, `grep` in this file answers "are we affected?" in a second.

The usual slip: **the Docker socket instead of a saved image.** Syft can read images through `/var/run/docker.sock`,
but mounting the socket gives Syft (and any flaw in it) control of the engine. A saved file gives it nothing but the
image.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Trivy reports zero fixable HIGH and CRITICAL findings for an image. What does that tell you?
:::
- [ ] The image has no vulnerabilities
- [x] No package in it has a known, published HIGH or CRITICAL flaw with a released fix, according to the database used for the scan
- [ ] The program in it has no bugs
:::explain
Scanners know published flaws in known packages. They do not see bugs in your own code, flaws nobody has reported, or
anything newer than their database. Scan again when the database updates: an image that was clean last month may not
be today.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why did changing the runtime base from `python:3.15` to `python:3.15-slim` remove over 150 fixable findings?
:::
- [ ] Slim images are patched more often
- [x] Slim leaves out the compilers, headers and libraries the full image carries for building software, so their vulnerabilities leave too
- [ ] Trivy does not scan slim images
:::explain
The cheapest vulnerability to fix is the one in a package you do not ship. Smaller bases (slim, then distroless or
Docker Hardened Images) cut findings further for the same reason.
:::
:::

:::step{type=deep-dive title="Go deeper: attestations, signing and keeping scans current"}
**Attestations.** BuildKit can attach an SBOM and a **provenance** record (what was built, from which source, by which
builder) to an image when it is pushed: `docker buildx build --sbom=true --provenance=mode=max --push`. This machine's
Docker uses the classic image store, which cannot hold attestations; a `docker-container` builder (chapter 21) or the
containerd image store can. Registries then serve the SBOM next to the image.

**Signing.** Sigstore's `cosign` signs images (often with short-lived keys tied to a CI identity) so a server can refuse
any image that was not built by your pipeline.

**Scanning in CI.** `trivy image --exit-code 1 --severity CRITICAL,HIGH --ignore-unfixed IMAGE` fails a pipeline when a
fixable serious finding appears. Run it on every build, and again on a schedule for images already running: new
vulnerabilities are published every day against old packages.

**Other scanners.** Grype (Anchore) works from Syft's SBOMs; Docker Scout (in Docker Desktop and Docker Hub) and the
cloud registries scan on push. Different databases disagree a little; pick one, pin it, and use it consistently.
:::

:::step{type=recap}
You can now:

- explain what a vulnerability scanner compares, and what a clean result does and does not mean;
- scan an image with Trivy, read severities and fixed versions, and show only what can be fixed;
- cut findings by shipping less: a slim base, and no build tools like pip in the runtime image;
- record an accepted risk in `.trivyignore`, with a reason and a date;
- tell why tools must be pinned too (the Trivy compromise of March 2026);
- produce a CycloneDX SBOM with Syft from a saved image, without the Docker socket.

Part 4 is done: Busboard is limited, self-healing, logged, locked down, free of leaked secrets and of known fixable
vulnerabilities. Next, Part 5 and chapter 20: shipping. Registries, tags and digests, and a registry of your own.
:::
