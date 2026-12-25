:::step{type=story title="One small library, everywhere"}
On 9 December 2021, a flaw called **Log4Shell** was made public: a small Java logging library, Log4j, would run code sent to
it inside an ordinary log message. Log4j was inside a huge share of the world's Java software, usually not because anyone
chose it, but because something they chose used something that used it. Companies spent weeks answering one question: **is it
in anything we run?** Those who could answer in an hour had a list of every package inside every image. Most did not.

Every image you build carries hundreds of packages you never chose: a Linux distribution, its libraries, Python, and
everything your dependencies depend on. Some of them have **known vulnerabilities**, published with an id (a CVE) and,
sooner or later, a fixed version. Most images in production carry high or critical ones: 87% in Sysdig's 2023 report.

Today you scan Busboard's API for known vulnerabilities, throw out what it carries for nothing, bring the findings that have a fix
to zero, and produce the list the Log4Shell week needed: a **software bill of materials**.

:::mission
Scan the API image with Trivy, find out why it has hundreds of findings, bring the ones that have a fix to zero, then make a
CycloneDX SBOM of the image with Syft.
:::
:::

:::step{type=concept title="Vulnerability scanners"}
A **vulnerability scanner** reads an image's contents (the Debian packages list, Python's installed packages, the
versions of binaries) and compares every package and version with a database of known vulnerabilities: the national
CVE databases, Debian's own security tracker, GitHub's advisories for Python packages, and others.

Customs at a port checks shipping containers without opening every box: an X-ray unit looks through the whole container for what
should not be there. A scanner looks through an image the same way, against a list of known dangers.

