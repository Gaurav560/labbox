:::step{type=story title="One server, one bad night"}
At the end of the Docker course, Busboard 1.0 shipped: five containers (a web front, two copies of the API, the feed
worker that tracks the buses, Postgres and Redis), started by one Compose file on one server at the Varunpur City Bus
depot. Every stop in the city shows its arrivals board, and it works.

Then the questions start, the way they do once something works:

- The server needs a kernel update, which means a reboot. **Who keeps the board running while it reboots?**
- The city is adding a second depot with its own server. **How do five containers spread over two machines, and who
  moves them when one machine dies?**
- Version 1.1 of the API is ready. **How do you replace two running copies without a single stop going blank?**

Compose answers none of these. It starts containers on **one** machine, and once they run, it stops thinking about
them. What the city needs is a program that runs **all the time**, over **many machines**, compares what should be
running with what is, and fixes the difference by itself. That kind of program is called an **orchestrator**, and the
one the industry chose is **Kubernetes**.

In this course you move Busboard from Compose onto Kubernetes, one piece at a time, and run it the way a production
team does: configuration and secrets, storage, health checks, rolling updates, autoscaling, backups, a front door,
security, monitoring and packaging. In the last chapter you release Busboard 1.0 on Kubernetes, and then break it on
purpose to watch it heal.

:::mission
Meet your cluster, build Busboard's images, run the API in a **pod** (the wrapper Kubernetes puts around every
container; this chapter explains it), kill its container and watch Kubernetes bring it back, and find the hidden
container every pod has.
:::
:::

:::step{type=concept title="What Compose cannot do"}
Compose and Kubernetes both start containers from a description in a file. The difference is what happens **after**
they start:

| Question | Compose | Kubernetes |
|---|---|---|
| How many machines? | one | many (a **cluster** of **nodes**) |
| A container crashes | restarts it, if you set a restart policy | restarts it, unless you say otherwise |
| A whole machine dies | everything on it is gone until you act | its work is started again on the other machines |
| A new version | stop the old, start the new (a gap) | replace copies one at a time, no gap |
| "Run three copies" | three copies, once | three copies, **for ever**: if one disappears, a new one is made |
| Who notices a problem? | you | a program that watches all the time |

The last row is the whole idea. In Kubernetes you never say "start a container". You write down **what you want to
exist** (three copies of the API, version 1.1.0, each with 256 MB of memory), and hand that to the cluster. Programs
in the cluster called **controllers** compare what you wanted with what really exists, each time something changes, and
act on the difference. This style is called **declarative**: you declare the result, not the steps. Docker commands are
**imperative**: each one is a step.

One word before the parts of a cluster. Kubernetes never runs a container by itself: it always wraps it in a **pod**.
A pod is one container, or a few that belong together, on one machine and with one network address. For now, read "pod"
as "a running copy of my program". You make your first one in a few minutes.

A Kubernetes cluster has two kinds of parts:

| Part | What it does |
|---|---|
| **control plane** | the brain: an **API server** that stores every object you hand it, a **scheduler** that picks a node for each new pod, and the **controllers** that keep what exists equal to what you asked for |
| **nodes** | the machines that run your containers; on each, a program called the **kubelet** takes orders from the control plane and starts and watches the containers |

