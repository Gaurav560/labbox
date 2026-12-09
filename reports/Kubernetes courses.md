# A hands-on Kubernetes course for LabBox: research and syllabus

Research date: **9 December 2026**. Versions come from kubernetes.io, docs.k3s.io, the GitHub release APIs and the
Docker Hub API on that day. Course figures come from course pages or aggregators, as marked. Every claim about what
works on a LabBox machine was **tested on `labbox/kube:v1` under Sysbox on this laptop on 9 December 2026** (section
8.1); everything else is sourced (list at the end).

## Summary

Kubernetes training is a crowded market, but almost all of it is either video or exam drill. The best sellers are
Mumshad Mannambeth's CKA course on Udemy (4.7 from about 88,000 ratings, about 412,000 students, per a mirror of the
listing) and KodeKloud's own CKA course (26 h of video, 306 lessons, labs upgraded to Kubernetes 1.35 in April 2026).
The Linux Foundation sells LFS258 and LFD259 at $299 each, and its free LFS158 runs 15 to 20 hours. Killercoda and
killer.sh give exam-style scenarios. iximiuz Labs gives real multi-node playgrounds for $48 a year. Kubernetes the Hard
Way is still pinned to Kubernetes 1.32. None of them takes **one realistic multi-service app from Docker Compose to a
production-grade release** on a cluster that keeps its state between sessions and checks the learner's real result.
That is the opening for LabBox: Busboard, which learners already shipped with Compose in "Docker from zero to ship",
moves to Kubernetes.

The field changed a lot in 2025 and 2026, so older courses are now partly wrong:

- **Ingress NGINX was retired in March 2026.** Its repository is archived, and the last release was on 19 March 2026.
  The Ingress API itself is frozen, and the project recommends Gateway API.
- **Sidecar containers went GA in 1.33**, and in-place pod resize became stable in 1.35.
- **MutatingAdmissionPolicy went GA in 1.36**, alongside ValidatingAdmissionPolicy (GA in 1.30).
- **The kubelet refuses cgroup v1 by default since 1.35.**
- **The CKA syllabus added Helm, Kustomize, Gateway API, CRDs and operators** on 18 February 2025.

The current version is **1.37.4 (8 December 2026)**. The supported minors are 1.35 to 1.37.

The LabBox machine (k3s v1.37.3 on the machine's own Docker 29.10.1, under Sysbox) runs these well. Tested on
9 December:

- NetworkPolicy is **enforced** by k3s's embedded kube-router controller.
- Native sidecars, in-place resize, OOMKilled, Pod Security Admission, ValidatingAdmissionPolicy, ephemeral debug
  containers, local-path PVCs, NodePort and ServiceLB all work.
- A PodDisruptionBudget blocks `kubectl drain`.
- Gateway API works through Traefik, and metrics-server works from Docker Hub images.

Three fixes are needed in the image:

1. **`kubectl port-forward` fails: "socat not found".** Add `socat` to `labbox/kube`; with it, port-forward worked.
2. **The node reports the host's 16 CPUs and 15 GiB, not the machine's 2 GiB.** Set kubelet `system-reserved` at
   start. With it, allocatable became 1.5 GiB and a 2 GiB pod went Pending with "Insufficient memory".
3. **Protect k3s from the machine's own OOM killer.**

The recommended course is **25 chapters (0 to 24), 50 tasks, five parts of five chapters**. It ends with "Busboard 1.0
on Kubernetes", a release checklist plus a failure drill. Every task is checkable with `kubectl ... -o json`,
`rollout status`, `auth can-i`, the eviction API, in-cluster check pods and curls to NodePorts.

---

## 1. Existing Kubernetes courses

### 1.1 The field at a glance

| Course | Platform | Length | Price | Hands-on? | Topics and notes |
|---|---|---|---|---|---|
| Kubernetes Basics (official tutorial) | kubernetes.io | 6 short modules (create cluster, deploy, explore, expose, scale, update) | Free | **On your own machine:** "This tutorial assumes that you have already installed `minikube`"; no in-browser terminal | Very basic. The wider Tutorials section has good single topics (sidecars, StatefulSet basics, Pod Security Standards, admission policies, swap, DRA) but no running project. |
| Introduction to Kubernetes (LFS158) | Linux Foundation / edX | 15 to 20 h, 17 chapters | **Free** | Labs on Minikube, your machine | Architecture, Minikube, building blocks, authn/authz/admission, Services, volumes, ConfigMaps/Secrets, Ingress. Rated 4.6. Page modified 28 May 2026. |
| Kubernetes for Developers (LFD259) | Linux Foundation | 35 h, 8 chapters | **$299**; $625 with THRIVE-ONE and the CKAD exam | "Access to a Linux server or Linux desktop/laptop is required", plus a cloud account or VirtualBox | Build, design, deployment configuration, security, exposing apps, troubleshooting. A forum post lists errors: an "Ambassador" that should be a sidecar, hostPath called a storage class, the deprecated PV "recycle" option, Docker shown as the node runtime. |
| Kubernetes Fundamentals (LFS258) | Linux Foundation | 35 h, 17 chapters | **$299**; $625 with THRIVE-ONE and CKA | **In-browser hosted lab environment** (or your own cloud/VirtualBox) | Install and configure, API objects, Deployments, Helm and Kustomize, volumes, Services, Ingress, scheduling, troubleshooting, CRDs, security, HA; mentions Gateway API. Page modified 25 Nov 2026. |
| Certified Kubernetes Administrator (KodeKloud) | KodeKloud | **26.1 h video**, 306 lessons, 17 modules, 3 mock exams | Subscription | Yes: browser labs with checks | kubeadm, scheduling, networking, storage, security, troubleshooting, Helm and Kustomize. **Labs upgraded to Kubernetes 1.35 on 10 April 2026; videos last updated 11 September 2025.** |
| CKA with Practice Tests (Mumshad Mannambeth) | Udemy (labs on KodeKloud) | Video plus KodeKloud labs | Udemy pricing | Labs and mock exams | **4.7 from 88,357 ratings, 411,708 students, updated 12/2025** (third-party mirror of the listing; Udemy blocks fetching). The best-known CKA course. |
| Kubernetes for the Absolute Beginners: Hands-on (Mumshad) | Udemy, also Coursera | Coursera edition about 14 h, 9 modules, 7 labs | Udemy pricing; Coursera Plus | Labs | Udemy: about 4.6 from about 95,800 ratings (Class Central snapshot). Coursera: 4.7 from 70 reviews, 12,867 enrolled. |
| Docker and Kubernetes: The Complete Guide (Stephen Grider) | Udemy | About 22 h | Udemy pricing | Follow-along | 4.65 to 4.7 from about 60,000 ratings, about 322,600 students, updated July 2025. Kubernetes part runs locally and then on Google Cloud. Students' notes show it built on the community ingress-nginx controller, retired in March 2026. CI via Travis and Elastic Beanstalk is dated. |
| Kubernetes Mastery (Bret Fisher with Jérôme Petazzoni) | Udemy | About 8 h | Udemy pricing | Assignments on your own cluster | 4.5 from about 4,700 ratings, about 32,700 students, **last updated January 2024**. |
| Getting Started with Google Kubernetes Engine | Coursera (Google Cloud) | About 6 h, 6 modules | Coursera Plus | **Four 60-minute Qwiklabs labs** | GKE Autopilot vs Standard, kubectl. 4.5 from 3,716 reviews, about 129,300 learners. Cloud-specific. |
| Introduction to Containers w/ Docker, Kubernetes & OpenShift (IBM) | Coursera | About 2 weeks at 10 h/week | Free to audit | IBM Skills Network labs | 4.4 from 1,069 reviews (from our Docker research). Kubernetes is one third of it. |
| Getting Started with Kubernetes (Nigel Poulton) | Pluralsight | 2.5 to 3 h (listings disagree) | Subscription | Video | Last updated July 2023. |
| Kubernetes Tutorial for Beginners (TechWorld with Nana) | YouTube | About 3 h 37 min, November 2020 | Free | Follow-along on Minikube | Components, kubectl, YAML, namespaces, Ingress, Helm, volumes, StatefulSets. The usual free first video; six years old. |
| iximiuz Labs (Ivan Velichko) | labs.iximiuz.com | Courses, tutorials, 200+ challenges (Linux, containers, Kubernetes, networking) | Free: 1 playground, **1 h/day**, 2 CPU / 4 GB, ephemeral disk. Complete Bundle **$48/year** or **$144 lifetime** (60% regional discount; lifetime offer ends 31 Dec 2026) | **Yes: real VMs, auto-checked challenges** | Multi-node kubeadm and k3s playgrounds, single-node k0s/k3s; "Kubernetes the (Very) Hard Way" course. Deep, bite-sized; no single growing app. |
| Killercoda / killer.sh (Kim Wüstkamp) | killercoda.com | Scenarios | FREE (all free scenarios; short sessions), PLUS (4 h sessions, 3 at once), COURSE (CKA, CKAD, CNPE, CKNE courses) | Yes: browser scenarios | killer.sh, the exam simulator, comes with every CKA/CKAD registration: two sessions, 36 h each. Exam takers call it denser than the real exam. |
| Kubernetes the Hard Way (Kelsey Hightower) | GitHub | 13 labs | Free | Your own 4 machines (jumpbox, 1 control plane, 2 workers) | Certificates, etcd, control plane, workers, pod routes by hand. **51,000 stars, pinned to Kubernetes v1.32.x** (five minors behind). First commit 7 July 2016. |
| LearnKube (formerly Learnk8s) | learnkube.com | 2-day and 4-day instructor-led | **$1,499** (2 days online); **$2,798** or GBP/EUR 2,400 (4 days) | 60% hands-on, cloud workstation per delegate | Helm/Kustomize, kubeadm, networking, scheduling, storage, autoscaling, security. Its free troubleshooting flowchart (May 2024) is the best-known debugging guide. |

### 1.2 What learners praise and complain about

Reddit could not be fetched directly. The evidence below comes from exam reports on dev.to, Medium and the KodeKloud
and Linux Foundation forums, plus course pages.

- **Praised:**
  - KodeKloud's labs and mock exams ("the extra KodeKloud labs were what made the exam manageable", January 2026 CKA
    report).
  - killer.sh's detailed solutions.
  - Browser labs with no setup.
  - The free LFS158 and Nana videos as a first overview.
- **Complaints:**
  - **Material falls behind the exam.** The February 2025 CKA change added Helm, Kustomize, Gateway API, CRDs and
    extension interfaces. Candidates in 2026 say the new content was "about half the exam" and that pre-revision
    reports understate its difficulty. KodeKloud forum posts show Gateway API was added to the course only after the
    exam change.
  - **Errors and dated concepts in paid courses:**
    - LFD259 forum thread (sidecar vs ambassador, PV recycle, Docker as runtime).
    - Kubernetes the Hard Way on 1.32.
    - Grider's course on ingress-nginx.
    - Nana's main video from 2020.
  - **Time-boxed sandboxes:** iximiuz free 1 h/day, short Killercoda sessions, killer.sh 36 h.
  - **Exam drill without a system.** CKA/CKAD practice is a list of unrelated one-minute tasks ("create a pod named x").
    Nobody runs a real app through outages, rollouts and releases.
