:::step{type=story title="The feed needs two things first"}
Busboard's feed worker is the program that tracks the forty buses and publishes the arrivals every two seconds. It is
picky about its start. It needs its **GPS provider token** in a file before it starts (without it, it refuses to
run), and it needs **Redis** to write to (without it, it retries every two seconds and publishes nothing).

In Compose, the token was a secret file and Redis was another service that `depends_on` started first. In Kubernetes
there is no `depends_on` between pods. But inside one pod you can say exactly what runs first, what runs beside your
program, and what happens when something fails. That is this chapter: the inside of a pod.

:::tip
**This chapter starts** with the namespace `busboard` and the pod `api-solo` in it, as chapter 1 left them. Did you skip chapters,
or is this a new machine? Then the page adds what is missing, in a minute or two. Is a task of chapter 1 still open? Then put the
cluster to this start yourself: `bash /lab/setup/busboard.sh 2`. Your files in `/workspace` stay.
:::

:::mission
Watch a container crash in a loop and read why, give the feed a token through an init container and its own Redis
as a sidecar, and fix a job that can never finish.
:::
:::

:::step{type=try title="A container that keeps crashing"}
Run the feed as a bare pod, with no token, and watch:

```bash run
kubectl run feed-bare -n busboard --image=busboard-feed:2.2 --image-pull-policy=Never; sleep 25; kubectl get pod feed-bare -n busboard
```

```text
pod/feed-bare created
NAME        READY   STATUS   RESTARTS      AGE
feed-bare   0/1     Error    2 (20s ago)   25s
```

(`kubectl run` makes a one-container pod from the command line: handy for experiments, never for anything you keep.)
One or two restarts in 25 seconds, and between attempts the status says `Error`, then `CrashLoopBackOff`. The program's own
words are in its log:

```bash run
kubectl logs feed-bare -n busboard | tail -1
```

```text
feed: no GPS provider token at /run/secrets/feed_token: give the container the feed_token secret
```

The kubelet says in the pod's events that it waits longer each time:

```bash run
kubectl get events -n busboard --field-selector involvedObject.name=feed-bare,reason=BackOff -o custom-columns=COUNT:.count,MESSAGE:.message | cut -c1-90
```

```text
COUNT   MESSAGE
2       Back-off restarting failed container feed-bare in pod feed-bare_busboard(2f5fe90f-
```

**CrashLoopBackOff** is not an error of its own. It means "this container keeps exiting, so I wait longer before each
new start". The wait starts at 10 seconds and doubles (20, 40, 80...) up to **5 minutes**, and resets once the
container has run for 10 minutes without trouble. The waiting protects the node from a program that dies instantly a
thousand times a minute. The fix is never in Kubernetes: it is whatever the log says. Here, the token.

Two ways to read the log of a crashing container:

| Command | Shows |
|---|---|
| `kubectl logs POD` | the current attempt, or the last one if the container is stopped and waiting |
| `kubectl logs POD --previous` | the attempt before the current one: what you want when it has restarted and runs again |

On this cluster the kubelet keeps only the most recent dead container, so when a pod is between attempts, plain
`kubectl logs` is the one that works.

```bash run
kubectl delete pod feed-bare -n busboard
```
:::

:::step{type=concept title="Restart policies and exit codes"}
A pod's `restartPolicy` decides what the kubelet does when a container exits:

| `restartPolicy` | Restarts a container that... | Used by |
|---|---|---|
| `Always` (the default) | exited for any reason, even with code 0 | servers: the API, the feed, nginx |
| `OnFailure` | exited with a code other than 0 | jobs that should retry until they succeed |
| `Never` | never | jobs where you want to see each failure as it is |

The exit code says why a container stopped, as in the Docker course:

