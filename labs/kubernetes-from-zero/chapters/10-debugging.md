:::step{type=story title="The staging copy that never worked"}
The city's transport office wants its own copy of Busboard for testing new routes. Another team set it up in a
namespace called `ch10-staging`, from manifests written in a hurry, then left for a conference. Nothing in it works,
and their message says only "pods are red, please have a look".

This is the most common job in Kubernetes: something does not run, and you have to find out why. The cluster always
knows. Every fault leaves evidence in a status, an event or a log, and a short routine, applied in the same order
every time, finds it. This chapter is that routine. When you opened it, its setup planted the broken copy for you.

:::mission
Triage four faults in the staging copy, each from its evidence: an image that cannot be pulled, a container that
keeps crashing, a pod that never starts and a Service that reaches nothing. Use events, logs, an ephemeral debug
container and port-forward along the way.
:::
:::

:::step{type=concept title="A routine, in order"}
Emergency teams facing many casualties do not treat the first person they reach first. They **triage**: a quick look at each, and a coloured tag that sorts them into a few families, each with its own next step. A pod's STATUS column does the same job for faults.

:::photo{src="/lesson-images/kubernetes/triage-tags.webp" alt="Three white triage tags with Japanese writing, each with a tear-off strip of black, red, yellow and green at the bottom" credit="Genppy" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3ATriage_tags_%28Tokyo_Fire_Department%29.jpg"}
Triage tags of the Tokyo Fire Department: one look, one family, one next step.
:::

Search in the order a request travels backwards, cheapest checks first:

1. **Pods.** `kubectl get pods`: is each one `Running` and `READY 1/1`? If not, its STATUS says which family of
   fault it is.
2. **Why.** `kubectl describe pod` (its last lines are the events) and `kubectl logs` (the program's own words).
3. **Services.** Does the Service have endpoints, with the right port? `kubectl get endpointslices`.
4. **The request.** From a pod in the namespace, can you reach the Service? Then the pod directly?

The STATUS column, read as a fault family:

| STATUS | Family | First look at |
|---|---|---|
| `Pending` | the scheduler found no node for it | `describe pod`: `FailedScheduling` and its reason |
| `ContainerCreating` (for long) | a volume, Secret or ConfigMap is missing | `describe pod`: `FailedMount` |
| `ErrImagePull`, `ImagePullBackOff`, `ErrImageNeverPull` | the image | `describe pod`: the pull error |
| `CreateContainerConfigError` | a missing ConfigMap or Secret key referenced by `env` | `describe pod` |
| `CrashLoopBackOff`, `Error` | the program exits | `kubectl logs` (and `--previous`) |
| `Running` with `0/1` | the readiness probe fails | `describe pod`: `Readiness probe failed` |
| `OOMKilled` in the last state | out of memory | chapter 11 |

The whole namespace's warnings, newest last, are one command:

```bash run
kubectl get pods -n ch10-staging; kubectl events -n ch10-staging --types=Warning | cut -c1-150
```

```text
NAME                      READY   STATUS         RESTARTS      AGE
api-79556854c7-rrhxq      0/1     ErrImagePull   0             41s
feed-5d4545659-jdkxw      0/1     Error          2 (38s ago)   40s
report-76dc6858b8-pgds6   0/1     Pending        0             40s
47s                 Warning   FailedScheduling   Pod/report-76dc6858b8-pgds6   0/1 nodes are available: 1 Insufficient memory. preemption: 0/1 nodes a
16s (x2 over 45s)   Warning   Failed             Pod/api-79556854c7-rrhxq      Error: ImagePullBackOff
5s (x3 over 45s)    Warning   BackOff            Pod/feed-5d4545659-jdkxw      Back-off restarting failed container feed in pod feed-5d4545659-jdkxw_c
1s (x3 over 45s)    Warning   Failed             Pod/api-79556854c7-rrhxq      Failed to pull image "busboard-api:latest": Error response from daemon:
1s (x3 over 45s)    Warning   Failed             Pod/api-79556854c7-rrhxq      Error: ErrImagePull
```

Three pods, three families. (`kubectl events` sorts by time; the older `kubectl get events` sorts badly and shows
`<nil>` for some times.) Events are kept for one hour by default, so a fault from yesterday leaves only its status
and logs.

If the staging copy is missing, or you want to start over, plant it again with `sh /lab/setup/10-debugging.sh`.
:::

:::step{type=predict title="Guess first" file="10-debugging/staging.yaml" line="10-28"}
:::question
The staging API uses `image: busboard-api:latest` and no `imagePullPolicy`. Which pull policy does Kubernetes use?
:::
- [ ] Never, because the image is local
- [ ] IfNotPresent, the default
- [x] Always: for the tag latest (or no tag), the default is Always
:::explain
Chapter 0's table: no policy plus `latest` means `Always`. And there is no `busboard-api:latest` here at all: build.sh
tags `1.1.0`.
:::
:::

:::step{type=try title="Fault 1 and fault 2: the evidence"}
**The API.** Its Deployment, as the cluster stored it:

```bash run
kubectl get deploy api -n ch10-staging -o jsonpath="{.spec.template.spec.containers[0].image} {.spec.template.spec.containers[0].imagePullPolicy}{'\n'}"
```

```text
busboard-api:latest Always
```

`Always` was filled in by the API server: nobody wrote it. Two problems in one line: the policy sends the node to
Docker Hub, and the tag `latest` does not exist on this machine either (`docker images busboard-api` lists only
`1.1.0`). `latest` is just a tag name, not "the newest", and a classic source of surprises: it moves when someone
pushes, so two nodes can run two different "latest" images.

**The feed.** It keeps exiting, so its own log is the evidence:

```bash run
kubectl logs -n ch10-staging deploy/feed | tail -1
```

```text
feed: no GPS provider token at /etc/feed/feed_token: give the container the feed_token secret
```

The volume is there, from a Secret named `feed-token`. What does that Secret hold?

```bash run
kubectl get secret feed-token -n ch10-staging -o jsonpath="{.data}" | jq -c keys
```

```text
["token"]
```

A Secret's keys become **file names** in its volume (chapter 5), so this volume holds `/etc/feed/token`, and the feed
reads `/etc/feed/feed_token`. You cannot look inside a crashing container to confirm it:

```bash run
kubectl exec -n ch10-staging deploy/feed -- ls /etc/feed
```

```text
error: unable to upgrade connection: container not found ("feed")
```

`exec` needs a running container, and this one lives a second at a time. Two fixes would work: recreate the Secret
with the right key (`--from-file=feed_token=...`), or keep it and map the key to the right file name in the volume
(`items: [{key: token, path: feed_token}]`).
:::

:::step{type=task task=fix_two title="Your turn: the API and the feed" file="10-debugging/answers.txt" line="1-4"}
1. Fix the API in `10-debugging/staging.yaml`: the tag `build.sh` made, and the pull policy that never pulls.
2. Fix the feed's Secret: recreate it with the key `feed_token` (the `--dry-run=client -o yaml | kubectl apply -f -`
   idiom of chapter 8 replaces it in place), then restart the feed so its pod mounts the new one.
3. Apply and wait:

```bash run
cd /workspace/10-debugging && kubectl apply -f staging.yaml && kubectl create secret generic feed-token -n ch10-staging --from-file=feed_token=../busboard/secrets/feed_token.txt --dry-run=client -o yaml | kubectl apply -f - && kubectl rollout restart deployment/feed -n ch10-staging && kubectl rollout status deployment/api -n ch10-staging && kubectl rollout status deployment/feed -n ch10-staging && kubectl get pods -n ch10-staging
```

```text
...
deployment "feed" successfully rolled out
NAME                      READY   STATUS        RESTARTS      AGE
api-6569954d47-8j7vm      1/1     Running       0             1s
api-79556854c7-rrhxq      0/1     Terminating   0             57s
feed-5d4545659-jdkxw      0/1     Terminating   3 (43s ago)   56s
feed-c979b6cb5-5kw6n      1/1     Running       0             1s
report-76dc6858b8-pgds6   0/1     Pending       0             56s
```

(Shortened at the start.) Applying the Secret printed a warning about a missing `last-applied-configuration`
annotation: it was made with `create`, as chapter 1 explained, and apply fixes that by itself.

4. In `10-debugging/answers.txt`, name each cause with one of the words listed in the file.

Press **Check**.
:::

:::step{type=try title="Fault 3: a pod with no room"}
The report pod is `Pending`. Its events have the scheduler's reason, and its spec what it asked for:

```bash run
kubectl describe pod -n ch10-staging -l app=report | grep -A1 Requests; kubectl get node lab -o jsonpath="allocatable memory: {.status.allocatable.memory}{'\n'}"
```

```text
    Requests:
      memory:     3Gi
allocatable memory: 1573696Ki
```

It asks for 3 GiB of memory, and the node can hand out 1.5 GiB (1,573,696 KiB) in total. "0/1 nodes are available:
1 Insufficient memory" means just that: no node has enough room. A request is a **reservation** (chapter 11 explains
it in full), so a pod is placed only where its request fits. A `Pending` pod is never retried "harder": it waits until
a node has room, or someone lowers the request. Cluster autoscalers on clouds react to exactly this event by adding a
node.