- **The gap:** no course grows one realistic multi-service app on one persistent cluster, from Compose to a checked
  release, while also covering the 2025/2026 exam topics.

---

## 2. Kubernetes as of December 2026

### 2.1 Versions on 9 December 2026

| Component | Version | Notes |
|---|---|---|
| Kubernetes | **1.37.4** (8 Dec 2026); 1.36.8; 1.35.12 | Supported minors 1.35 to 1.37. EOL: 1.35 on 28 Feb 2027, 1.36 on 28 Jun 2027, 1.37 on 28 Oct 2027. 1.34 went EOL 27 Oct 2026. About one year of patch support per minor. |
| Release cadence | Three minors a year | 1.33 on 23 Apr 2025, 1.35 on 17 Dec 2025, 1.36 "Haru" on 22 Apr 2026, 1.37 "Garhwal" on 26 Aug 2026. 1.38 in planning. |
| k3s | **v1.37.3+k3s1** (2 Dec 2026) | Embeds containerd 2.3.7, runc 1.5.3, Flannel 0.28.11, CoreDNS 1.15.0, Traefik 3.7.19, metrics-server 0.9.1, local-path-provisioner 0.0.37, helm-controller 0.17.11, Gateway API CRD chart 1.7.1, kine 0.17.8 with SQLite 3.54.1. One patch behind upstream 1.37.4: fine for a course, but rebuild the image when k3s ships 1.37.4. |
| kubectl | v1.37.3 | Embeds Kustomize v5.8.1 (upstream kustomize 5.8.3). |
| Helm | **4.3.3** (6 Dec 2026); 3.22.2 still patched | Helm 4.0.0 shipped 12 Nov 2025: Wasm plugins, server-side apply, kstatus-based waiting, reproducible chart archives. Chart apiVersion v2 still works. |
| Gateway API | **v1.7.0** (29 Oct 2026) | v1.0 GA was October 2023. |
| Traefik | 3.8.1 upstream; 3.7.19 in k3s | |
| ingress-nginx | **Archived**; last release controller-v1.15.1, 19 Mar 2026 | |
| metrics-server | 0.9.1 (29 Oct 2026) | |
| Exam environment | CKA and CKAD on **Kubernetes v1.37** | Aligned within 4 to 8 weeks of each minor. |

### 2.2 What changed, and what a 2026 course must teach

| Change | When | What it means for the course |
|---|---|---|
| **dockershim removed** | Deprecation announced Dec 2020; removed in **1.24 (May 2022)** | Docker Engine is reached through cri-dockerd (outside Kubernetes). k3s embeds cri-dockerd for `--docker`, and that is exactly the LabBox machine: `kubectl get node` shows `docker://29.10.1`. Teach CRI as an interface; never call Docker "the" Kubernetes runtime. |
| **PodSecurityPolicy removed; Pod Security Admission stable** | PSP deprecated 1.21, removed **1.25 (Aug 2022)**; PSA stable in 1.25 | Teach namespace labels `pod-security.kubernetes.io/enforce=restricted`. PSP is history only. |
| **cgroup v2** | GA in 1.25. Since 1.35 the kubelet **fails on cgroup v1 nodes** by default (`failCgroupV1: true`), override "short-term" | The machine is `cgroup2fs`. Teach `memory.max`, `cpu.max` and `memory.events` inside pods (memory QoS on cgroup v2 is beta in 1.37). |
| **ValidatingAdmissionPolicy GA** | 1.30 (Apr 2024) | CEL rules in the API server, no webhook. Tested: a policy requiring memory limits denied `kubectl create deployment`. |
| **MutatingAdmissionPolicy GA** | 1.36 (Apr 2026) | `admissionregistration.k8s.io/v1` on our cluster. Show one example (default a seccomp profile); webhooks become the fallback. |
| **Native sidecar containers** | Beta (on) 1.29; **GA 1.33** (Apr 2025) | `initContainers` with `restartPolicy: Always`: start before the app and stop after it. Jobs with sidecars now complete. Tested. |
| **In-place pod resize** | **Stable in 1.35** (Dec 2025); scheduler preemption for resize is alpha in 1.37 | `kubectl patch pod --subresource resize`. Tested: `cpu.max` went from `20000 100000` to `40000 100000` and `memory.max` from 64 to 128 MiB, restartCount 0, events `ResizeStarted` and `ResizeCompleted`. **Trap:** a JSON merge patch replaces the whole containers list and fails ("only cpu and memory resources are mutable"); use the default strategic patch. |
| **Gateway API vs Ingress** | Gateway v1.0 GA Oct 2023. Ingress docs: "The Ingress API has been frozen"; the project "has no plans to remove Ingress" | Teach Gateway API (Gateway, HTTPRoute, weights for canaries) as the main path. Show Ingress briefly, because the CKA still lists "Ingress controllers and Ingress resources" and existing clusters use it. |
| **Ingress NGINX retired** | Announced 11 Nov 2025; best-effort maintenance **until March 2026**, then "no further releases, no bugfixes, and no updates to resolve any security vulnerabilities"; repo archived. Steering and SRC statement 29 Jan 2026 | Do not teach ingress-nginx as the default. Use the case for the security lesson: IngressNightmare (CVE-2025-1974, CVSS 9.8, March 2025). Wiz found about 43% of cloud environments vulnerable, 6,500+ clusters publicly exposing the admission controller, and ingress-nginx on 41% of internet-facing clusters. |
| **User namespaces in pods GA** | 1.36 | `hostUsers: false`. Untested under Sysbox (nested user namespaces); teach as reading. |
| **Endpoints to EndpointSlices** | Endpoints API deprecated in 1.33 | Read EndpointSlices in the Services chapter. |
| **Deprecations in 1.36 and 1.37** | Service `.spec.externalIPs` deprecated (removal planned 1.43, CVE-2020-8554); `gitRepo` volume permanently disabled; kube-proxy `ipvs` mode deprecated (nftables recommended); kube-dns deprecated; `kubectl run -f` deprecated | Mention in the "API deprecations" lesson; CKAD lists "Understand API deprecations". |
| **New in 1.37** | HPA **scale to zero** beta, enabled by default; `metrics.k8s.io` stable; KYAML stable; StatefulSet `Recreate` strategy alpha | Optional HPA-to-zero note in the autoscaling chapter. |

**Obsolete, or history only:**

- PodSecurityPolicy.
- dockershim, and "Kubernetes runs Docker".
- ingress-nginx as the default controller.
- Helm 2 and Tiller.
- `extensions/v1beta1` manifests.
- `kubectl run` creating Deployments, and `--record`.
- cgroup v1.
- Swarm as a competitor.
- Kubernetes the Hard Way's v1.32 component versions.

### 2.3 k3s specifics for a single-node learning cluster

- **One binary, embedded parts.** API server, controller manager, scheduler, kubelet and kube-proxy run in one
  `k3s-server` process (557 MB RSS measured). State lives in SQLite through kine by default, not etcd; etcd is
  embedded only with `--cluster-init`. Packaged add-ons are deployed from manifests in
  `/var/lib/rancher/k3s/server/manifests`; `--disable` removes them.
- **`--docker` mode.** "K3s 1.24+ includes cri-dockerd", so the kubelet talks to the machine's Docker Engine instead
  of containerd. Consequences, all tested:
  - An image built with `docker build -t busboard-api:1.0.0 .` runs in a pod with `imagePullPolicy: Never` (or
    `IfNotPresent` on a non-latest tag), with no registry. The aha of chapter 0.
  - `docker ps` shows every pod container (`k8s_...`) plus its pause container (`rancher/mirrored-pause:3.10.2`).
  - **Restarting k3s does not stop the pods**: they are Docker containers. A config change that needs a k3s restart
    is therefore cheap.
  - **`kubectl port-forward` needs `socat` on the node** in this mode. It failed with "unable to do port forwarding:
    socat not found" until socat was installed.
  - The docs list no other Docker-mode limits. The embedded registry mirror ("requires use of embedded containerd") is
    unavailable, which does not matter here.
- **ServiceLB (klipper-lb).** For each `type: LoadBalancer` Service it creates a DaemonSet of `svclb-...` pods that bind
  the port with hostPort. The Service gets the node's IP as its external address. Tested: a LoadBalancer on 8081 got
  `172.25.0.4`, and `curl 127.0.0.1:8081` returned 200. Ports must be free on the node; port 80 and 443 go to Traefik
  once installed.
- **local-path storage.** The default StorageClass `local-path` (`rancher.io/local-path`, reclaim `Delete`,
  `WaitForFirstConsumer`, no expansion). Volumes are host directories under `/var/lib/rancher/k3s/storage/`. Size
  requests are not enforced, and access is RWO in practice. A custom StorageClass with `reclaimPolicy: Retain` uses the
  same provisioner.
- **Network policy controller.** k3s "embeds a network policy controller built on kube-router's netpol library".
  `--disable-network-policy` turns it off. **Tested: it enforces.**
  - Default-deny ingress: `wget` from another pod failed at once with "Connection refused".
  - An allow rule for `app=cli`: that pod got through, and a pod labelled `app=other` was still refused.
  - Egress deny (DNS allowed): blocked, while `nslookup` still worked.
  - kube-router **rejects** (immediate refusal), while many CNIs silently drop (timeout). Teach both symptoms.
- **Traefik and Gateway API.** k3s ships both as HelmChart manifests run by the **Helm controller, which the LabBox
  image disables**. So `gateway-api-crd.yaml` sits in the manifests folder, but its CRDs are never installed. The
  chart tarballs are on disk in `/var/lib/rancher/k3s/server/static/charts/`:
  - `gateway-api-crd-1.7.1.tgz`
  - `traefik-crd-41.6.101+up42.4.1.tgz`
  - `traefik-42.4.101+up42.4.1.tgz`

  Installing them with the `helm` CLI works offline (tested).
- **metrics-server**, disabled in the image, works from Docker Hub. Tested: the upstream v0.9.1 manifest with the image
  swapped to `rancher/mirrored-metrics-server:v0.9.1` and `--kubelet-insecure-tls`; `kubectl top` works within about
  30 s and uses 27 MiB.

---

## 3. History, with dates