| Code | Means |
|---|---|
| `0` | finished normally |
| `1`, `2`, `3`... | the program reported an error itself (the feed: `1`, no token) |
| `137` | 128 + 9: killed with `SIGKILL` (chapter 0's `docker kill`, or out of memory: chapter 11) |
| `143` | 128 + 15: stopped with `SIGTERM` and did not handle it |

The pod's `STATUS` column is a summary written for people. The real data is per container, in
`status.containerStatuses`: its `state` (`waiting`, `running` or `terminated`, with a reason), its `lastState` and
its `restartCount`.
:::

:::step{type=concept title="Init containers and sidecars"}
A pod's spec can have three kinds of container:

| Kind | Listed under | Starts | Runs |
|---|---|---|---|
| **init container** | `initContainers` | first, one at a time, in order | to completion; the next starts only when this one exits with 0 |
| **sidecar** | `initContainers`, with `restartPolicy: Always` | in its place in that order, but the next one starts as soon as it is **started**, not finished | for the whole life of the pod, beside the app; stopped **after** the app |
| **app container** | `containers` | after every init container and sidecar | for the life of the pod |

The word comes from motorcycles. A sidecar is bolted to the side of the machine, goes wherever it goes, and carries what the rider needs: this one carried a patrolman's tools and spare parts. A sidecar container lives and travels with the app's container in the same way.

:::photo{src="/lesson-images/kubernetes/motorcycle-sidecar.webp" alt="A yellow vintage motorcycle with a matching sidecar marked AA, a man in an old uniform and cap opening the sidecar's lid" credit="Walter Baxter" license="CC BY-SA 2.0" source="https://commons.wikimedia.org/wiki/File%3AA_vintage_AA_Patrol_motorcycle_and_sidecar_-_geograph.org.uk_-_3673248.jpg"}
A vintage AA patrol motorcycle and sidecar: the sidecar carried the patrolman's kit.
:::

An **init container** prepares something the app needs: writes a config file, waits for a database, fixes
permissions on a folder. Because it is a separate image, it can hold tools (a shell, curl) the app's image does not.

A **sidecar** is a helper that runs **next to** the app for the app's whole life: a local cache, a proxy that adds TLS,
a program that ships logs, an agent that refreshes a token. Sidecars were a pattern long before Kubernetes had a word
for them; people listed them as ordinary containers. That worked for servers but caused two old problems: nothing
guaranteed the helper was up before the app, and a **Job** never finished, because a job waits for all of its
containers to exit and a helper never does. The fix, called **native sidecars**, arrived in Kubernetes 1.28 (2023)
and became stable in **1.33** (April 2025): an init container with its own `restartPolicy: Always`.

In a manifest it looks like this. Here a shop's web server gets a helper that sends its log files to another server:

```yaml
spec:
  initContainers:
    - name: log-shipper
      image: example.com/log-shipper:3.1
      restartPolicy: Always        # this one line makes the init container a sidecar
  containers:
    - name: shop
      image: example.com/shop:2.0
```

`restartPolicy` stands inside the entry of `log-shipper`, so it is that container's own policy, not the pod's.

Containers in one pod share what chapter 0 showed: one network (they reach each other on `127.0.0.1`) and, if you
give them one, a **volume**. The simplest is an `emptyDir`: an empty folder made when the pod starts and deleted when
it ends, which any of the pod's containers can mount:

```yaml
spec:
  volumes:
    - name: secrets
      emptyDir: {}
  initContainers:
    - name: render-config          # writes /secrets/feed_token
      volumeMounts:
        - { name: secrets, mountPath: /secrets }
  containers:
    - name: feed                   # reads it at /etc/feed/feed_token
      volumeMounts:
        - { name: secrets, mountPath: /etc/feed, readOnly: true }
```

The same folder can sit at a different path in each container.
:::

:::step{type=predict title="Guess first" file="02-inside-a-pod/k8s/feed-proto.yaml" line="15-39"}
:::question
`feed-proto.yaml` has the init container but no Redis yet. You apply it. What does the pod do?
:::
- [x] It runs: the feed starts with its token and tries to reach Redis again and again
- [ ] It waits: Kubernetes sees that the feed needs Redis and holds the pod back until there is one
- [ ] It crashes in a loop, as `feed-bare` did, with `CrashLoopBackOff` as its status
:::explain
Kubernetes knows nothing about the feed's need for Redis. The token is there, so the feed starts and keeps trying,
every two seconds, without publishing anything. `Running` only means the process is alive, not that it does its job.
:::
:::

:::step{type=try title="The feed with its token"}
Apply the prototype as it is:

```bash run
cd /workspace/02-inside-a-pod && kubectl apply -f k8s/feed-proto.yaml && kubectl wait --for=condition=Ready pod/feed-proto -n busboard --timeout=60s && sleep 6; kubectl get pod feed-proto -n busboard
```

```text
pod/feed-proto created
pod/feed-proto condition met
NAME         READY   STATUS    RESTARTS   AGE
feed-proto   1/1     Running   0          12s
```

Each container has its own log; `-c` picks one:

```bash run
kubectl logs feed-proto -n busboard -c render-config; kubectl logs feed-proto -n busboard -c feed | head -3
```

```text
token written
feed worker started, publishing to redis://127.0.0.1:6379/0
cache not reachable (Error 111 connecting to 127.0.0.1:6379. Connection refused.); trying again
cache not reachable (Error 111 connecting to 127.0.0.1:6379. Connection refused.); trying again
```

The init container wrote the token and exited; the feed found it. Then nothing listens on `127.0.0.1:6379`, inside
this pod's network.

Why does the token go to `/etc/feed`, and not to `/run/secrets` where the Docker course kept it? Because Kubernetes
already uses that folder: it mounts every pod's **service account token** (the pod's own identity for the API, chapter
16) at `/var/run/secrets/kubernetes.io/serviceaccount`, and `/var/run` is `/run`. When this course was written with
the token at `/run/secrets`, read-only, the container could not even start:

```text
error mounting "/var/lib/kubelet/pods/02680d58-.../volumes/kubernetes.io~projected/kube-api-access-vl82d" to rootfs at "/var/run/secrets/kubernetes.io/serviceaccount": ... make mountpoint "/var/run/secrets/kubernetes.io/serviceaccount": mkdirat ... read-only file system
```

So the feed reads its token wherever `FEED_TOKEN_FILE` says, and the manifest says `/etc/feed/feed_token`.
:::

:::step{type=task task=feed_pod title="Your turn: Redis as a sidecar" file="02-inside-a-pod/k8s/feed-proto.yaml" line="25-26"}
1. In `02-inside-a-pod/k8s/feed-proto.yaml`, replace the TODO with a second entry in the list `initContainers`, after
   `render-config`: a sidecar named `cache` that runs the image `redis:8.12-alpine`. It must start before the feed and stay up
   beside it.
2. Most of a pod cannot change once it exists, so delete the old one, then apply and wait:

```bash run
cd /workspace/02-inside-a-pod && kubectl delete pod feed-proto -n busboard; kubectl apply -f k8s/feed-proto.yaml && kubectl wait --for=condition=Ready pod/feed-proto -n busboard --timeout=60s && kubectl get pod feed-proto -n busboard
```

```text
pod "feed-proto" deleted from busboard namespace
pod/feed-proto created
pod/feed-proto condition met
NAME         READY   STATUS    RESTARTS   AGE
feed-proto   2/2     Running   0          7s
```

`2/2`: the sidecar counts as a running container of the pod. A few seconds later the feed publishes, and Redis holds
the 40 buses plus the board:

```bash run
sleep 3; kubectl logs feed-proto -n busboard -c feed | head -2; kubectl exec feed-proto -n busboard -c cache -- redis-cli dbsize
```

```text
feed worker started, publishing to redis://127.0.0.1:6379/0
round 1: 40 buses, arrivals published
41
```

The init containers' story, in order:

```bash run
kubectl get pod feed-proto -n busboard -o jsonpath="{range .status.initContainerStatuses[*]}{.name}: ready={.ready} state={.state}{'\n'}{end}" | cut -c1-120
```

```text
render-config: ready=true state={"terminated":{"containerID":"docker://8d399f71a6fb1db94cab813a9ecd3ad004e12bfbe3de5425c
cache: ready=true state={"running":{"startedAt":"2026-12-23T21:17:15Z"}}
```

`render-config` is terminated (finished, exit code 0); `cache`, also an init container, is running for good.

The usual slips:

- **`cache` under `containers`**: it works by luck (both start at once and the feed retries), but nothing guarantees
  the order. Check asks for a sidecar.
- **`restartPolicy` missing on `cache`**: then it is an ordinary init container, and the pod waits for Redis to
  *finish* before starting the feed. It never does: the pod sits at `Init:1/2` for ever.
- **`restartPolicy` at the wrong indent**: it must be a field of the `cache` entry, not of the pod.

Press **Check**.
:::

:::step{type=try title="A job that never finishes"}
A **Job** runs a pod until it succeeds, then stops (chapter 14 uses them for backups). `seed-once.yaml` loads the
board's city name into a Redis that runs next to it, written the old way, with Redis as a second ordinary container:

```bash run
cd /workspace/02-inside-a-pod && kubectl apply -f k8s/seed-once.yaml; sleep 25; kubectl get job seed-once -n busboard; kubectl get pods -n busboard -l batch.kubernetes.io/job-name=seed-once; kubectl logs -n busboard -l batch.kubernetes.io/job-name=seed-once -c seed
```

```text
job.batch/seed-once created
NAME        STATUS    COMPLETIONS   DURATION   AGE
seed-once   Running   0/1           25s        25s
NAME              READY   STATUS     RESTARTS   AGE
seed-once-w4mjx   1/2     NotReady   0          25s
OK
```

The work is done (`OK` is Redis' answer to `set`), but the job will say `Running` for ever: a job completes when its
pod completes, and a pod completes when **all** its containers have exited. Redis never exits. Before native sidecars,
people worked around this with scripts that killed the helper when the main program finished. Now it is one line.
:::

:::step{type=task task=sidecar_job title="Your turn: a job that finishes" file="02-inside-a-pod/k8s/seed-once.yaml" line="15-21"}
1. In `02-inside-a-pod/k8s/seed-once.yaml`, turn this Redis into a sidecar, as you did for the feed. The job's pod is
   described under `spec.template.spec`, so the new list goes there, at the same indent as `containers`.
2. A job's pod template cannot be changed, so delete the job, apply, and wait:

```bash run
cd /workspace/02-inside-a-pod && kubectl delete job seed-once -n busboard; kubectl apply -f k8s/seed-once.yaml && kubectl wait --for=condition=Complete job/seed-once -n busboard --timeout=60s && kubectl get job seed-once -n busboard && kubectl get pods -n busboard -l batch.kubernetes.io/job-name=seed-once
```

```text
job.batch "seed-once" deleted from busboard namespace
job.batch/seed-once created
job.batch/seed-once condition met
NAME        STATUS     COMPLETIONS   DURATION   AGE
seed-once   Complete   1/1           7s         7s
NAME              READY   STATUS      RESTARTS   AGE
seed-once-h4dd9   0/2     Completed   0          7s
```

Seven seconds. When `seed` exited with 0, the kubelet stopped the sidecar (with `SIGTERM`, as `docker stop` does), and
Redis exited cleanly:

```bash run
p=$(kubectl get pods -n busboard -l batch.kubernetes.io/job-name=seed-once -o name); kubectl get $p -n busboard -o jsonpath="seed exit {.status.containerStatuses[0].state.terminated.exitCode}; cache exit {.status.initContainerStatuses[0].state.terminated.exitCode}{'\n'}"
```

```text
seed exit 0; cache exit 0
```

Press **Check**.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A pod shows `CrashLoopBackOff`. What does it mean, and where do you look for the cause?
:::
- [ ] The image could not be downloaded; the cause is in the pod's events
- [ ] The node has too little memory for the pod; the cause is in the node's description
- [x] The container keeps exiting, and the kubelet waits before each restart; the cause is in its log
:::explain
CrashLoopBackOff is the waiting between restarts. Read `kubectl logs` (or `--previous`) and the last exit code in
`kubectl describe pod`; the program says why it stopped. An image that cannot be downloaded shows `ImagePullBackOff`, and
a pod with no room on any node stays `Pending`.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
What makes an init container a sidecar?
:::
- [ ] Its place as the last entry of the list, right before the app
- [x] Its own `restartPolicy: Always`
- [ ] A volume that it shares with the app's container for as long as the pod lives
:::explain
A native sidecar is an init container with its own restart policy `Always`: it starts in its place in the order, keeps
running beside the app, and is stopped after it. It has been stable since Kubernetes 1.33. Sharing a volume is common
for sidecars, but ordinary containers do it too.
:::
:::

:::step{type=recap}
You can now:

- read a crashing container: `CrashLoopBackOff`, its back-off from 10 seconds to 5 minutes, exit codes, `kubectl logs`
  and `--previous`, events;
- choose a pod's `restartPolicy` (`Always`, `OnFailure`, `Never`);
- use an init container to prepare something before the app starts, sharing an `emptyDir` folder;
- run a helper beside the app as a native sidecar (`initContainers` with `restartPolicy: Always`), started first and
  stopped last;
- explain why a job with an ordinary helper container never finishes, and fix it;
- avoid `/run/secrets` (`/var/run/secrets`) for your own files: Kubernetes mounts the service account token there.

Next, chapter 3: Deployments. You stop making pods by hand and let a controller keep three copies of the API alive,
whatever happens to them.
:::