(This fault exists only because LabBox sizes the node to your 2 GB machine: the kubelet itself would report the
server's whole 15 GB, and the 3 GiB pod would have been scheduled. Chapter 1 showed the reservation in `/configz`.)
:::

:::step{type=try title="Fault 4: a Service that reaches nothing"}
With the API running, ask its Service from a pod in the namespace:

```bash run
kubectl run t -n ch10-staging --image=busybox:1.37 --restart=Never -- sh -c 'wget -qO- -T 4 http://api/health 2>&1; echo exit $?' >/dev/null; sleep 8; kubectl logs t -n ch10-staging; kubectl delete pod t -n ch10-staging
```

```text
wget: download timed out
exit 1
```

The pod runs and is ready. The Service:

```bash run
kubectl get endpointslices -n ch10-staging; kubectl describe svc api -n ch10-staging | grep -E "^(TargetPort|Endpoints)"; kubectl get pod -n ch10-staging -l app=api -o jsonpath="{.items[0].spec.containers[0].ports}{'\n'}"
```

```text
NAME        ADDRESSTYPE   PORTS     ENDPOINTS                 AGE
api-v8lrb   IPv4          <unset>   10.252.0.93,10.252.0.95   57s
TargetPort:               web/TCP
Endpoints:                10.252.0.95
[{"containerPort":8080,"name":"http","protocol":"TCP"}]
```

Subtler than chapter 4's typo. The selector is right, so the slice lists the pod's address, but **`PORTS <unset>`**.
The Service's `targetPort: web` is a **name**, which means "the container port called `web`", and the container's port
is called `http`. Named target ports are a good idea (the container's port number can change without touching the
Service), and a name that matches nothing leaves the Service with addresses but no port to send to.
:::

:::step{type=concept title="Ephemeral containers and port-forward"}
Two tools for looking inside, both worth having in your fingers.

**`kubectl debug`** adds an **ephemeral container** to a running pod: a temporary container, from any image, that
joins the pod's network and (with `--target`) sees the target container's processes. It is made for slim images like
the API's, which has no shell tools at all:

```bash run
p=$(kubectl get pod -n ch10-staging -l app=api -o name); kubectl exec -n ch10-staging $p -- ps
```

```text
command terminated with exit code 127
```

127 is "command not found": `python:3.15-slim` has no `ps`. Bring one along:

```bash run
kubectl debug -n ch10-staging $p -it --image=busybox:1.37 --target=api -- sh -c "ps; wget -qO- 127.0.0.1:8080/health; echo"
```

```text
warning: couldn't attach to pod/api-6569954d47-8j7vm, falling back to streaming logs: unable to upgrade connection: container debugger-f9bt6 not found in pod api-6569954d47-8j7vm_ch10-staging
PID   USER     TIME  COMMAND
    1 10001     0:00 {uvicorn} /opt/venv/bin/python /opt/venv/bin/uvicorn app.m
   73 root      0:00 sh -c ps; wget -qO- 127.0.0.1:8080/health; echo
  135 root      0:00 ps
{"status":"ok"}
```

(The warning: the command finished before kubectl could attach, so it showed the output as a log. With an interactive
shell, `-- sh`, you get a prompt.) The debug container sees uvicorn as process 1, running as uid 10001 (the Docker
course's non-root user), and reaches it on `127.0.0.1`. Ephemeral containers cannot be removed from a pod; they stop
when their command ends, and the pod keeps the record until it is replaced.

**`kubectl port-forward`** opens a tunnel from a port on your terminal's machine to a port of a pod (or a Service),
through the API server. No Service or NodePort needed:

```bash run
kubectl port-forward -n ch10-staging $p 18080:8080 & sleep 2; curl -s 127.0.0.1:18080/version; echo; kill %1
```

```text
Forwarding from 127.0.0.1:18080 -> 8080
Forwarding from [::1]:18080 -> 8080
{"version":"1.1.0"}
```

That answers the last triage question: "does the pod itself answer?". Yes, so the fault is between the Service and
the pod. (On this cluster, port-forward works because LabBox's Kubernetes image includes `socat`, which k3s needs for it
when running on Docker: it was one of the fixes made while building this course.)
:::

:::step{type=task task=fix_other_two title="Your turn: the report and the Service" file="10-debugging/staging.yaml" line="30-91"}
1. In `10-debugging/staging.yaml`, lower the report's memory request to `16Mi` (it prints a line a minute).
2. Make the Service's `targetPort` name the port the container really has.
3. Apply, and ask the Service again:

```bash run
cd /workspace/10-debugging && kubectl apply -f staging.yaml && kubectl rollout status deployment/report -n ch10-staging && kubectl get endpointslices -n ch10-staging
```

Check looks for no `Pending` pod in `ch10-staging`, a port in the API's EndpointSlice, and an answer from
`http://api/health` inside the namespace.

Keep `ch10-staging` until Check passes; chapter 11 removes it, to give the memory back.

Press **Check**.
:::

:::step{type=history title="Tools for looking inside"}
For its first years Kubernetes had `exec`, `logs` and `describe`, and debugging a slim image meant rebuilding it with
tools inside, or running a privileged pod on the node. **Ephemeral containers** arrived as alpha in 1.16 (2019) and
became stable in **1.25** (August 2022), with `kubectl debug` as their front end; the same command can also copy a pod
with a changed image, or start a debugging pod on a node. The newer **`kubectl events`** command came in 1.23 (2021)
because the old `kubectl get events` sorted and displayed events badly, as you saw.

The routine itself is the field's shared knowledge. Daniele Polencic of LearnKube published a large flowchart, "A
visual guide on troubleshooting Kubernetes deployments", which many teams print and pin up: it starts at "is the pod
running?" and works outwards, exactly like this chapter.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A pod is `Pending` and its events say "0/1 nodes are available: 1 Insufficient memory". What is wrong?
:::
- [ ] The container uses too much memory and was killed
- [x] Its memory request is larger than the room any node has left, so the scheduler cannot place it
- [ ] The node is out of disk
:::explain
Pending means "not placed". The request is a reservation; no node can reserve that much. Lower the request, or add a
node.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`kubectl exec` into a container fails with exit code 127 for `ps`. How do you look at its processes?
:::
- [ ] You cannot: rebuild the image with ps in it
- [x] Add an ephemeral container with tools (kubectl debug --image=busybox:1.37 --target=<container>)
- [ ] Restart the pod with a shell as its command
:::explain
An ephemeral debug container joins the running pod and, with --target, shares the target's process namespace,
without changing or restarting anything.
:::
:::

:::step{type=recap}
You can now:

- triage in order: pods, why, Services, the request;
- read a pod's STATUS as a family of faults, and know where each one's evidence is;
- read a namespace's warnings with `kubectl events --types=Warning`;
- find an image fault (`latest` means `Always`), a Secret key that does not match a file name, a request too big to
  schedule, and a named target port that matches nothing;
- look inside slim containers with `kubectl debug` and an ephemeral container;
- reach a pod directly with `kubectl port-forward`.

Next, chapter 11: requests and limits. You measure what Busboard really uses, reserve it, cap it, watch a program
die at its memory limit, and resize a running pod without restarting it.
:::