| Date | Event |
|---|---|
| Mid-2000s | Google's Borg runs everything in Linux containers. Rohit Seth's 2006 email defines a container as "a structure against which we track and charge utilization of system resources"; that work becomes cgroups. |
| 2013 | Omega, Borg's successor at Google, "driven by a desire to improve the software engineering of the Borg ecosystem"; many of its ideas are folded back into Borg. March 2013: Solomon Hykes shows Docker at PyCon. |
| Fall 2013 | Google engineers familiar with Borg and Omega start an open-source orchestrator; first prototype. |
| 6 Jun 2014 | First Kubernetes commit: 250 files, 47,501 lines of Go, Bash and Markdown. |
| 10 Jun 2014 | Eric Brewer announces Kubernetes in a DockerCon 2014 keynote. |
| Dec 2014 to 2016 | Docker builds Swarm; Docker 1.12 (July 2016) puts swarm mode into the engine. Mesos with Marathon (Mesosphere DC/OS) is the third contender. |
| 21 Jul 2015 | **Kubernetes 1.0.** Google announces it will be donated to the new Cloud Native Computing Foundation under the Linux Foundation. Kubernetes becomes CNCF's first project. |
| 2016 | "Borg, Omega, and Kubernetes" (Burns, Grant, Oppenheimer, Brewer, Wilkes; ACM Queue vol. 14) sets out the lessons: pods, labels, a single API server, reconcile loops. 7 Jul 2016: first commit of Kubernetes the Hard Way. |
| Jun 2017 | A CNCF survey finds Kubernetes the preferred orchestrator "by a wide margin", ahead of Swarm and Mesos. |
| 6 Sep 2017 | Mesosphere adds Kubernetes to DC/OS. |
| 17 Oct 2017 | Docker announces native Kubernetes support next to Swarm at DockerCon EU. The press calls the orchestration war over. |
| Mar 2018 | Kubernetes is the first CNCF project to graduate. |
| 26 Feb 2019 | Rancher Labs announces **k3s**, a lightweight Kubernetes for edge and IoT. |
| 13 Nov 2019 | Mirantis buys Docker Enterprise, including Swarm. It first plans to move users to Kubernetes, then renews Swarm support. |
| 26 Aug 2020 | k3s accepted into the CNCF Sandbox: the first Kubernetes distribution there. Rancher reports a million downloads and about 20,000 installs a week. |
| Dec 2020 | Kubernetes 1.20 deprecates dockershim. A later retrospective admits it "led to some panic within the community". |
| Jan 2021 | OpenAI publishes "Scaling Kubernetes to 7,500 nodes". |
| 3 May 2022 | **Kubernetes 1.24 removes dockershim.** |
| Aug 2022 | 1.25: PodSecurityPolicy removed, Pod Security Admission stable, cgroup v2 GA. |
| Oct 2023 | Gateway API v1.0 GA. |
| Apr 2024 | 1.30: ValidatingAdmissionPolicy GA. |
| Jun 2024 | Ten years: 88,474 contributors, 8,000+ companies, 44 countries, 311,787 pull requests. |
| Mar 2025 | IngressNightmare (CVE-2025-1974). |
| Apr 2025 | 1.33 "Octarine": sidecar containers GA. |
| Aug to Oct 2025 | Apache Mesos retired (August), moved to the Apache Attic (October). |
| 11 Nov 2025 | Ingress NGINX retirement announced. 12 Nov 2025: Helm 4.0.0. |
| 17 Dec 2025 | 1.35 "Timbernetes": in-place pod resize stable; kubelet fails on cgroup v1 by default. |
| 20 Jan 2026 | CNCF survey: 82% of container users run Kubernetes in production. |
| Mar 2026 | Ingress NGINX retired; last releases 19 March; repository archived. |
| 22 Apr 2026 | 1.36 "Haru": user namespaces GA, MutatingAdmissionPolicy GA, externalIPs deprecated. |
| 26 Aug 2026 | 1.37 "Garhwal": 67 enhancements (16 stable, 23 beta, 27 alpha). |
| 2 Dec 2026 | k3s v1.37.3+k3s1 (the LabBox machine). 8 Dec 2026: Kubernetes 1.37.4. |

---

## 4. What it is worth: measured numbers

### 4.1 Adoption (surveys)

| Source | Finding |
|---|---|
| CNCF Annual Survey 2025 (published 20 Jan 2026; fieldwork September 2025, 628 respondents per the CNCF blog) | **82% of container users run Kubernetes in production**, up from 66% in 2023. 98% have adopted cloud native techniques. **66% of organizations hosting generative AI models use Kubernetes for some or all inference.** Top challenges: culture 47%, lack of training 36%, security 36%, complexity 34%. GitOps used extensively by 58% of "innovators" vs 23% of "adopters". |
| CNCF Annual Survey 2024 (published 1 Apr 2025; about 690 to 750 respondents, sources differ) | 80% run Kubernetes in production, 13% more piloting; 93% using, piloting or evaluating it. |
| Datadog, State of Containers and Serverless 2025 | **Over 64% of Kubernetes organizations use HPA** (about 55% in Q1 2024), but 80% of HPA users scale on CPU or memory only. 46% of unscaled workloads had several big CPU spikes a day. Karpenter rose from about 11% to about 34% of node autoscaler use, while Cluster Autoscaler fell from about 40% to 25%. Almost two thirds of containers live under 10 minutes. |

### 4.2 Waste: requested vs used

| Source | Finding |
|---|---|
| Cast AI Kubernetes Cost Benchmark 2025 (2024 data, 2,100+ organizations, AWS, GCP, Azure) | **Average CPU utilization 10%** (13% the year before); memory 23%. |
| Cast AI Kubernetes Optimization Report (2025 data, "tens of thousands" of clusters) | **CPU 8%, memory 20%, GPU 5%.** CPU overprovisioning rose from 40% to **69%**; memory overprovisioning **79%**. In one cluster, automated rightsizing took OOM kills from 40 to 50 per interval to near zero and halved provisioned CPUs. |
| Datadog 2025 | Across Kubernetes and the serverless container platforms, **most workloads use under 25% of requested CPU and under half of requested memory**. A CIO.com summary of Datadog data: 72% of Kubernetes workloads use less than half their requested CPU, 57% less than a quarter. |
| Datadog 2020 | 49% of containers used under 30% of requested CPU: the waste is not new. |

**Course consequence:** requests and limits are a money lesson, not syntax. The resources chapter measures Busboard's
real use with `kubectl top`, sets requests near p95 and memory limits with headroom, and shows OOMKilled and CPU
throttling. It quotes the 8 to 10% figure.

### 4.3 Case studies (vendor or CNCF published)

| Company | Numbers |
|---|---|
| Spotify (CNCF, 2019) | Creating a new service and host went from **about an hour to seconds or minutes**. **CPU utilization improved 2 to 3 times** from bin-packing and multi-tenancy. The largest service on Kubernetes serves **10 million+ requests per second** in aggregate. 150+ services migrated by then. |
| adidas (CNCF) | Releases went from **every 4 to 6 weeks to 3 to 4 times a day**. E-commerce site load time cut by about half; 100% of e-commerce on Kubernetes six months in. About 4,000 pods, 200 nodes, 80,000 builds a month; 35 platform engineers support about 300 engineers. |
| OpenAI (Jan 2021) | Clusters of **7,500 nodes** for GPT-3, CLIP and DALL-E. Five API servers and five etcd nodes on dedicated machines; up to 70 GB of heap per API server. Flannel could not keep up. |
| Pinterest (CNCF blog, 2019) | Reclaimed over 80% of capacity during non-peak hours. |

### 4.4 Incidents worth a lesson

- **OpenAI, 11 December 2024.** A new telemetry service made every node run "resource-intensive Kubernetes API
  operations" and overloaded the API servers of the large clusters.
  - Workloads kept running, but DNS-based service discovery needs the control plane. Node DNS caches hid the failure
    for about 20 minutes, so the rollout continued.
  - Engineers could not reach the control plane to remove the change.
  - Degraded from 15:16 to 19:38 PST (4 h 22 min).
  - Lessons: control plane vs data plane, staged rollouts, API load (watch vs poll).
- **IngressNightmare, March 2025.** Unauthenticated remote code execution through the ingress-nginx admission webhook
  (CVSS 9.8). Lessons: why admission webhooks are dangerous, why NetworkPolicy should cover the control plane's
  webhooks, and why a retired controller is a risk.
- **Liveness probes that check dependencies.** The official docs warn: "Incorrect implementation of liveness probes
  can lead to cascading failures." The probes chapter makes the learner cause this, then fix it.

---

## 5. What employers ask for

| Source | Sample | Kubernetes | Context |
|---|---|---|---|
| InterviewStack.io (updated 21 Nov 2026) | 6,645 DevOps and platform postings, global (37.7% US) | **58.6%** overall; **72.7%** of postings titled DevOps Engineer | Terraform 51.0%, Prometheus 19.6%, **Helm 14.3%**, EKS 11.3%, **Argo CD 8.1%**, OpenShift 6.0%. Mention rates from keyword matching. |
| Scoutify (17 Nov 2026, from our Docker research) | 2,000 newest of 18,230 DevOps postings | **54%** | CI/CD 63%, Python 55%, Terraform 51%, AWS 50%. |
| ITJobsWatch UK (6 months to 9 Dec 2026) | 2,292 permanent ads naming Kubernetes (1.86% of all permanent jobs) | Median **GBP 72,500** | Up 69% on 2025, 13% below 2024. In Kubernetes ads: CI/CD 65.6%, Docker 57.8%, AWS 56.7%, Terraform 48.3%. |
| India: PayScale | SRE with Kubernetes skills | Average **INR 18.1 lakh** (range about 4.9 to 40 lakh) | |
| India: OwnYourCareer (editorial bands, no method stated) | Kubernetes roles | Junior 7 to 14 LPA; mid (3 to 6 yrs) 18 to 36; senior SRE/platform 40 to 75 | Co-skills named: EKS/GKE/AKS, Helm, Argo CD or Flux, OPA/Gatekeeper, Istio or Linkerd. |
| India: PuneOps board (June 2026, from our Docker research) | 800+ DevOps listings | "Effectively table stakes" | Junior 6 to 12 LPA, mid 12 to 22, senior 22 to 40. |

**Reading:** Kubernetes is named in more than half of DevOps and platform postings, and almost three quarters of
"DevOps Engineer" ones, usually next to CI/CD, a cloud (EKS) and Terraform. Helm, Argo CD and Prometheus are the
next-named Kubernetes tools. For backend roles, Kubernetes is "nice to have": deploy and debug your own service. For
SRE roles it is about operating: probes, resources, rollouts, PDBs and on-call debugging.

### 5.1 The certification syllabi (Kubernetes v1.37, $445 each, 2 hours, performance-based, one retake, valid 2 years)

**CKA** (revised 18 February 2025):

| Domain | Weight | Competencies |
|---|---|---|
| Troubleshooting | **30%** | Clusters and nodes; cluster components; monitor cluster and app resource usage; container output streams; Services and networking |
| Cluster Architecture, Installation & Configuration | 25% | RBAC; prepare infrastructure; kubeadm; cluster lifecycle; HA control plane; **Helm and Kustomize to install cluster components**; **extension interfaces (CNI, CSI, CRI)**; **CRDs, install and configure operators** |
| Services & Networking | 20% | Pod connectivity; **NetworkPolicies**; ClusterIP, NodePort, LoadBalancer and endpoints; **Gateway API**; Ingress controllers and resources; CoreDNS |
| Workloads & Scheduling | 15% | Rolling updates and rollbacks; ConfigMaps and Secrets; workload autoscaling; self-healing primitives; Pod admission and scheduling (limits, node affinity) |
| Storage | 10% | StorageClasses and dynamic provisioning; volume types, access modes, reclaim policies; PVs and PVCs |

**CKAD** (curriculum v1.37):