:::photo{src="/lesson-images/docker/customs-container-xray.webp" alt="A large white customs truck with an X-ray inspection unit parked on a container port, cranes and stacked containers behind it" credit="Ingolfson" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ACustoms_New_Zealand_Container.jpg"}
A container X-ray inspection unit of New Zealand Customs at the Ports of Auckland.
:::

**Trivy**, from Aqua Security, is one of the most used open-source scanners, and it is installed on this machine (version 0.77.0).
Before a scan it normally fetches the newest version of its database from the internet (1.9 GB on disk). This machine cannot reach
that server, so a copy was downloaded when the machine's image was built, and Trivy is set to use it as it is. A frozen database has
one more advantage here: the same image gives the same answer every time. The numbers in this chapter come from the database of
24 December 2026. New flaws are published every day, so if your machine's image was built later, your numbers are a little higher.

Each finding has:

| Field | Means |
|---|---|
| vulnerability id | `CVE-2025-47273`: the published flaw |
| severity | CRITICAL, HIGH, MEDIUM, LOW: how bad it is if exploited |
| installed version | what the image has |
| status and fixed version | `fixed`, and the first version without the flaw; or `affected`: known, and nobody has published a repaired version yet |

A finding with a fixed version is one you can repair with an update today: `--ignore-unfixed` shows only those. For all the others
there is one way left: do not ship the package.

A scanner only knows **known** flaws in **known** packages. Clean does not mean safe; it means no one has published a
problem with what is inside. That is still the cheapest protection there is.
:::

:::step{type=try title="Scan the API" file="19-supply-chain/api/Dockerfile" line="19-22"}
Open `19-supply-chain/api/Dockerfile`: its runtime stage was switched to the full `python:3.15` image last week, "to
have `ps` for debugging". Build version 1.0 and scan it, HIGH and CRITICAL only. Trivy reads the whole image: give it ten seconds
to two minutes, depending on how busy the machine is.

```bash run
docker ps -q --filter publish=8080 | xargs -r docker rm -f
cd /workspace/19-supply-chain
docker compose build api 2>&1 | grep -E "Image|rror|failed|yaml|invalid"
docker images busboard-api:1.0 --format "{{.Size}}"
trivy image --scanners vuln --severity CRITICAL,HIGH --format json -o scan.json busboard-api:1.0 2>&1 | grep -vE "WARN|Licenses"
python3 count.py scan.json
```

```text
 Image busboard-api:1.0 Building
 Image busboard-api:1.0 Built
1.18GB
2026-12-24T21:05:11Z    INFO    [vuln] Vulnerability scanning is enabled
2026-12-24T21:06:45Z    INFO    Detected OS     family="debian" version="13.8"
2026-12-24T21:06:45Z    INFO    [debian] Detecting vulnerabilities...   os_version="13" pkg_num=472
2026-12-24T21:06:46Z    INFO    Number of language-specific files       num=1
2026-12-24T21:06:46Z    INFO    [python-pkg] Detecting vulnerabilities...
398 findings in 98 packages. With a fix: 1
  setuptools 70.3.0: CVE-2025-47273, fixed in 78.1.1
The packages with the most findings:
   59 linux-libc-dev
    9 imagemagick
    9 imagemagick-7-common
    9 imagemagick-7.q16
    9 libmagickcore-7-arch-config
    9 libmagickcore-7-headers
```

| Part | What it does |
|---|---|
| `--scanners vuln` | look for vulnerabilities only (Trivy can also look for forgotten passwords, which takes longer) |
| `--severity CRITICAL,HIGH` | leave out LOW and MEDIUM |
| `--format json -o scan.json` | the whole report as a file, which programs can read |

`count.py` is a small script in this chapter's folder that counts what is in the report.

Trivy looked at 472 Debian packages (`pkg_num`) and at the Python ones. 98 of them have findings, **398** in all, and only one finding has
a fix. For the other 397, all in Debian packages, there is no repaired version to update to: Debian knows about them and has not
published one. So you cannot update your way out of this. Read the names instead.
`linux-libc-dev` is the Linux kernel's header files. ImageMagick edits pictures: 13 packages of it, with 9 findings each. They are in
the full image so that programs written in C can be compiled there. Busboard compiles nothing at run time, and edits no pictures. The
vulnerabilities are not in Busboard. They are in things that Busboard carries for no reason.
:::

:::step{type=try title="The one finding that has a fix"}
What about the one that has a fix, `setuptools 70.3.0`? It comes with every Python image, the slim one too. Look at it in the smallest
example there is: a clock, an image that only prints the date. This time Trivy shows its own table:

```bash run
mkdir -p /tmp/clock && cd /tmp/clock
printf 'FROM python:3.15-slim\nCMD ["date"]\n' > Dockerfile
docker build -q -t clock:1.0 .
trivy image --scanners vuln --severity CRITICAL,HIGH --ignore-unfixed --quiet clock:1.0
```

```text
sha256:708a9c2342e567c7e544adc94969f8e8a966fcd60273f5999737a10edde8f5ea

Report Summary

┌────────────────────────────────────────────────────────────────────┬────────────┬─────────────────┐
│                               Target                               │    Type    │ Vulnerabilities │
├────────────────────────────────────────────────────────────────────┼────────────┼─────────────────┤
│ clock:1.0 (debian 13.8)                                            │   debian   │        0        │
├────────────────────────────────────────────────────────────────────┼────────────┼─────────────────┤
│ Python                                                             │ python-pkg │        1        │
├────────────────────────────────────────────────────────────────────┼────────────┼─────────────────┤
│ usr/local/lib/python3.15/site-packages/pip-26.3.dist-info/METADATA │ python-pkg │        0        │
└────────────────────────────────────────────────────────────────────┴────────────┴─────────────────┘
Legend:
- '-': Not scanned
- '0': Clean (no security findings detected)


Python (python-pkg)

Total: 1 (HIGH: 1, CRITICAL: 0)

┌────────────┬────────────────┬──────────┬────────┬───────────────────┬───────────────┬────────────────────────────────────────────────────────┐
│  Library   │ Vulnerability  │ Severity │ Status │ Installed Version │ Fixed Version │                         Title                          │
├────────────┼────────────────┼──────────┼────────┼───────────────────┼───────────────┼────────────────────────────────────────────────────────┤
│ setuptools │ CVE-2025-47273 │ HIGH     │ fixed  │ 70.3.0            │ 78.1.1        │ setuptools: Path Traversal Vulnerability in setuptools │
│            │                │          │        │                   │               │ PackageIndex                                           │
│            │                │          │        │                   │               │ https://avd.aquasec.com/nvd/cve-2025-47273             │
└────────────┴────────────────┴──────────┴────────┴───────────────────┴───────────────┴────────────────────────────────────────────────────────┘
```

The summary on top has a line for each place Trivy looked at, with the number of findings. Below comes each finding: the package, the
flaw's id, how bad it is, the version that is there, and the first version without the flaw. (If the table's lines break in your
terminal, make the terminal wider.)

But nobody installed setuptools in this image. Where is it?