Everything is driven through the API server, and the command that talks to it is **`kubectl`** (people say "cube
control" or "cube cuttle"; both are fine).
:::

:::step{type=concept title="What this machine is"}
The machine behind your terminal runs a complete Kubernetes cluster of **one node**: it is the control plane and the
node at once. It uses **k3s**, a small Kubernetes distribution (one program, about 80 MB) that is real, certified
Kubernetes, made for small machines. Big clusters have separate control-plane machines and many nodes; everything you
do here works the same on them.

Ask the cluster for its nodes:

```bash run
kubectl get nodes -o wide
```

```text
NAME   STATUS   ROLES           AGE   VERSION        INTERNAL-IP   EXTERNAL-IP   OS-IMAGE             KERNEL-VERSION             CONTAINER-RUNTIME
lab    Ready    control-plane   10s   v1.37.4+k3s1   10.88.41.68   <none>        Ubuntu 24.04.5 LTS   7.0.0-48-generic (amd64)   docker://29.10.2
```

One node, named `lab`, `Ready`, running Kubernetes **1.37**. Your AGE and address will differ. Read the last column:
**`docker://29.10.2`**. This cluster runs its containers on the same Docker Engine you used all through the Docker
course. That is unusual (most clusters today use a smaller runtime called containerd), and it is a gift for learning:
every pod you start, you can also see with `docker ps`.

`kubectl` is the same program for every cluster, wherever it runs. It can tell its own version and the cluster's:

```bash run
kubectl version
```

```text
Client Version: v1.37.4
Kustomize Version: v5.8.1
Server Version: v1.37.4+k3s1
```

**Is 1.37 the newest Kubernetes?** Not quite, and that is normal. A new minor version comes out about every four
months: 1.37.0 on 26 August 2026, 1.38.0 on 16 December 2026. Distributions such as k3s follow some weeks later; when
this page was written, k3s had no finished 1.38 yet, so this machine runs the newest 1.37. You lose nothing by it:
every minor version gets fixes for about fourteen months (1.37 until 28 October 2027), and the certification exams (CKA
and CKAD) ran on 1.37 in December 2026. Where 1.38 treats something in this course differently, the lesson says so.

**Do you want a cluster on your own computer, too?** This course does not need one. If you like to practise outside this page: with
Docker, `kubectl` and a small free program named **kind** on your computer, `kind create cluster` gives you a cluster in a minute or
two, and `kind delete cluster` throws it away. The last chapter shows how to install all that on each system, how to get more than one
node, and how to bring your own images in.
:::

:::step{type=try title="Build Busboard's images"}
Kubernetes does not build images; it runs them. Busboard's source is in `/workspace/busboard`, exactly as the Docker
course left it, with one change for Kubernetes that chapter 3 explains (the API now starts even when its database is
not there yet). `build.sh` builds its three images on this machine's Docker:

```bash run
cd /workspace/busboard && bash build.sh
```

Docker shows its progress first, step by step, as in the Docker course. The last lines are the result:

```text
Busboard's images on this machine:
busboard-api:1.1.0  179MB
busboard-feed:2.2  141MB
busboard-web:1.1.0  60.2MB
```

One to three minutes the first time (it downloads the Python and nginx base images and Busboard's Python packages), a
few seconds after that.

The API's Dockerfile also has a stage named `test`, from the Docker course. This build skips it, because the final
image takes nothing from it. When you want the API's tests to run, ask for that stage: `docker build --target test api`.
:::

:::step{type=predict title="Guess first" file="00-first-pod/pull-always.yaml" line="1-12"}
:::question
You describe a pod with the image `busboard-api:1.1.0`, which you just built, and the setting `imagePullPolicy: Always`.
You hand it to the cluster. What happens?
:::
- [x] It fails: `Always` asks a registry for the image first, and no registry has it
- [ ] It runs: the image is on this machine, so there is nothing to download
- [ ] It runs, but only after Kubernetes has built the image again from its source
:::explain
`Always` tells the node to ask the image's registry every time it starts the container. `busboard-api` has no registry
in its name, so that means Docker Hub, where nobody ever pushed it. The next step shows the real error.
:::
:::

:::step{type=try title="A pod that cannot start"}
Here is that pod, `00-first-pod/pull-always.yaml`: the image written in full and the policy `Always`. A file like
this, describing an object for Kubernetes, is called a **manifest**:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-solo
spec:
  containers:
    - name: api
      image: busboard-api:1.1.0
      imagePullPolicy: Always
      ports:
        - containerPort: 8080
```

Apply it, wait twelve seconds, and ask:

```bash run
cd /workspace/00-first-pod && kubectl apply -f pull-always.yaml; sleep 12; kubectl get pod api-solo
```

```text
pod/api-solo created
NAME       READY   STATUS         RESTARTS   AGE
api-solo   0/1     ErrImagePull   0          12s
```

(Or `ImagePullBackOff`: the two take turns, as you will see in a moment.) `kubectl describe` explains any object in
words, and its last part, **Events**, is the story of what happened to it:

```bash run
kubectl describe pod api-solo | sed -n "/^Events:/,\$p"
```

```text
Events:
  Type     Reason     Age   From               Message
  ----     ------     ----  ----               -------
  Normal   Scheduled  12s   default-scheduler  Successfully assigned default/api-solo to lab
  Normal   Pulling    11s   kubelet            spec.containers{api}: Pulling image "busboard-api:1.1.0"
  Warning  Failed     7s    kubelet            spec.containers{api}: Failed to pull image "busboard-api:1.1.0": Error response from daemon: pull access denied for busboard-api, repository does not exist or may require 'docker login': denied: requested access to the resource is denied
  Warning  Failed     7s    kubelet            spec.containers{api}: Error: ErrImagePull
  Normal   BackOff    6s    kubelet            spec.containers{api}: Back-off pulling image "busboard-api:1.1.0"
  Warning  Failed     6s    kubelet            spec.containers{api}: Error: ImagePullBackOff
```

(The `sed` part prints the page from the line `Events:` on; without it you get the whole description. Something that
happens again gets no line of its own, but a count, like `x3 over 40s`. You may also see a line with `Pod sandbox
changed`: the kubelet makes the pod's network anew before another attempt.)

Read it top to bottom: it is this pod's whole life so far. The **scheduler** picked the node `lab`. The
**kubelet** on that node asked Docker to pull the image. Docker answered with the same error you would get from
`docker pull busboard-api:1.1.0`. The kubelet then **backs off**: it tries again after 10 seconds, then 20, then 40,
up to five minutes, and the status says `ImagePullBackOff` while it waits. It never gives up, because nothing told it
to: that is the declarative style at work, even on a mistake.

Remove the broken pod before going on:

```bash run
kubectl delete pod api-solo
```
:::

:::step{type=concept title="Pods, manifests and the pull policy"}
A **pod** is the smallest thing Kubernetes runs: **one or more containers that always run together on the same
node**, share one network address and can share folders. Most pods hold one container. You never run a container in
Kubernetes directly; you always run a pod with the container inside it.

This is what happens between your command and a running program, one moment at a time. Press Play:

:::trace{title="One pod, from kubectl apply to a running container"}
| moment | who acts | what it does | STATUS in kubectl get pods |
|---|---|---|---|
| 1 | you | hand the manifest to the API server with `kubectl apply` | |
| 2 | API server | checks the manifest and stores the pod | Pending |
| 3 | scheduler | picks a node with enough room and writes its name on the pod | Pending |
| 4 | kubelet on that node | sees a pod with its name on it, and gets the image if the pull policy says so | ContainerCreating |
| 5 | kubelet | has the container started, and tells the API server | Running |
| 6 | your program | crashes one day | Error |
| 7 | kubelet | starts a new container, because the stored pod still asks for one | Running, RESTARTS 1 |
:::

Your broken pod stopped at moment 4.

Every manifest has the same four top-level fields:

| Field | Means | Here |
|---|---|---|
| `apiVersion` | which version of the API describes this kind of object | `v1`, the core API |
| `kind` | what sort of object | `Pod` |
| `metadata` | its name (and later, labels) | `name: api-solo` |
| `spec` | **what you want**: the desired state | one container, its image, its port |

`kubectl apply -f file.yaml` sends the manifest to the API server, which stores it. From then on the cluster works
to make it true.

`imagePullPolicy` decides when the node downloads the image:

| Policy | Downloads the image | When to use |
|---|---|---|
| `Always` | every time a container starts (Docker then reuses layers it already has) | tags that move, like `latest` |
| `IfNotPresent` | only if it is not on the node yet | fixed version tags, like `1.1.0` |
| `Never` | never; the image must already be on the node | images built on the node itself, like here |

If you leave the policy out, Kubernetes picks `Always` for the tag `latest` (or no tag at all) and `IfNotPresent`
for any other tag. On real clusters, images come from a registry, and `IfNotPresent` with a fixed version tag is the
usual choice. On this machine the images exist only in the local Docker, so `Never` says exactly what is true: if the
image is missing, fail at once with `ErrImageNeverPull` instead of trying the internet.

`containerPort: 8080` is documentation: it says which port the program listens on. Unlike `-p` in Docker, it opens
nothing; the pod's address is reachable inside the cluster whatever you write there. Chapter 4 shows how traffic
reaches a pod.
:::

:::step{type=task task=api_pod title="Your turn: Busboard's API as a pod" file="00-first-pod/api-pod.yaml" line="9-12"}
1. Open `00-first-pod/api-pod.yaml`. Fill the two TODO lines: the API image with its tag (as `build.sh` printed it),
   and the pull policy that never downloads (the table in the step before this one names it).
2. Save the file, apply it from the chapter's folder and wait until it is ready:

```bash run
cd /workspace/00-first-pod && kubectl apply -f api-pod.yaml && kubectl wait --for=condition=Ready pod/api-solo --timeout=60s && kubectl get pod api-solo -o wide
```

```text
pod/api-solo created
pod/api-solo condition met
NAME       READY   STATUS    RESTARTS   AGE   IP           NODE   NOMINATED NODE   READINESS GATES
api-solo   1/1     Running   0          2s    10.252.0.9   lab    <none>           <none>
```

The pod has its own address (`10.252.0.9` here), from the range this cluster gives pods.

The usual slips:

- **`ErrImageNeverPull`**: the image is not on this machine under that name. Run `bash /workspace/busboard/build.sh`
  if you have not, and check that name and tag in the manifest are exactly the ones it printed.
- **`InvalidImageName`**: a typo or a capital letter in the image line. Image names are lower case.
- **`The Pod "api-solo" is invalid: spec: Forbidden: pod updates may not change fields other than ...`**: most of a
  pod cannot be changed once it exists. Delete it (`kubectl delete pod api-solo`) and apply again. Chapter 3 shows
  the object that makes changes easy.

Press **Check**.
:::

:::step{type=try title="Inside the pod"}
The container's output is the pod's log:

```bash run
kubectl logs api-solo
```

```text
INFO: Started server process [1]
INFO: Waiting for application startup.
WARNING: database not reachable at start-up (failed to resolve host 'db': [Errno -3] Temporary failure in name resolution); /health/ready answers 503 until it is
INFO: Application startup complete.
INFO: Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
```

The API started without a database, said so, and carried on. Ask it from inside the pod with `kubectl exec`, which
works like `docker exec`:

```bash run
kubectl exec api-solo -- python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8080/health').read().decode())"
kubectl exec api-solo -- python -c "import urllib.request as u; print(u.urlopen('http://127.0.0.1:8080/api/arrivals').read().decode()[:200])"
```

```text
{"status":"ok"}
{"city":"Varunpur","updated":"21:09:29","served_by":"api-solo","source":"timetable","routes":[{"route":"1","name":"Railway Station to Old Fort","next_min":2,"then_min":10},{"route":"4","name":"Bus Sta
```

The board's answer comes from the timetable (`"source":"timetable"`): there is no feed worker and no Redis yet.
`served_by` is the pod's name, because a pod's hostname is its name.

One thing to notice for later. When this page was written, the same request one second after the pod became `Ready`
failed with `Connection refused`: Kubernetes called the pod ready the moment its process started, before uvicorn was
listening. A pod with no health checks is "ready" as soon as it runs. Chapter 9 teaches Kubernetes to ask the app
instead.
:::

:::step{type=history title="From Borg to Kubernetes"}
Google ran its services in Linux containers long before Docker existed. In 2006 its engineers proposed a kernel
feature to "track and charge utilization of system resources" for groups of processes; it became **cgroups**, the
limits you met in chapter 1 of the Docker course. To run hundreds of thousands of jobs on those containers, Google
built an internal cluster manager called **Borg**, and later a successor called **Omega**.

In 2013, after Docker made containers popular outside Google, a few Google engineers who knew Borg (Joe Beda, Brendan
Burns and Craig McLuckie, with Brian Grant and Tim Hockin among the early team) started an open-source version. The
first commit to **Kubernetes** landed on **6 June 2014**: 250 files of Go, Bash and Markdown. Four days later Google's
Eric Brewer announced it at DockerCon. Version **1.0** came on **21 July 2015**, and Google gave the project to a new
foundation made for it, the **Cloud Native Computing Foundation** (CNCF), under the Linux Foundation. Kubernetes was
its first project.

For three years three orchestrators competed: Docker's own **Swarm**, **Mesos** with Marathon, and Kubernetes. In
**October 2017** Docker announced built-in Kubernetes support next to Swarm, and the press called the "orchestration
war" over. Mesos was retired by Apache in 2025.

Two more turns matter for this machine. In **2019** Rancher Labs released **k3s**, Kubernetes packed into one small
program for small machines; it is what runs here. In **May 2022**, Kubernetes 1.24 removed "dockershim", its built-in
way of talking to Docker, so most clusters moved to **containerd** (which Docker itself uses underneath). k3s still
offers Docker through a separate adapter, **cri-dockerd**, which is how this cluster's pods appear in `docker ps`.

A helmsman holds a course by small, constant corrections: look at the compass, turn the wheel a little, look again. Kubernetes' controllers steer the same way, for ever comparing what is with what should be, which is why the name fits so well.

:::photo{src="/lesson-images/kubernetes/helmsman-at-the-wheel.webp" alt="An engraving of a sailor in a heavy coat at a large ship's wheel, steering at night with a full moon behind him" credit="Internet Archive Book Images" license="No known copyright restrictions" source="https://commons.wikimedia.org/wiki/File%3ABallads_of_bravery_%281877%29_%2814598377468%29.jpg"}
At the wheel: from Ballads of Bravery, 1877.
:::

The name is Greek, κυβερνήτης (kybernḗtēs): the helmsman who steers a ship, which is why the logo is a ship's wheel.
It has seven spokes, a nod to the project's internal code name, "Project Seven", after a Star Trek character who was
once part of the Borg. "K8s" is the name with its eight middle letters counted instead of written.
:::

:::step{type=concept title="Every pod has two containers"}
Look at `api-solo` from Docker's side:

```bash run
docker ps --filter name=_api-solo_ --format "table {{.Names}}\t{{.Status}}"
```

```text
NAMES                                                             STATUS
k8s_api_api-solo_default_33b64066-4141-4b64-8e77-ae907e83a684_0   Up 5 seconds
k8s_POD_api-solo_default_33b64066-4141-4b64-8e77-ae907e83a684_0   Up 6 seconds
```

One pod, **two** containers. Their names follow one pattern: `k8s_`, the container's name in the pod, the pod's name,
its namespace (`default`), the pod's unique id, and an attempt number. So the first is the container `api` of the pod
`api-solo`: your program. The second, `POD`, is one you never asked for. It runs a tiny image called **pause**.

The pause container does almost nothing: it starts, then sleeps until the pod is deleted. Its job is to **hold the
pod's network**. Kubernetes creates it first, gives it the pod's address, and starts every other container of the pod
**inside the pause container's network**. Ask Docker how the API container was started, and for the pause container's id:

```bash run
docker inspect -f "{{.HostConfig.NetworkMode}}" $(docker ps -q --filter name=k8s_api_api-solo) | cut -c1-22; docker ps -q --filter name=k8s_POD_api-solo
```

```text
container:363090e3790a
363090e3790a
```

`container:363090e3790a` is Docker's way of saying "share that container's network", the same as `docker run
--network container:<id>`. So when the API container crashes and is replaced, the pod keeps its address, because the
address never belonged to the API container. That is also why all containers in a pod can talk to each other on
`127.0.0.1`: they share one network.
:::

:::step{type=try title="A killed container comes back, a deleted pod does not" file="00-first-pod/clock.yaml" line="1-11"}
Kubernetes is said to heal what breaks. Try it on a pod that does not matter. `clock.yaml` describes a pod named `clock`
with one container, `ticker`, that prints the time every five seconds:

```bash run
cd /workspace/00-first-pod && kubectl apply -f clock.yaml && kubectl wait --for=condition=Ready pod/clock --timeout=60s; docker ps --filter name=_clock_ --format "table {{.Names}}\t{{.Status}}"
```

```text
pod/clock created
pod/clock condition met
NAMES                                                             STATUS
k8s_ticker_clock_default_31fa48fb-1dfc-4877-af61-cc4192f97eb4_0   Up Less than a second
k8s_POD_clock_default_31fa48fb-1dfc-4877-af61-cc4192f97eb4_0      Up 1 second
```

Now go behind Kubernetes' back: kill the container with Docker, and look again four seconds later:

```bash run
docker kill $(docker ps -q --filter name=k8s_ticker_clock); sleep 4; kubectl get pod clock; docker ps --filter name=_clock_ --format "table {{.Names}}\t{{.Status}}"
```

```text
960da5bde1ae
NAME    READY   STATUS    RESTARTS     AGE
clock   1/1     Running   1 (4s ago)   7s
NAMES                                                             STATUS
k8s_ticker_clock_default_31fa48fb-1dfc-4877-af61-cc4192f97eb4_1   Up 3 seconds
k8s_POD_clock_default_31fa48fb-1dfc-4877-af61-cc4192f97eb4_0      Up 5 seconds
```

There is a **new** `ticker` container (its name ends in `_1`: attempt 1), the pod shows `RESTARTS 1`, and the pause
container (still `_0`) was never touched. The kubelet noticed that the container had died and started another, because
the stored pod still says it should run. The pod remembers how the last one ended:

```bash run
kubectl get pod clock -o jsonpath='{.status.containerStatuses[0].lastState}{"\n"}'
```

```text
{"terminated":{"containerID":"docker://960da5bde1ae5096fe139736d54405f090b49f297a35b766ee93720c922c22f8","exitCode":137,"finishedAt":"2026-12-23T21:09:34Z","reason":"Error","startedAt":"2026-12-23T21:09:33Z"}}
```

Exit code 137 is 128 + 9: killed by `SIGKILL`, as in the Docker course. (`-o jsonpath=...` prints one field of the pod
instead of the table; chapter 1 explains it.)

Now delete the pod itself, through Kubernetes:

```bash run
kubectl delete pod clock; kubectl get pod clock; docker ps --filter name=_clock_ --format "{{.Names}}" | wc -l
```

```text
pod "clock" deleted from default namespace
Error from server (NotFound): pods "clock" not found
0
```

Gone, both containers (`0` are left), and **nothing brings it back**. The kubelet restarts the containers of a pod that
should exist; you just told the cluster that this pod should not exist. A pod on its own (a "bare pod") has no one
watching over it as a whole: if its node died, it would be gone too. Chapter 3 introduces the object that keeps a
number of pods alive for you, and from then on you will almost never create a pod by hand.
:::

:::step{type=task task=kill_and_pause title="Your turn: kill it, and name the pause image" file="00-first-pod/answers.txt" line="2"}
Do the same to Busboard's API, and look closer at the hidden container.

1. Find `api-solo`'s API container with `docker ps`: its name starts with `k8s_api_api-solo`. Kill it with
   `docker kill`, as you killed `ticker`. Kill only that one, not the pause container.
2. Run `kubectl get pod api-solo` until it says `1/1` and `Running` again, with a 1 (or more) under RESTARTS.
3. Find out which **image** `api-solo`'s pause container runs. `docker ps` without `--format` prints an IMAGE column;
   the pause container's name starts with `k8s_POD_api-solo`. Open `00-first-pod/answers.txt` and write the image after
   `pause_image:`, exactly as `docker ps` shows it, with its tag.

What you will see when it worked: one restart in `kubectl get pod api-solo`, and in `docker ps` an API container whose
name ends in `_1` beside a pause container whose name still ends in `_0`.

The usual slips:

- **`docker: 'docker kill' requires at least 1 argument`**: the filter found no container, so the brackets were empty. Run the
  `docker ps` part alone and look at the names.
- **`Error` or `CrashLoopBackOff` in the STATUS column**: you looked in the moment between the two containers. After
  several kills the kubelet waits longer before each new start (10 seconds, then 20, then 40). Ask again a little later.
- **The pause container ends in `_1`**: that was the one you killed. The pod then loses its network, so Kubernetes
  replaces everything in it. Delete the pod, apply `api-pod.yaml` again and kill the API's container.

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
You kill a pod's app container with `docker kill`. What happens to the pod's IP address?
:::
- [ ] It changes: the new container brings its own network and a new address
- [ ] It is gone until you apply the pod's manifest again
- [x] It stays: the pause container holds it, and that one still runs
:::explain
The pause container holds the pod's network for its whole life. App containers come and go inside that network.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What is the difference between `docker kill` on the app container and `kubectl delete pod api-solo`?
:::
- [ ] There is none in the end: the kubelet starts a new container after both, a few seconds later
- [x] After the kill a new container starts; after the delete the pod is gone for good
- [ ] After the kill the pod is gone for good; the delete only restarts its container
:::explain
Kubernetes acts on what you asked for, not on what happened. The stored pod still asked for a running container after
the kill. Deleting the pod removed the request itself.
:::
:::

:::step{type=recap}
You can now:

- say what an orchestrator does that Compose does not: many machines, desired state kept for ever, replacement
  without gaps;
- name the parts of a cluster: the control plane (API server, scheduler, controllers) and nodes (the kubelet);
- read `kubectl get nodes -o wide`, and know this cluster runs its pods on the machine's own Docker;
- write a pod manifest (`apiVersion`, `kind`, `metadata`, `spec`) and choose an `imagePullPolicy`;
- apply it, wait for it, read its logs and events, and run commands in it with `kubectl exec`;
- follow a pod from `kubectl apply` through the API server, the scheduler and the kubelet to a running container;
- explain the pause container, and why a killed container comes back while a deleted pod does not;
- tell the story from Borg (Google) to Kubernetes 1.0 (2015), the orchestration war, k3s and the end of dockershim.

Next, chapter 1: the Kubernetes API itself. You will watch kubectl make plain HTTP calls, learn the difference
between spec and status, and give Busboard its own namespace.
:::