| Domain | Weight | Competencies |
|---|---|---|
| Application Environment, Configuration and Security | **25%** | CRDs and operators; authn, authz, admission; requests, limits, quotas; ConfigMaps; Secrets; ServiceAccounts; SecurityContexts and capabilities |
| Application Design and Build | 20% | Build images; choose the workload (Deployment, DaemonSet, CronJob); multi-container patterns (sidecar, init); persistent and ephemeral volumes |
| Application Deployment | 20% | Blue/green and canary; rolling updates; Helm; Kustomize |
| Services and Networking | 20% | NetworkPolicies; Services; Ingress rules |
| Application Observability and Maintenance | 15% | API deprecations; probes; CLI monitoring; logs; debugging |

The exam now uses `ssh` to a different environment per task, and 2026 candidates say the post-2025 topics (Helm,
Kustomize, Gateway API, NetworkPolicy, CRDs) were about half the exam. The syllabus below covers **every CKAD
competency**. It also covers the CKA except kubeadm, HA control planes, cluster upgrades and multi-node
troubleshooting, which one node cannot teach (section 8.3).

---

## 6. Gaps: what no course teaches well hands-on

| Gap | What courses do | What LabBox can do |
|---|---|---|
| **Debugging CrashLoopBackOff, ImagePullBackOff, Pending, no endpoints** | A slide with the states; one-line tasks | Plant real faults in Busboard and let the learner find them with `describe`, events, `logs --previous` and `kubectl debug`. Check the fixed state and a named root cause. |
| **Probes done right** | "Add a liveness probe" | Cause the cascading restart storm the docs warn about (liveness checking Postgres), then fix it (liveness = process, readiness = dependencies, startup = slow boot). Check by a drill: Postgres down for 45 s, restartCount unchanged. |
| **Requests, limits, OOMKilled, throttling** | YAML syntax | Exit 137 and `OOMKilled`, `cpu.stat` throttling, QoS classes, Pending on "Insufficient memory", LimitRange and quota, in-place resize. Tie it to the 8 to 10% utilization numbers. |
| **Rolling updates with rollback** | `kubectl set image` then `undo` | maxSurge/maxUnavailable, readiness-gated rollout, a bad release that stalls on `progressDeadlineSeconds`, rollback. Check: zero failed requests from a poller during the rollout. |
| **PodDisruptionBudgets and graceful shutdown** | Rarely covered | `kubectl drain` refused by a PDB (tested), the eviction API answering 429, preStop and SIGTERM handling. |
| **NetworkPolicy** | Often skipped, because many local clusters do not enforce it | k3s enforces it (tested). Default-deny plus a per-edge allow list for Busboard; a connection matrix checked by throwaway pods. |
| **RBAC** | Create a Role and a binding | Least privilege for a deployer ServiceAccount and a read-only dispatcher, checked by `kubectl auth can-i --as`; no automounted tokens. |
| **Secrets handling** | "Secrets are base64" | Files at `/run/secrets/...` (Busboard's feed token) not env vars; who can read them (RBAC); stored unencrypted unless encryption at rest is on; external secret stores as reading. |
| **StatefulSets vs managed databases** | A StatefulSet demo | Run Postgres as a StatefulSet with a Retain volume, backups and a restore drill. Then discuss honestly when a managed database or an operator (CloudNativePG) is the better call. |
| **Helm in practice** | `helm install` of a public chart | Write Busboard's chart, lint, schema, upgrade, rollback, `helm test`. Install third-party charts from vendored tarballs (as k3s does). |
| **Observability** | `kubectl logs` | JSON logs across pods, events, `kubectl top`, Prometheus scraping Busboard with Kubernetes service discovery, alert rules for "feed stale". |
| **Gateway API** | Newer courses mention it | Gateway plus HTTPRoute for the board, then a weighted canary checked by sampling. |
| **One app, end to end** | Unrelated exercises | Busboard from Compose to a checked release on one persistent cluster. |

---

## 7. Recommended syllabus

### 7.1 Shape

- **25 chapters (0 to 24), 50 tasks, five parts of five chapters**, 35 to 60 minutes each. Chapter 0 tells the history
  (CONTENT_STANDARD).
- Running project: **Busboard**, the live arrivals board of Varunpur City Bus, exactly as shipped in the Docker
  course:
  - `api`: FastAPI, `busboard-api:1.0.0`, uid 10001, read-only root, `/health/ready`, JSON logs.
  - `feed`: writes positions to Redis with a 90 s TTL; reads `/run/secrets/feed_token`.
  - `db`: Postgres 19, data at `/var/lib/postgresql`; migrations as a one-off job.
  - `cache`: Redis 8.6 with AOF.
  - `web`: nginx-unprivileged on 8080, proxying `/api`.

  The board is visible in Preview, so a broken cluster shows on screen ("arrivals frozen").
- Fixed names for checks:
  - Namespace `busboard`.
  - Labels `app.kubernetes.io/part-of=busboard` and `app.kubernetes.io/component=<api|feed|db|cache|web>`.
  - Workloads named `api`, `feed`, `db` (StatefulSet), `cache`, `web`.
  - Services of the same names.
  - Images `busboard-api`, `busboard-feed`, `busboard-web` with semver tags (never `latest`).
- Each chapter folder (`07-postgres-statefulset/k8s/`) holds a **complete kustomization of Busboard as of that
  chapter**. `kubectl apply -k` of a chapter's solution brings a fresh cluster to that chapter's state, so `test-lab`
  (starter fails, solution passes) works chapter by chapter.
- Preview: `web` on a fixed NodePort **30080** until chapter 15, then the Gateway on port 80 through ServiceLB.

Shorthand used in the checks:

| Shorthand | Meaning |
|---|---|
| `kj` | `kubectl get <kind> <name> -n busboard -o json \| jq` |
| `ready` | `kubectl rollout status --timeout=120s` or `kubectl wait --for=condition=Ready` |
| `probe` | A throwaway check pod (`busybox:1.37` or `curlimages/curl`, label `labbox.check=1`, given the labels the test needs). Runs `wget -qO- -T 3` or `nc -z -w 2` and is then deleted. |
| `np` | `curl -s 127.0.0.1:30080/...` on the machine (NodePort) |
| `gw` | `curl -s -H 'Host: board.varunpur.local' 127.0.0.1/...` (Gateway via ServiceLB) |
| `can-i` | `kubectl auth can-i <verb> <res> -n busboard --as=...` |
| `events` | `kubectl get events -n <ns> --field-selector involvedObject.name=<x> -o json` |

### Part 1: From Compose to the cluster (chapters 0 to 4)

**0. Welcome: why orchestration exists, and a first pod**
- **History:**
  - Borg and Omega; the June 2014 announcement and 1.0 on 21 July 2015; CNCF.
  - The orchestration war: Swarm, Mesos, October 2017.
  - dockershim's removal in 1.24; k3s (2019).
  - What Compose cannot do: many hosts, self-healing, rolling updates, a declarative API.
- **Learner builds:**
  - `kubectl get nodes -o wide` shows `docker://29.10.1`.
  - Builds `busboard-api:1.0.0` with `docker build` from the Docker course's source (vendored wheels).
  - Runs it as a pod with `imagePullPolicy: Never`.
  - Finds its containers and the pause container in `docker ps`.
- **Aha:**
  - Kubernetes drives the same Docker they already know: the pod is two `docker ps` lines.
  - `docker kill` of the app container brings it back (restartCount 1).
  - `kubectl delete pod` makes it gone for good: nothing is watching a bare pod.
- **Task A:** pod `api-solo` from `busboard-api:1.0.0`.
  Check: `kj pod api-solo` (default namespace) phase Running, image `busboard-api:1.0.0`, pullPolicy `Never`; `kubectl
  exec api-solo -- python -c "urllib...('/health/ready')"` returns 200.
- **Task B:** kill its container with Docker and record the pause image.
  Check: restartCount >= 1; `answers/00.yaml` `pauseImage` equals the image found by `docker ps --filter
  name=k8s_POD_api-solo`.

**1. The API is the product: objects, YAML and kubectl**
- **Learner builds:**
  - Reads `kubectl api-resources` and `kubectl explain`.
  - Watches `kubectl get pod -v=8` make plain HTTP calls.
  - Learns spec vs status.
  - Writes manifests: namespace `busboard`, a labelled pod.
  - Uses `apply` vs `create`, `diff` and `--dry-run=server`.
- **Aha:** kubectl is an HTTP client. Every object is a REST resource with a desired `spec` and an observed `status`
  that controllers reconcile.
- **Task A:** namespace `busboard` with `app.kubernetes.io/part-of=busboard`, and pod `api-solo` re-created there from
  `k8s/api-pod.yaml` with the standard labels.
  Check: ns labels; pod labels; `metadata.managedFields[].manager` shows kubectl apply.
- **Task B:** fill `answers/01.yaml` from the live cluster: pod CIDR, cluster DNS IP, the API group/version of
  Deployment, the kubelet's cgroup driver.
  Check: compare with `kubectl get node lab -o json` (`spec.podCIDR`), `kj -n kube-system svc kube-dns`, `kubectl
  api-resources` and `/configz`.

**2. Inside a pod: init containers, sidecars and restarts**
- **Learner builds:**
  - A `feed-proto` pod with an init container that renders a config file.
  - A **native sidecar** (`initContainers[].restartPolicy: Always`) that tails the feed's JSON log from a shared
    `emptyDir`.
  - Exit codes, restartPolicy, `logs -c`, `logs --previous`.
- **Aha:** the sidecar starts before the app and stops after it. A Job with a sidecar now completes; before 1.29 it
  hung forever. The lesson shows the old failure in a captured output.
- **Task A:** pod `feed-proto` with `render-config` (init) and `log-tail` (sidecar).
  Check: pod Ready; `initContainers[1].restartPolicy == "Always"`; `kubectl logs feed-proto -c log-tail` contains a
  JSON line with `"route"`.
- **Task B:** Job `seed-once` with a sidecar.
  Check: `kj job seed-once` `status.succeeded == 1` within 60 s, and the sidecar exited after the main container.

**3. Deployments: desired state and self-healing**
- **Learner builds:**
  - Deployment `api` (3 replicas) and the ReplicaSet behind it.
  - `ownerReferences`, scaling, delete-a-pod.
  - `kubectl get rs`, labels and selectors.
  - Why you never create bare pods.
- **Aha:** delete a pod and a new one with a new name is Running in about a second. The chain is Deployment, then
  ReplicaSet, then Pod.
- **Task A:** `api` Deployment, 3 replicas, `revisionHistoryLimit: 5`.
  Check: `ready`; `readyReplicas == 3`; each pod's owner is a ReplicaSet owned by `api`.
- **Task B:** scale to 2 declaratively, with a `kubernetes.io/change-cause` annotation.
  Check: `spec.replicas == 2` with the annotation; the check deletes one pod and expects 2 Ready again within 30 s.

**4. Services and DNS: finding each other**
- **Learner builds:**
  - ClusterIP Service `api` (80 to 8000).
  - `cache` (Redis) as a Deployment with a Service.
  - EndpointSlices, CoreDNS names (`api.busboard.svc.cluster.local`).
  - NodePort `api-preview` on 30081.
- **Aha:**
  - The Service IP answers but sits on no interface (`ip addr` vs `nft list ruleset`).
  - A one-letter selector typo gives zero endpoints and "connection refused".
- **Task A:** Service `api`.
  Check: EndpointSlices with label `kubernetes.io/service-name=api` list 2 ready endpoints; `probe` gets 200 from
  `http://api.busboard.svc.cluster.local/health/ready`.
- **Task B:** fix the planted `cache` Service (selector typo) and add `api-preview`.
  Check: a `probe` pod sends `PING` to `cache:6379` with `nc` and reads `+PONG`; `curl 127.0.0.1:30081/health/ready`
  returns 200.

### Part 2: Busboard on Kubernetes (chapters 5 to 9)

**5. Configuration: ConfigMaps and Secrets**
- **Learner builds:**
  - ConfigMap `busboard-config` (routes file, log level).
  - Secret `feed-token` mounted as the file `/run/secrets/feed_token` (read-only, mode 0400): the same contract as
    the Docker course.
  - envFrom vs volumes.
- **Aha:**
  - `kubectl get secret -o jsonpath | base64 -d` prints the token: base64 is encoding, and Secrets sit unencrypted
    in the datastore unless encryption at rest is enabled.
  - Editing a ConfigMap updates mounted files in about a minute but never env vars.
- **Task A:** `api` reads `busboard-config` via envFrom.
  Check: `kubectl exec deploy/api -- printenv LOG_LEVEL`; the ConfigMap has key `routes.json` with 6 routes.
- **Task B:** `feed` Deployment with the token file.
  Check: `kubectl exec deploy/feed -- sh -c 'test -r /run/secrets/feed_token'`; its sha256 matches the Secret;
  `printenv` contains no token value; the Secret is `Opaque` with key `feed_token`.

**6. Storage: volumes, claims and Redis that remembers**
- **Learner builds:**
  - PVC `cache-data` on `local-path` (`WaitForFirstConsumer`, so it binds only when a pod uses it).
  - Redis 8.6 with `--appendonly yes`, Deployment strategy `Recreate` (RWO).
  - A StorageClass `busboard-retain` with `reclaimPolicy: Retain` for the database.
- **Aha:**
  - Delete the Redis pod and the keys survive.
  - Delete the PVC and, with the default `Delete` policy, the data folder under `/var/lib/rancher/k3s/storage`
    vanishes.
  - The claim's "1Gi" is not enforced by local-path.
- **Task A:** persistent cache.
  Check: PVC Bound on `local-path`; the check sets a key, deletes the pod, waits for `ready`, reads the key back.
- **Task B:** StorageClass `busboard-retain`.
  Check: provisioner `rancher.io/local-path`, `reclaimPolicy: Retain`, `volumeBindingMode: WaitForFirstConsumer`.

**7. Postgres as a StatefulSet, migrations as a Job**
- **Learner builds:**
  - StatefulSet `db` (`postgres:19-alpine`, small memory tuning) with headless Service and `volumeClaimTemplates` on
    `busboard-retain`.
  - Job `migrate` (`busboard-api:1.0.0`, its migrate command) with `backoffLimit` and `ttlSecondsAfterFinished`.
- **Lesson:** StatefulSet vs a managed database vs an operator. CloudNativePG is reading only: its images are on
  ghcr.io, which is unreachable here.
- **Aha:** `kubectl delete pod db-0` brings back **the same name and the same disk** (`data-db-0`), rows intact.
  Deployments would give a new name and an empty volume.
- **Task A:** `db`.
  Check: `readyReplicas == 1`; PVC `data-db-0` on `busboard-retain`; `kubectl exec db-0 -- psql -U busboard -tc
  'select 1'`.
- **Task B:** `migrate` Job.
  Check: Job `Complete`; `select count(*) from routes` is 6 and stops are loaded.

**8. The whole board: api, feed and web**
- **Learner builds:**
  - api (2 replicas), feed, web (nginx-unprivileged, config from a ConfigMap, proxy to `http://api`), all wired by
    Service DNS.
  - `web` on NodePort 30080 for Preview.
  - A translation table from `compose.yaml`: `depends_on` becomes probes and retries; `healthcheck` becomes probes;
    `restart` becomes controllers; `ports` becomes Services; `secrets` becomes Secret volumes.
- **Aha:**
  - The live board in Preview.
  - `kubectl scale deploy/feed --replicas=0`: arrivals freeze about 90 s later as the TTLs expire. Scale back and the
    board moves again.
- **Task A:** all five components up.
  Check: `ready` for each; `np /api/arrivals` returns JSON with 6 routes.
- **Task B:** fresh positions through web.
  Check: `np /api/health/ready` 200 through nginx; `kubectl exec deploy/cache -- redis-cli --scan --pattern 'bus:*'`
  finds keys with `TTL` between 1 and 90.

**9. Probes done right**
- **Learner builds:**
  - startup, readiness and liveness for api, feed and web.
  - `/health/live` checks only the process; `/health/ready` checks Postgres and Redis.
  - Thresholds from measured start time.
- **Aha:** the starter's liveness probe checks the database. The learner scales `db` to 0 and watches every api pod
  restart in a loop (the docs' "cascading failures"). With the fix, pods go NotReady with zero restarts, and recover
  by themselves when db returns.
- **Task A:** probe config.
  Check: `kj deploy api`: startupProbe present; readiness path `/health/ready`; liveness path `/health/live` (not
  equal); `periodSeconds * failureThreshold >= 20` for liveness.
- **Task B:** the outage drill (run by the check).
  Check: record api restartCounts; scale db to 0 for 45 s and see api EndpointSlices go to 0 ready; scale back; ready
  endpoints return within 60 s and restartCounts are unchanged.

### Part 3: Day-2 operations (chapters 10 to 14)

**10. Debugging a broken cluster**
- **Learner builds:** a triage routine.
  - `get` and `describe`, events sorted by time.
  - `logs --previous`.
  - `kubectl debug -it <pod> --image=busybox:1.37 --target=<container>` (ephemeral container; tested).
  - LearnKube's flowchart order: pods, then Services, then routes.
- **Setup:** plants four faults in namespace `ch10-staging`, a small copy of api plus web:
  - an `ImagePullBackOff` (`busboard-api:latest`, which defaults to `Always` and is in no registry);
  - a `CrashLoopBackOff` (missing `DATABASE_URL`, the app exits 1);
  - a `Pending` pod (requests 3Gi);
  - a Service with no endpoints (port name mismatch).
- **Aha:** the `:latest` tag silently changes pull policy to Always; that is why an image you just built "cannot be
  found".
- **Task A:** fix the first two.
  Check: both Deployments `ready`; `answers/10.yaml` names each cause from a fixed list (`image-pull-policy`,
  `missing-env`, ...).
- **Task B:** fix the other two.
  Check: no Pending pods in the namespace; the Service's EndpointSlice has a ready endpoint; `probe` gets 200.

**11. Requests, limits, OOMKilled and in-place resize**
- **Learner builds:**
  - Measures with `kubectl top`, then sets requests and limits on every Busboard container.
  - QoS classes (Guaranteed for db).
  - LimitRange defaults and a ResourceQuota for `busboard`.
  - Reads `memory.max`, `memory.events` and `cpu.stat` inside a pod.
  - In-place resize of a running pod.
- **Lesson:** the waste numbers (CPU 8 to 10% used).
- **Aha:**
  - A 64 MiB limit kills a Python allocation with exit 137 and `OOMKilled` (tested).
  - A CPU limit never kills: it throttles (`nr_throttled` climbs).
  - A pod requesting more than allocatable stays Pending "Insufficient memory" (needs the allocatable fix, 8.2).
  - Resize raises `memory.max` from 64 to 128 MiB with **restartCount 0**.
- **Task A:** resources everywhere.
  Check: every container in `busboard` has cpu/memory requests and a memory limit; LimitRange and ResourceQuota
  exist; quota `used` is under `hard`.
- **Task B:** `ch11/hog` was OOMKilled once; resize it in place.
  Check: `status.containerStatuses[0].lastState.terminated.reason == "OOMKilled"` was seen; current
  `status.containerStatuses[0].resources.limits.memory == 256Mi`; `memory.max` inside equals 268435456; no restart
  after the resize event (`ResizeCompleted` in events).

**12. Rolling updates and rollback**
- **Learner builds:**
  - Strategy `maxSurge: 1, maxUnavailable: 0`, `minReadySeconds: 5`, `progressDeadlineSeconds: 60`.
  - `busboard-api:1.0.1` (a version string change).
  - `rollout status`, `history`, `pause` and `resume`, `undo`.
  - A deliberately bad `1.0.2` whose readiness never passes.
- **Aha:** the bad release **stalls with zero downtime**: old pods keep serving because the new ones never become
  Ready. `Progressing=False, ProgressDeadlineExceeded`, then `rollout undo`.
- **Task A:** roll to 1.0.1.
  Check: image tag 1.0.1; change-cause annotation; `probe` on `/version` returns 1.0.1. The check then runs `kubectl
  rollout restart` while a check pod polls the Service 5 times a second: zero non-200 responses.
- **Task B:** survive the bad release.
  Check: a ReplicaSet with image 1.0.2 exists with 0 replicas (it was tried); the current image is 1.0.1; the
  Deployment is `Available`.

**13. Autoscaling with HPA**
- **Learner builds:**
  - metrics-server (enabled in the image, 8.2).
  - HPA for api (min 2, max 4, CPU 60%) with `behavior.scaleDown.stabilizationWindowSeconds: 30`.
  - A load Job.
  - Datadog's finding that 80% of HPAs use CPU or memory only.
  - 1.37's scale-to-zero beta as a note.
- **Aha:** replicas climb from 2 to 4 under load and fall back after the window. Without CPU **requests** the HPA
  shows `<unknown>`, because utilization is measured against the request.
- **Task A:** HPA `api`.
  Check: `minReplicas 2`, `maxReplicas 4`, a CPU target, `status.currentMetrics` present (metrics flowing).
- **Task B:** scale under load.
  Check: the check runs a load Job (busybox `wget` loop, 2 parallel pods) for up to 120 s and sees
  `status.desiredReplicas > 2`, then deletes the load.

**14. Jobs and CronJobs: backups you have restored**
- **Learner builds:**
  - CronJob `db-backup` (`pg_dump` to PVC `backups`; schedule 02:00 with `timeZone: Asia/Kolkata`;
    `concurrencyPolicy: Forbid`; history limits; `activeDeadlineSeconds`).
  - A `restore` Job into a scratch database.
  - Running a CronJob now with `kubectl create job --from=cronjob/db-backup`.
- **Aha:** a backup is only real once restored. The row counts match.
- **Task A:** the CronJob.
  Check: fields as above; the check triggers a Job from it, waits for `Complete`, and finds a new non-empty
  `.dump` file via a check pod mounting `backups`.
- **Task B:** restore drill.
  Check: Job `restore` Complete; `select count(*)` on routes and stops in `busboard_restore` equals the live
  database.

### Part 4: Exposed and protected (chapters 15 to 19)

**15. Traffic in: Gateway API (and why not Ingress NGINX)**
- **Setup (root):**
  - Installs the Gateway API CRDs and Traefik with Helm from vendored charts. Image
    `rancher/mirrored-library-traefik:3.7.19`, which is k3s's own pin; the chart's default tag does not exist on that
    repository.
  - Traefik's Service on ServiceLB ports 80 and 443.
- **Learner builds:**
  - Their own `Gateway` `busboard` in namespace `busboard`: Traefik's default Gateway accepts routes only from its
    own namespace (`allowedRoutes: Same`; tested).
  - An `HTTPRoute` for host `board.varunpur.local`: `/` to web, `/api` straight to api.
  - Ingress shown once for comparison, with ingress2gateway.
- **Lesson:** IngressNightmare, the March 2026 retirement, "the Ingress API has been frozen".
- **Aha:** the route's `status.parents[].conditions` explain why traffic does not flow (`Accepted`, `ResolvedRefs`).
  A weighted backendRef makes a canary with no extra tooling.
- **Task A:** Gateway and route.
  Check: Gateway `Programmed=True`; route `Accepted=True` and `ResolvedRefs=True`; `gw /` 200 and `gw
  /api/arrivals` JSON; a wrong Host gives 404.
- **Task B:** canary: `api-canary` (1.0.1 with header `X-Release: canary`) at weight 10 vs 90.
  Check: weights in the route; 200 sampled requests show canary share between 3% and 20%.

**16. RBAC and ServiceAccounts**
- **Learner builds:**
  - ServiceAccount `deployer` with a Role (get/list/watch/patch Deployments, get pods) and a RoleBinding.
  - A read-only `dispatcher` via the built-in `view` ClusterRole bound in `busboard`.
  - A kubeconfig for the dispatcher from `kubectl create token`.
  - `automountServiceAccountToken: false` on all Busboard pods.
- **Aha:** every pod used to carry an API token at `/var/run/secrets/kubernetes.io/serviceaccount`. `can-i --list`
  shows exactly what each identity may do.
- **Task A:** deployer.
  Check: `can-i patch deployments --as=system:serviceaccount:busboard:deployer` yes; `get secrets` no; `delete
  namespaces` no.
- **Task B:** dispatcher and no tokens.
  Check: `kubectl --kubeconfig answers/dispatcher.kubeconfig get pods -n busboard` works and `get secrets` is
  Forbidden; `kubectl exec deploy/api -- ls /var/run/secrets/kubernetes.io/serviceaccount` fails.

**17. Pod security and admission policies**
- **Learner builds:**
  - securityContext for every workload: `runAsNonRoot`; uid 10001 for api and feed, 70 for Postgres, 999 for Redis;
    `fsGroup`; `readOnlyRootFilesystem` with `emptyDir` for `/tmp`; drop ALL; `seccompProfile: RuntimeDefault`;
    `allowPrivilegeEscalation: false`.
  - Namespace label `pod-security.kubernetes.io/enforce=restricted`.
  - A ValidatingAdmissionPolicy `busboard-guardrails`: no `:latest`, memory limit required.
  - One MutatingAdmissionPolicy as a demo.
- **Aha:** one label on the namespace and the old manifest is rejected with a precise list ("allowPrivilegeEscalation
  != false ... runAsNonRoot != true ..."; tested). A CEL rule blocks `:latest` before anything runs.
- **Task A:** restricted namespace.
  Check: ns label `enforce=restricted`; `kubectl label --dry-run=server --overwrite ns busboard
  pod-security.kubernetes.io/enforce=restricted` prints no warnings; all workloads `ready`.
- **Task B:** guardrails.
  Check: policy and binding exist with `validationActions: [Deny]`; a server dry-run of a Deployment with `:latest`
  is denied with the policy's message; a compliant one passes.

**18. NetworkPolicy: who may talk to whom**
- **Learner builds:**
  - Default-deny ingress and egress in `busboard`.
  - DNS egress to `kube-system` port 53.
  - Allow edges: gateway to web and api; web to api 8000; api to db 5432 and cache 6379; feed to cache;
    migrate/backup/restore to db.
- **Aha:**
  - The board keeps working while a random pod cannot reach Postgres.
  - kube-router refuses at once ("Connection refused"), where other CNIs time out (tested).
  - Forgetting DNS egress breaks everything in a confusing way.
- **Task A:** policies in place.
  Check: a default-deny policy selecting all pods with both policyTypes; `gw /api/arrivals` still 200; board positions
  fresh.
- **Task B:** the connection matrix.
  Check: `probe` pods with labels component=web, api, feed and none test `nc -z -w 2`:
  - allowed: web to api:8000, api to db:5432, feed to cache:6379;
  - denied: web to db, none to api, feed to db.

**19. Disruptions, shutdown and scheduling**
- **Learner builds:**
  - PDBs (api `minAvailable: 1`, db `maxUnavailable: 0`).
  - `preStop` sleep and `terminationGracePeriodSeconds`; uvicorn's SIGTERM handling, tied to the Docker course's stop
    chapter.
  - PriorityClass `busboard-critical`.
  - Pod anti-affinity: `required` on one node leaves the second replica Pending, so it becomes `preferred`.
  - Taints and tolerations on the one node.
- **Aha:** `kubectl drain lab` is **refused** ("Cannot evict pod as it would violate the pod's disruption budget";
  tested). Required anti-affinity on a one-node cluster gives a clear Pending reason.
- **Task A:** PDBs and shutdown.
  Check: PDB `status.disruptionsAllowed` (api 1, db 0); an eviction of `db-0` with `dryRun: ["All"]` through
  `kubectl create --raw .../pods/db-0/eviction` returns 429; api has preStop and grace period >= 20.
- **Task B:** scheduling.
  Check: api has `preferredDuringScheduling...` anti-affinity and 2 Ready pods; db has `priorityClassName:
  busboard-critical`; `answers/19.yaml` quotes the FailedScheduling message they saw (matches `didn't match pod
  anti-affinity rules`).

### Part 5: Observe, package and ship (chapters 20 to 24)

**20. Observability: logs, events, metrics**
- **Learner builds:**
  - `kubectl logs -l app.kubernetes.io/component=api --prefix --since=5m` with `jq` over JSON logs.
  - Events.
  - `kubectl top`.
  - Prometheus (`prom/prometheus` from Docker Hub, 2 h retention, ClusterRole for pod discovery) scraping pods
    annotated for `/metrics`.
  - Rules `BusboardApiDown` and `FeedStale`.
- **Aha:** one PromQL line shows requests per second per api pod, and the feed alert fires when `feed` is scaled to
  0.
- **Task A:** Prometheus scraping.
  Check: `kubectl exec deploy/prometheus -- wget -qO- localhost:9090/api/v1/targets` lists >= 2 api targets with
  `health: up`.
- **Task B:** alert rules.
  Check: `promtool check rules` passes in the pod; `/api/v1/rules` lists both; the check scales feed to 0 and sees
  `FeedStale` pending or firing within its `for:` plus 60 s, then restores feed.

**21. Kustomize: one base, many environments**
- **Learner builds:**
  - `base/` plus `overlays/staging` and `overlays/prod`: replicas, resources, `images:` tag pinning.
  - A `configMapGenerator` with hash suffix.
  - Labels and `namespace:`.
- **Aha:** change one config value and the ConfigMap gets a new hashed name, so the Deployment rolls automatically.
  No more "edited the ConfigMap, nothing happened".
- **Task A:** overlays build.
  Check: `kubectl kustomize overlays/prod` parses; it contains 5 workloads, image tags pinned (no latest), api replicas
  2, and a ConfigMap named `busboard-config-<hash>`. Staging is built only (not applied) to save memory.
- **Task B:** apply prod to `busboard` and change `LOG_LEVEL`.
  Check: the api Deployment references a new `busboard-config-<hash>`; rollout complete; `printenv LOG_LEVEL` shows
  the new value.

**22. Helm: Busboard as a chart**
- **Learner builds:**
  - `charts/busboard`: templates, `_helpers.tpl` labels, values for tags, replicas and resources;
    `values.schema.json`.
  - A `helm test` pod.
  - `lint`, `template`, `install --take-ownership` over the Kustomize-managed objects, `upgrade`, `history`,
    `rollback`.
  - Third-party charts from vendored tarballs (Helm repositories are unreachable, the way k3s ships its own charts).
  - Helm 4's server-side apply and kstatus waiting.
- **Aha:** `helm rollback busboard 1` restores the whole app, every object, in one command. The schema rejects
  `replicas: "two"` before anything reaches the cluster.
- **Task A:** chart quality.
  Check: `helm lint charts/busboard` exit 0; `helm template` renders 5 workloads with the standard labels; `helm
  template --set api.replicas=two` fails on the schema.
- **Task B:** release lifecycle.
  Check: `helm list -n busboard -o json` shows `busboard` deployed with revision >= 3; `helm history` contains a
  rollback; `helm test busboard -n busboard` passes.

**23. Extending Kubernetes: a CRD and a small operator**
- **Learner builds:**
  - CRD `busroutes.busboard.io` (v1, OpenAPI schema: route number pattern, required stops, printer columns).
  - Six `BusRoute` objects.
  - An operator in Python with **kopf 1.45** (PyPI through the proxy; image built with `docker build`). It turns each
    BusRoute into a ConfigMap the api reads and sets `status.phase: Synced`.
  - Its ServiceAccount and RBAC.
  - Operators in the wild: CloudNativePG, prometheus-operator (reading).
- **Aha:** `kubectl get busroutes` works like a built-in. Delete a generated ConfigMap and the operator puts it back
  within seconds: the same reconcile loop that runs Deployments.
- **Task A:** the CRD.
  Check: CRD `Established`; 6 BusRoutes; a server dry-run of a route with a bad number is rejected by the schema.
- **Task B:** the operator.
  Check: Deployment `busroute-operator` Ready; all BusRoutes `status.phase == Synced`; the check deletes one
  generated ConfigMap and sees it recreated within 30 s, and creates a 7th BusRoute and sees its ConfigMap appear.

**24. Conclusion: Busboard 1.0 on Kubernetes**
- **Learner builds:** the release. They run the provided `release-check.sh` (the grader's own checks), fix what fails,
  and tag the chart 1.0.0.
- **Lesson:** a closing review of what they can now do, and what one node does not teach (kubeadm, HA control planes,
  upgrades, multi-node failure, cloud load balancers, cluster autoscaling, GitOps with Argo CD or Flux). Next steps:
  CKAD first, then CKA on a multi-node playground or a cloud.
- **Aha:** one checklist goes green. It is the same list a platform team reviews before a launch.
- **Task A: the manifests (static plus policy).** The chart must pass all of these:
  - requests and memory limits on every container;
  - startup, readiness and liveness on api, with liveness not equal to readiness;
  - non-root, read-only root where possible, drop ALL, RuntimeDefault seccomp;
  - semver tags only;
  - PSA `restricted` and the guardrail policy active;
  - default-deny NetworkPolicy plus allow rules;
  - PDBs for api and db;
  - HPA for api;
  - no automounted tokens except the operator's;
  - the feed token mounted as a file;
  - a backup CronJob.
- **Task B: the drill.**
  - `helm upgrade --install --wait` healthy within 180 s.
  - The board loads through the Gateway.
  - Kill `db-0`: the board recovers within 90 s with rows intact.
  - Roll to 1.0.1 with zero failed requests; a bad 1.0.2 stalls and is rolled back.
  - `drain` is refused by the PDB.
  - A backup run restores with matching counts.
  - Prometheus shows the api targets up.

### 7.2 What each part ends with

| Part | Chapters | The learner can now | Busboard state |
|---|---|---|---|
| From Compose to the cluster | 0 to 4 | Read and write any object, explain the control loop, run pods, Deployments and Services | api and cache in the cluster |
| Busboard on Kubernetes | 5 to 9 | Configure, persist, migrate and health-check a five-service app | Full live board on NodePort, probes right |
| Day-2 operations | 10 to 14 | Debug, size, roll out, roll back, autoscale and back up | Sized, autoscaled, backed up |
| Exposed and protected | 15 to 19 | Gateway API and canaries, RBAC, pod security, NetworkPolicy, PDBs | Behind a Gateway, locked down |
| Observe, package and ship | 20 to 24 | Monitor, template, package, extend and release | Busboard 1.0 chart, release checklist green |

### 7.3 Coverage of the exam syllabi

- **CKAD:** every competency is practised: images (0), workloads (3, 7, 14), sidecar and init (2), volumes (6, 7),
  blue/green and canary (12, 15), rolling updates (12), Helm (22), Kustomize (21), deprecations (lesson in 1 and 15),
  probes (9), CLI monitoring and logs (10, 20), debugging (10), CRDs and operators (23), authn/authz/admission (16, 17),
  requests/limits/quotas (11), ConfigMaps and Secrets (5), ServiceAccounts (16), SecurityContexts (17), NetworkPolicy
  (18), Services (4), Ingress and Gateway (15).
- **CKA:** Troubleshooting (10, 9, 20), Workloads & Scheduling (3, 11, 12, 13, 19), Storage (6, 7), Services &
  Networking (4, 15, 18; CoreDNS in 4), RBAC, Helm, Kustomize, CRDs (16, 21, 22, 23). **Not covered hands-on:**
  kubeadm, HA control plane, cluster upgrades, node troubleshooting across machines. These are taught as reading in
  chapter 24 with a pointer to multi-node practice.

---

## 8. LabBox-specific notes for building it

### 8.1 What was tested on `labbox/kube:v1` (9 December 2026, Sysbox, `-m 2g`, this laptop)

| Feature | Result |
|---|---|
| Node Ready, versions | Ready within 35 s in this run (SYSBOX.md: 8 to 20 s); `v1.37.3+k3s1`, `docker://29.10.1`, Helm v4.3.3, cgroup v2 (`cgroup2fs`) |
| Idle footprint | k3s-server 557 MB RSS, dockerd 120 MB, CoreDNS 63 MB, local-path 44 MB. With Traefik, metrics-server and about 10 small pods: **856 MiB anon** in the machine's cgroup. |
| NetworkPolicy (k3s kube-router) | **Enforced**: ingress default-deny, label-based allow, egress deny with DNS allowed |
| Native sidecar | Works: sidecar log tail running alongside the app |
| OOMKilled | Works: exit 137, reason `OOMKilled` at a 64 MiB limit |
| In-place resize | Works with the strategic patch; cgroup values change; no restart |
| Pod Security Admission | Works: `restricted` rejects a plain busybox pod with a full list |
| ValidatingAdmissionPolicy | Works: CEL rule denies a Deployment without memory limits; MutatingAdmissionPolicy API present (v1) |
| `kubectl debug` (ephemeral, `--target`) | Works: sees the target's processes |
| local-path PVC | Works: Bound, host path under `/var/lib/rancher/k3s/storage/` |
| NodePort | Works on 127.0.0.1 and the node IP |
| ServiceLB | Works: external IP = node IP; reachable on 127.0.0.1 |
| PDB and drain | Works: drain refused by PDB until timeout |
| Gateway API with Traefik | Works after installing the vendored CRD and Traefik charts with Helm (image override needed). The default Gateway accepts only same-namespace routes. Own Gateway in the app namespace: `Programmed=True`, HTTPRoute 200; wrong Host 404. |
| metrics-server | Works from `rancher/mirrored-metrics-server:v0.9.1` with `--kubelet-insecure-tls` |
| Restarting k3s | Pods keep running (they are Docker containers) |
| **`kubectl port-forward`** | **Fails: "socat not found".** Works after installing `socat`. |
| **Node capacity** | **Reports host values: 16 CPU, 15 GiB**, despite the 2 GiB machine limit |
| Allocatable fix | `kubelet-arg: system-reserved=memory=<host minus limit plus 512Mi>,cpu=<host minus 2>` gave allocatable 2 CPU / 1.5 GiB, and a 2Gi pod went Pending "Insufficient memory" |

### 8.2 Changes to make in the course image (`labbox/kube` or a course image on top)

1. **Install `socat`** (apt at image build). Without it, port-forward (used in the lessons and by learners all the
   time) is broken.
2. **Right-size the node at start.** In `labbox-machine`, before starting k3s:
   - read `memory.max` and `cpu.max` of the machine's cgroup;
   - append `kubelet-arg: ["system-reserved=memory=<host minus limit plus about 512Mi>Mi,cpu=<host CPUs minus
     machine CPUs>"]` to a drop-in config;

   This makes scheduling, "Insufficient memory" and requests meaningful (chapter 11). Without it, the scheduler
   believes there are 15 GiB. The kubelet's eviction thresholds also follow host memory, so they will never fire.
3. **Protect the control plane from the machine's OOM killer.** At 2 GiB the kernel kills the biggest process in the
   machine, which is k3s-server. Set `oom_score_adj` of about -900 on k3s and dockerd (`choom`). Also give namespace
   `busboard` a LimitRange (chapter 11 teaches it) and cap HPA at 4.
4. **Enable metrics-server from chapter 0.** Remove it from `disable` in this course's config (27 MiB); `kubectl top`
   helps in every chapter. Keep Traefik and the Helm controller disabled.
5. **Vendor charts and manifests the learner cannot download:**
   - Gateway API CRDs (`gateway-api-crd-1.7.1.tgz`), Traefik (`traefik-42.4.101+up42.4.1.tgz` with
     `image.repository=rancher/mirrored-library-traefik`, `image.tag=3.7.19`; note that chart v40+ moved
     `service.type` to `service.spec.type`).
   - The metrics-server manifest.
   - A Prometheus manifest.

   Copy them to a world-readable `/opt/labbox/charts` (the k3s static folder is root-only territory).
6. **Pre-warm the Docker Hub mirror** with every image the course uses, pinned by digest:
   - System: `rancher/mirrored-pause:3.10.2`, `rancher/mirrored-coredns-coredns:1.15.0`,
     `rancher/local-path-provisioner:v0.0.37`, `rancher/klipper-lb:v0.4.18`,
     `rancher/mirrored-library-busybox:1.38.0`, `rancher/mirrored-metrics-server:v0.9.1`,
     `rancher/mirrored-library-traefik:3.7.19`.
   - App: `postgres:19-alpine`, `redis:8.6-alpine`, `nginxinc/nginx-unprivileged`, `python:3.14-slim`.
   - Tools: `busybox:1.37`, `curlimages/curl`, `nicolaka/netshoot`, `prom/prometheus`.
7. **Busboard images:** build in chapter 0 from vendored wheels (`pip install --no-index --find-links wheels/`), so
   builds are quick and deterministic. The proxy (`packages: [docker, pypi]`) is still needed for chapter 23's kopf
   image, or vendor kopf's wheels too.
8. **Preview:** web on NodePort 30080 (chapters 8 to 14), then the Gateway on port 80 via ServiceLB (15 on). Confirm
   that LabBox Preview can reach a NodePort/hostPort on the machine's address; add a lab.yaml `preview` port for each.

### 8.3 What cannot work here, and the workarounds

| Feature | Why | Workaround |
|---|---|---|
| Multi-node scheduling, node failure, spreading across nodes | One node | Use node labels, taints and required anti-affinity on one node to produce clear Pending reasons (chapter 19). Optional, **not tested**: kwok v0.8.0 (binary baked into the image; its images live on registry.k8s.io) to add fake nodes for scheduling demos. k3d v5.9.0 nested under Sysbox would cost about 300 MB a node: also untested. |
| kubeadm install, upgrades, HA control plane, etcd backup | k3s is preinstalled; state in SQLite (kine) | Reading plus a captured walkthrough in chapter 24. `k3s --cluster-init` gives embedded etcd and `k3s etcd-snapshot` if one lesson wants a snapshot (more memory; untested). |
| Real cloud load balancer | No cloud | ServiceLB assigns the node IP, which is the honest local equivalent. Explain the cloud controller in prose. |
| Installing a CNI (Calico, Cilium) | Flannel is built in; Cilium images on quay.io | Teach CNI as an interface (CKA "extension interfaces"). kube-router enforces policy, so NetworkPolicy itself is fully hands-on. |
| ingress-nginx | Retired; images on registry.k8s.io | Gateway API with Traefik (tested). |
| Argo CD, Flux, prometheus-operator, kube-prometheus-stack, CloudNativePG, official metrics-server, kube-state-metrics images | quay.io, ghcr.io and registry.k8s.io are unreachable | Use Docker Hub mirrors where they exist (`rancher/mirrored-metrics-server`, `rancher/mirrored-kube-state-metrics-kube-state-metrics:v2.17.0`, `prom/prometheus`). Otherwise teach as reading, or `docker load` a tarball baked into the image (verify memory first: Argo CD is heavy for 2 GiB). |
| Helm repositories (Artifact Hub, GitHub Pages) | Not reachable | Vendored chart tarballs; the learner's own chart. Possibly OCI charts on Docker Hub through the proxy (**untested**). |
| `hostUsers: false` (user namespaces) | Nested user namespaces under Sysbox | Untested; reading only. |
| Disk quotas per volume | local-path ignores sizes; node shows host disk (about 930 GB allocatable) | Say so in chapter 6. Clean up dumps in chapter 14. |
| HPA timing | Shared host CPU makes load tests noisy | Generous thresholds: "desired > 2 within 120 s", never exact counts. |

### 8.4 Check-script rules

- Run as root in the machine through `labbox-machine`, with `KUBECONFIG=/etc/rancher/k3s/k3s.yaml`.
- Use `LABBOX_CHAPTER` so only that chapter's checks run.
- Use `kubectl wait` and `rollout status` with explicit timeouts, never sleeps.
- Read JSON, never parse columns.
- Give check pods the label `labbox.check=1`, delete them at the end, and never touch the learner's namespaces
  except for drills the task describes. Drills (scale db to 0, delete a pod, feed to 0) always restore the state in a
  `trap`.
- Timing margins: rollouts 120 s, HPA 120 s, outage recovery 60 to 90 s, eviction checks with `dryRun`.
- Chapters with planted faults (10, 11) set them up in their own namespaces (`ch10-staging`, `ch11`), so the main
  board keeps running.
- **Memory:** the estimate below is a projection, not a measurement; measure on capture.
  - Measured: idle k3s with add-ons and test pods, about 0.85 GiB.
  - Projected Busboard: Postgres 60 to 100 MB, Redis 10 to 20, api 2 x 70, feed 50, web 10, operator 60,
    Prometheus 100 to 150.
  - Projected total: about 1.3 to 1.5 GiB of 2 GiB.
  - Keep: no second copy of the app (staging is built, not applied), HPA max 4, Prometheus retention 2 h.
- **Quoted output must be real:** capture every command output in the lessons on the lab image itself.

---

## Sources

Kubernetes releases and features
- Releases and support: https://kubernetes.io/releases/
- v1.37 release: https://kubernetes.io/blog/2026/08/26/kubernetes-v1-37-release/ ; sneak peek: https://kubernetes.io/blog/2026/07/31/kubernetes-v1-37-sneak-peek/
- v1.36 release: https://kubernetes.io/blog/2026/04/22/kubernetes-v1-36-release/
- v1.35 release: https://kubernetes.io/blog/2025/12/17/kubernetes-v1-35-release ; sneak peek: https://kubernetes.io/blog/2025/11/26/kubernetes-v1-35-sneak-peek/
- v1.33 release (sidecars GA): https://kubernetes.io/blog/2025/04/23/kubernetes-v1-33-release/ ; sidecar tutorial: https://v1-33.docs.kubernetes.io/docs/tutorials/configuration/pod-sidecar-containers/
- ValidatingAdmissionPolicy GA: https://kubernetes.io/blog/2024/04/24/validating-admission-policy-ga/
- Pod Security Admission stable: https://kubernetes.io/blog/2022/08/25/pod-security-admission-stable/ ; PSP history: https://kubernetes.io/blog/2022/08/23/podsecuritypolicy-the-historical-context/
- dockershim: https://kubernetes.io/blog/2022/02/17/dockershim-faq ; https://kubernetes.io/blog/2022/05/03/dockershim-historical-context/ ; https://kubernetes.io/blog/2022/01/07/kubernetes-is-moving-on-from-dockershim/
- Ingress (frozen): https://kubernetes.io/docs/concepts/services-networking/ingress/
- Ingress NGINX retirement: https://kubernetes.io/blog/2025/11/11/ingress-nginx-retirement/ ; statement: https://kubernetes.io/blog/2026/01/29/ingress-nginx-statement/ ; repo: https://github.com/kubernetes/ingress-nginx
- Probes: https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/
- Tutorials: https://kubernetes.io/docs/tutorials/ ; Kubernetes Basics: https://kubernetes.io/docs/tutorials/kubernetes-basics/create-cluster/cluster-intro/
- GitHub releases (API, 9 Dec 2026): https://github.com/kubernetes/kubernetes/releases ; https://github.com/k3s-io/k3s/releases/tag/v1.37.3%2Bk3s1 ; https://github.com/helm/helm/releases/tag/v4.0.0 ; https://github.com/helm/helm/releases ; https://github.com/kubernetes-sigs/gateway-api/releases ; https://github.com/traefik/traefik/releases ; https://github.com/kubernetes-sigs/metrics-server/releases ; https://github.com/kubernetes-sigs/kustomize/releases ; https://github.com/kubernetes-sigs/kwok/releases ; https://github.com/k3d-io/k3d/releases

k3s
- Advanced (Docker runtime, cri-dockerd, rootless): https://docs.k3s.io/advanced
- Networking services (ServiceLB, network policy controller, Traefik, Gateway API): https://docs.k3s.io/networking/networking-services
- k3s 1.37 release notes: https://docs.k3s.io/release-notes/v1.37.X
- k3s launch and CNCF Sandbox: https://www.infoq.com/news/2019/03/rancher-labs-k3s-kubernetes ; https://thenewstack.io/ranchers-k3s-joins-cncf-sandbox-as-first-kubernetes-distribution/ ; https://siliconangle.com/2020/08/26/rancher-labs-k3s-becomes-latest-cncf-sandbox-project/
- Docker Hub tags (API, 9 Dec 2026): https://hub.docker.com/r/rancher/mirrored-metrics-server ; https://hub.docker.com/r/rancher/mirrored-library-traefik ; https://hub.docker.com/_/postgres ; https://hub.docker.com/_/redis ; https://hub.docker.com/r/prom/prometheus
- kopf on PyPI: https://pypi.org/project/kopf/
- LabBox internal: `deploy/SYSBOX.md`, `images/kube/`, and the tests on 9 December 2026 described in section 8.1

History
- 10 Years of Kubernetes: https://kubernetes.io/blog/2024/06/06/10-years-of-kubernetes/
- Borg, Omega, and Kubernetes: https://queue.acm.org/detail.cfm?id=2898444 ; https://research.google/pubs/pub44843/
- IBM history: https://www.ibm.com/think/topics/kubernetes-history
- Docker embraces Kubernetes (Oct 2017): https://techcrunch.com/2017/10/17/docker-gives-into-invevitable-and-offers-native-kubernetes-support ; https://venturebeat.com/2017/10/17/docker-embraces-kubernetes-will-let-customers-run-it-alongside-swarm/
- Mesosphere adds Kubernetes (Sep 2017): https://techcrunch.com/2017/09/06/mesosphere-says-its-not-bowing-to-kubernetes/amp
- CNCF 2017 survey via HPCwire: https://www.hpcwire.com/aiwire/2017/10/18/docker-adds-kubernetes-support/
- Mirantis buys Docker Enterprise: https://techcrunch.com/2019/11/13/mirantis-acquires-docker-enterprise/ ; https://www.techtarget.com/searchitoperations/news/252473923/Docker-Enterprise-spun-off-to-Mirantis-company-restructures
- Apache Mesos in the Attic: https://attic.apache.org/projects/mesos.html

Adoption, waste, case studies, incidents
- CNCF survey 2025: https://www.cncf.io/announcements/2026/01/20/kubernetes-established-as-the-de-facto-operating-system-for-ai-as-production-use-hits-82-in-2025/ ; https://www.cncf.io/blog/2026/01/20/kubernetes-fuels-ai-growth-organizational-culture-remains-the-decisive-factor/ ; https://www.cncf.io/reports/the-cncf-annual-cloud-native-survey/
- CNCF survey 2024: https://cncf.io/announcements/2025/04/01/cncf-research-reveals-how-cloud-native-technology-is-reshaping-global-business-and-innovation/ ; https://cloudnativenow.com/topics/cloudnativedevelopment/cncf-survey-surfaces-steady-pace-of-increased-cloud-native-technology-adoption/
- Datadog 2025: https://www.datadoghq.com/state-of-containers-and-serverless/ ; CIO summary: https://www.cio.com/article/4166659/cloud-modernization-is-advancing-utilization-isnt.html ; Datadog 2020: https://datadoghq.com/container-report-2020
- Cast AI: https://cast.ai/press-release/new-kubernetes-cost-benchmark-report-reveals-persistent-cloud-waste/ ; https://cast.ai/reports/kubernetes-optimization-report/
- Spotify: https://www.cncf.io/case-studies/spotify/ ; adidas: https://www.cncf.io/case-studies/adidas/ ; Pinterest: https://www.cncf.io/blog/2019/07/31/how-creditease-pinterest-slamtec-ant-financial-and-ing-experienced-faster-iterations-and-production-times/
- OpenAI 7,500 nodes: https://openai.com/index/scaling-kubernetes-to-7500-nodes/ ; OpenAI incident 11 Dec 2024: https://status.openai.com/incidents/ctrsv3lwd797
- IngressNightmare: https://wiz.io/blog/ingress-nginx-kubernetes-vulnerabilities

Jobs and certifications
- CKA: https://training.linuxfoundation.org/certification/certified-kubernetes-administrator-cka/ ; program changes: https://training.linuxfoundation.org/certified-kubernetes-administrator-cka-program-changes/
- CKAD: https://training.linuxfoundation.org/certification/certified-kubernetes-application-developer-ckad/ ; curriculum: https://github.com/cncf/curriculum (CKAD_Curriculum_v1.37.pdf)
- Exam reports: https://dev.to/suzuki0430/cka-certified-kubernetes-administrator-exam-report-2026-dont-rely-on-old-guides-mastering-the-534m ; https://kodekloud.com/community/t/cka-exam-2025-few-thoughts-after-taking-killer-sh-exams/482003 ; https://kodekloud.com/community/t/regarding-cka-course-update/468574
- InterviewStack.io: https://interviewstack.io/blog/devops-engineer-skills-companies-want-2026
- ITJobsWatch Kubernetes: https://www.itjobswatch.co.uk/jobs/uk/kubernetes.do
- Scoutify: https://scoutify.com/jobs/devops-engineer/skills/
- PayScale India SRE with Kubernetes: https://www.payscale.com/research/IN/Job=Site_Reliability_Engineer_(SRE)/Salary/d8a2f038/Kubernetes
- OwnYourCareer: https://www.ownyourcareer.in/skills/kubernetes

Courses
- LFS158: https://training.linuxfoundation.org/training/introduction-to-kubernetes/
- LFD259: https://training.linuxfoundation.org/training/kubernetes-for-developers/ ; errors thread: https://forum.linuxfoundation.org/discussion/comment/44130
- LFS258: https://training.linuxfoundation.org/training/kubernetes-fundamentals/
- KodeKloud CKA: https://kodekloud.com/courses/certified-kubernetes-administrator-cka/
- Udemy CKA (mirror of listing): https://www2.ctgoodjobs.hk/Learning/1324425076/udemy/certified-kubernetes-administrator-cka-with-practice-tests ; course: https://www.udemy.com/course/certified-kubernetes-administrator-with-practice-tests/
- Kubernetes for the Absolute Beginners: https://www.udemy.com/course/learn-kubernetes/ ; https://classcentral.com/course/udemy-learn-kubernetes-25011 ; Coursera: https://www.coursera.org/learn/kubernetes-for-absolute-beginners
- Stephen Grider (figures from our Docker research): https://classcentral.com/course/udemy-docker-and-kubernetes-the-complete-guide-24764 ; student notes: https://gh.r-mj.com/aglebionek/DockerAndKubernetesCourse
- Bret Fisher Kubernetes Mastery: https://www.bretfisher.com/kubernetes-mastery/ ; https://www.udemy.com/course/kubernetesmastery/
- Google GKE on Coursera: https://www.coursera.org/learn/google-kubernetes-engine
- IBM on Coursera: https://www.coursera.org/learn/ibm-containers-docker-kubernetes-openshift
- Nigel Poulton: https://www.pluralsight.com/courses/kubernetes-getting-started ; https://pluralsight.com/authors/nigel-poulton
- TechWorld with Nana: https://classcentral.com/course/youtube-kubernetes-tutorial-for-beginners-full-course-in-4-hours-108866
- iximiuz Labs: https://labs.iximiuz.com/pricing ; https://labs.iximiuz.com/courses ; https://labs.iximiuz.com/playgrounds/k3s ; https://labs.iximiuz.com/playgrounds/k0s
- Killercoda: https://killercoda.com/pricing
- Kubernetes the Hard Way: https://github.com/kelseyhightower/kubernetes-the-hard-way
- LearnKube: https://learnkube.com/training ; troubleshooting flowchart: https://learnkube.com/troubleshooting-deployments