```bash run
docker run --rm clock:1.0 pip list
docker run --rm clock:1.0 grep -A3 '"name": "setuptools"' /usr/local/lib/python3.15/site-packages/pip/_vendor/bom.cdx.json
```

```text
Package Version
------- -------
pip     26.3
      "name": "setuptools",
      "purl": "pkg:pypi/setuptools@70.3.0",
      "type": "library",
      "version": "70.3.0"
```

`pip list` does not know it: it is inside **pip**. pip carries its own copies of the packages it needs, a part of setuptools among
them. And it brings a list of them, `bom.cdx.json`, with the name and the version of each. When Trivy finds such a list in an image, it
reads it. (A list like this is called a **software bill of materials**. At the end of this chapter you make one for Busboard.)

pip is a tool for installing packages. A clock that is finished installs nothing, so it does not need pip:

```bash run
cd /tmp/clock
printf 'FROM python:3.15-slim\nRUN pip uninstall --yes pip\nCMD ["date"]\n' > Dockerfile
docker build -q -t clock:1.1 .
trivy image --scanners vuln --severity CRITICAL,HIGH --ignore-unfixed --quiet clock:1.1
docker run --rm clock:1.1
docker images clock --format "{{.Tag}} {{.Size}}"
```

```text
sha256:4533c338c5f0e10a62b03c19f29a60b614fa33fa6e23cf970ac0165de7e00b1d

Report Summary

┌─────────────────────────┬────────┬─────────────────┐
│         Target          │  Type  │ Vulnerabilities │
├─────────────────────────┼────────┼─────────────────┤
│ clock:1.1 (debian 13.8) │ debian │        0        │
└─────────────────────────┴────────┴─────────────────┘
Legend:
- '-': Not scanned
- '0': Clean (no security findings detected)

Thu Dec 24 00:06:49 UTC 2026
1.1 128MB
1.0 123MB
```

pip removed itself, the finding went with it, and the clock still works.

The image did not get smaller, though. It is even 5 MB bigger. A later layer cannot shrink an earlier one (chapter 2): pip's files are
still in the layer below, only no container sees them any more. The 5 MB are compiled Python files, which Python saved while pip ran
for the last time. What counts here is what a running container has, and that no longer includes pip.
:::

:::step{type=task task=zero_high_cves title="Your turn: nothing left that has a fix" file="19-supply-chain/api/Dockerfile" line="19-24"}
Now Busboard's API. When you are done, the runtime stage in `19-supply-chain/api/Dockerfile`:

1. stands on the slim image again (chapter 9);
2. has no pip any more. Careful, this image has two of them: Python's own, and one in the virtual environment, which came along from
   the builder:

```bash run
docker run --rm busboard-api:1.0 ls /usr/local/bin/pip /opt/venv/bin/pip
```

```text
/opt/venv/bin/pip
/usr/local/bin/pip
```

The builder keeps its pip: it installs packages, and it is not shipped. Build the image, scan it, and start Busboard, to see that it
still works:

```bash run
cd /workspace/19-supply-chain
docker compose build api 2>&1 | grep -E "Image|rror|failed|yaml|invalid"
docker images busboard-api:1.0 --format "{{.Size}}"
trivy image --scanners vuln --severity CRITICAL,HIGH --format json -o scan.json busboard-api:1.0 2>&1 | grep -vE "WARN|Licenses"
python3 count.py scan.json
docker compose up -d --wait 2>&1 | grep -E "api-1 +H|rror|failed|yaml|invalid"
curl -sf --retry 5 --retry-all-errors localhost:8080/api/deps
```

```text
 Image busboard-api:1.0 Building
 Image busboard-api:1.0 Built
179MB
2026-12-24T21:07:55Z    INFO    [vuln] Vulnerability scanning is enabled
2026-12-24T21:07:56Z    INFO    Detected OS     family="debian" version="13.8"
2026-12-24T21:07:56Z    INFO    [debian] Detecting vulnerabilities...   os_version="13" pkg_num=88
2026-12-24T21:07:56Z    INFO    Number of language-specific files       num=1
2026-12-24T21:07:56Z    INFO    [python-pkg] Detecting vulnerabilities...
53 findings in 21 packages. With a fix: 0
The packages with the most findings:
    6 libsqlite3-0
    4 bsdutils
    4 libblkid1
    4 liblastlog2-2
    4 libmount1
    4 libsmartcols1
 Container busboard-api-1 Healthy
 Container busboard-api-1 Healthy
{"db":"ok","cache":"ok"}
```

From 398 findings to 53, and none of them has a fix that you left out. The 53 are in the slim image's own packages. They go away when
Debian publishes repairs and you build again on the new base image, which is a good reason to rebuild every week.

The usual slip: **only one of the two pips is gone.** Then `count.py` still shows `setuptools 70.3.0`, because the other pip carries
the same list. Which one a bare `pip` means depends on the place in the Dockerfile: behind the line
`ENV PATH=/opt/venv/bin:$PATH` it is the virtual environment's, in front of it Python's own.

Press **Check**.
:::

:::step{type=concept title="Accepting a risk, on the record"}
Sometimes you decide to live with a finding: the fix is not published yet, or your program never reaches the vulnerable code. Then
you do not ignore it silently. You write it down, in a file that Trivy reads, `.trivyignore`:

```text
# setuptools path traversal in pip's vendored copy: pip is not used at run time.
# Accepted by the platform team on 9 December 2026; review when python:3.15-slim is rebuilt.
CVE-2025-47273
```

The id, the reason, who decided, and when to look again. A reviewer can read and challenge it; an auditor can see it
was a decision, not an oversight. Busboard did not need one today, because removing the tool was better.
:::

:::step{type=history title="Tools are dependencies too"}
In March 2026, Trivy itself was attacked (CVE-2026-33634). Someone who had got hold of its release credentials published a Trivy
program that stole passwords and keys, version 0.69.4. It was online for about three hours on 19 March. On the same day they changed
Trivy's GitHub Action, the ready-made step that many teams put in their build pipelines: 76 of its 77 version tags were moved to
stealing code, and stayed that way for about twelve hours. Three days later two bad images, 0.69.5 and 0.69.6, were on Docker Hub for
about ten hours.

Look at who was hit. Teams that ran "the latest", of course. But also teams that had written down an exact version of the action,
because a **tag can be moved**, and it was. Safe were those who had pinned the image by its digest, or the action by its commit.
(A commit from before April 2025 was not enough: it called a second action by a tag, and that tag had been moved too.) It is
chapter 2's lesson about tags and digests, at its most expensive.

That is why this machine's Trivy is version 0.77.0, and why its file was compared with a SHA-256 checksum, written down beforehand,
before it was installed. Pin your **tools** (scanners, build actions, base images) by checksum, digest or commit, exactly as you pin
your code's dependencies.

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

**Syft** (from Anchore, which also makes the Grype scanner) reads an image and writes its SBOM. You run it from its own image. Take
Busboard's web front as an example, nginx: you did not build that image, so what is in it?

```bash run
mkdir -p /tmp/front && cd /tmp/front
docker pull -q nginxinc/nginx-unprivileged:1.30-alpine; docker pull -q anchore/syft:v1.58.0
docker save nginxinc/nginx-unprivileged:1.30-alpine -o /tmp/front.tar
docker run --rm --user "$(id -u)" --tmpfs /tmp:mode=1777 -e HOME=/tmp -e SYFT_CHECK_FOR_APP_UPDATE=false \
  -v /tmp/front.tar:/in/front.tar:ro -v "$PWD":/out \
  anchore/syft:v1.58.0 docker-archive:/in/front.tar -o cyclonedx-json=/out/front.cdx.json
rm -f /tmp/front.tar
ls -l front.cdx.json
```

```text
docker.io/nginxinc/nginx-unprivileged:1.30-alpine
docker.io/anchore/syft:v1.58.0
-rw-r--r-- 1 learner root 479694 Dec 24 00:08 front.cdx.json
```

| Part | Why |
|---|---|
| `docker save IMAGE -o FILE` | writes the image into one file. Syft reads that file, so it needs no access to Docker at all (chapter 17: whoever has Docker's socket controls the machine) |
| `--user "$(id -u)"` | Syft runs as you, so the file it writes into your folder is yours, not root's |
| `--tmpfs /tmp:mode=1777 -e HOME=/tmp` | scratch space, and a home folder that this user can write to |
| `-e SYFT_CHECK_FOR_APP_UPDATE=false` | do not ask the internet for a newer Syft; this machine cannot reach that server |
| `-v FILE:/in/front.tar:ro`, `docker-archive:/in/front.tar` | the saved image goes in, read-only |
| `-v "$PWD":/out`, `-o cyclonedx-json=/out/front.cdx.json` | the list comes out in this folder, as CycloneDX JSON |

Now play Log4Shell day. Someone announces a flaw in OpenSSL. Is it in the web front, and in which version?

```bash run
cd /tmp/front
grep -o 'pkg:[^?"]*' front.cdx.json | sort -u | grep -E "ssl|/nginx@"
```

```text
pkg:apk/alpine/libssl3@3.5.9-r0
pkg:apk/alpine/nginx@1.30.6-r1
pkg:apk/alpine/ssl_client@1.37.0-r31
```

There it is: `libssl3` is OpenSSL's library, and the web front has version 3.5.9. The answer took a second, instead of a week. Each
package has a **package URL** (purl): its kind, its name and its exact version, written the same way for every ecosystem.
:::

:::step{type=task task=sbom title="Your turn: Busboard's bill of materials" file="19-supply-chain/sbom.sh" line="1-3"}
Write `19-supply-chain/sbom.sh`, so that the same list can be made for Busboard's API at every release. After `bash sbom.sh`:

- `sbom.cdx.json` in this folder says what `busboard-api:1.0` contains, as CycloneDX JSON, written by Syft v1.58.0. The script names
  that version (or its digest), not `latest`: what happened to Trivy can happen to Syft;
- Syft has read a saved copy of the image, and never got Docker's socket;
- the file is yours, and the saved copy is deleted.

Run it, and look at what it found:

```bash run
cd /workspace/19-supply-chain
bash sbom.sh
ls -l sbom.cdx.json
python3 -c "import json; d = json.load(open('sbom.cdx.json')); print(d['bomFormat'], d['specVersion'], len(d['components']), 'entries')"
grep -o 'pkg:[^?"]*' sbom.cdx.json | sort -u | grep -E "fastapi|uvicorn|pydantic@|psycopg|/openssl@|/libc6@|/pip@"
```

```text
-rw-r--r-- 1 learner root 1020902 Dec 24 00:08 sbom.cdx.json
CycloneDX 1.7 2798 entries
pkg:deb/debian/libc6@2.41-12%2Bdeb13u6
pkg:deb/debian/openssl@3.5.10-1~deb13u1
pkg:pypi/fastapi@0.168.4
pkg:pypi/psycopg-binary@3.3.11
pkg:pypi/psycopg@3.3.11
pkg:pypi/pydantic@2.14.4
pkg:pypi/uvicorn@0.58.0
```

Most of the entries are single files. 105 are packages, from the C library to FastAPI. `pip` is not in the list: the SBOM describes the
image as it ships.

The usual slip: **a list of the wrong image.** The SBOM belongs to one build. Build the image again after the SBOM was made, and the
list is old. So a release makes both, one after the other, and keeps them together. Check runs your `sbom.sh` once more, and reads the
list that it writes.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Trivy reports zero fixable HIGH and CRITICAL findings for an image. What does that tell you?
:::
- [x] Nothing in it has a known serious flaw that an update would repair
- [ ] The image has no vulnerabilities that anyone could use
- [ ] The program that runs in it has no serious bugs in its own code
:::explain
Scanners know published flaws in known packages. They do not see bugs in your own code, flaws nobody has reported, or
anything newer than their database. Scan again when the database updates: an image that was clean last month may not
be today.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why did changing the runtime base from `python:3.15` to `python:3.15-slim` take away more than 300 findings?
:::
- [ ] Debian has already repaired the packages of the slim image
- [x] Most of those packages are not in the slim image
- [ ] Trivy skips packages that are never used at run time
:::explain
Slim leaves out the compilers, header files and picture tools that the full image carries for building software, and their
vulnerabilities stay away with them. The cheapest vulnerability to fix is the one in a package you do not ship. Smaller bases still
(distroless images, Docker Hardened Images) cut findings further for the same reason.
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
- cut findings by shipping less: a slim base, and no tools like pip in the image that runs;
- record an accepted risk in `.trivyignore`, with a reason and a date;
- tell why tools must be pinned too, and why a tag is not a pin (the attack on Trivy in March 2026);
- make a CycloneDX SBOM with Syft from a saved image, and search it for a package.

Part 4 is done: Busboard is limited, self-healing, logged, locked down, free of leaked secrets and of known fixable
vulnerabilities. Next, Part 5 and chapter 20: shipping. Registries, tags and digests, and a registry of your own.
:::
