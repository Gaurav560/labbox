:::step{type=story title="The staging copy that never worked"}
The city's transport office wants its own copy of Busboard for testing new routes. Another team set it up in a
namespace called `ch10-staging`, from manifests written in a hurry, then left for a conference. Nothing in it works,
and their message says only "pods are red, please have a look".

This is the most common job in Kubernetes: something does not run, and you have to find out why. The cluster always
knows. Every fault leaves evidence in a status, an event or a log, and a short routine, applied in the same order
every time, finds it. This chapter is that routine. When you opened it, its setup planted the broken copy for you.

:::tip
**This chapter starts** with the broken copy in the namespace `ch10-staging`, next to the healthy Busboard of chapter 9. Did you skip
chapters, or is this a new machine? Then the page adds the healthy one first, in a minute or two. To plant all the faults again at any
time: `sh /lab/setup/10-debugging.sh`. That leaves your own `staging.yaml` as you have changed it; for the broken file as it arrived, run
`cp /lab/setup/10-staging.yaml /workspace/10-debugging/staging.yaml`. And `bash /lab/setup/busboard.sh 10` puts the healthy Busboard back,
too.
:::

:::mission
Triage four faults in the staging copy, each from its evidence: an image that cannot be pulled, a container that
keeps crashing, a pod that never starts and a Service that reaches nothing. Use events, logs, an ephemeral debug
container and port-forward along the way.
:::
:::

:::step{type=concept title="A routine, in order"}
Emergency teams facing many casualties do not treat the first person they reach first. They **triage**: a quick look at
each, and a coloured tag that sorts them into a few families, each with its own next step. A pod's STATUS column does the
same job for faults.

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
kubectl get pods -n ch10-staging; echo; kubectl events -n ch10-staging --types=Warning | cut -c1-150
```

```text
NAME                      READY   STATUS         RESTARTS     AGE
api-79556854c7-l2v2r      0/1     ErrImagePull   0            11s
feed-5d4545659-hdz8q      0/1     Error          1 (6s ago)   11s
report-76dc6858b8-vtctk   0/1     Pending        0            11s

LAST SEEN   TYPE      REASON             OBJECT                        MESSAGE
10s         Warning   FailedScheduling   Pod/report-76dc6858b8-vtctk   0/1 nodes are available: 1 Insufficient memory. preemption: 0/1 nodes are avail
3s          Warning   Failed             Pod/api-79556854c7-l2v2r      Failed to pull image "busboard-api:latest": Error response from daemon: pull ac
3s          Warning   Failed             Pod/api-79556854c7-l2v2r      Error: ErrImagePull
3s          Warning   BackOff            Pod/feed-5d4545659-hdz8q      Back-off restarting failed container feed in pod feed-5d4545659-hdz8q_ch10-stag
2s          Warning   Failed             Pod/api-79556854c7-l2v2r      Error: ImagePullBackOff
```

Three pods, three families. (`kubectl events` sorts by time; the older `kubectl get events` does not.) Events are kept for one hour by default, so a fault from yesterday leaves only its status
and logs.

This chapter takes the first fault apart together with you. The second one is yours, with the same routine; then two more.
:::

:::step{type=predict title="Guess first" file="10-debugging/staging.yaml" line="10-28"}
:::question
The staging API uses `image: busboard-api:latest` and no `imagePullPolicy`. Which pull policy does Kubernetes use?
:::
- [ ] `Never`, because the image was built on this machine
- [ ] `IfNotPresent`, because nobody asked for anything else
- [x] `Always`, because of the tag `latest`
:::explain
Chapter 0's table: no policy plus `latest` means `Always`. And there is no `busboard-api:latest` here at all: build.sh
tags `1.1.0`.
:::
:::

:::step{type=try title="Fault 1, together: the API"}
**What does its status say?** `ErrImagePull` or `ImagePullBackOff`: the family is "the image". The next stop is `describe`,
and there its last lines, the events:

```bash run
kubectl describe pod -n ch10-staging -l app=api | sed -n "/^Events:/,\$p" | cut -c1-230
```

```text
Events:
  Type     Reason     Age               From               Message
  ----     ------     ----              ----               -------
  Normal   Scheduled  21s               default-scheduler  Successfully assigned ch10-staging/api-79556854c7-l2v2r to lab
  Warning  Failed     13s               kubelet            spec.containers{api}: Failed to pull image "busboard-api:latest": Error response from daemon: pull access denied for busboard-api, repository does not exist or may require
  Warning  Failed     13s               kubelet            spec.containers{api}: Error: ErrImagePull
  Normal   BackOff    12s               kubelet            spec.containers{api}: Back-off pulling image "busboard-api:latest"
  Warning  Failed     12s               kubelet            spec.containers{api}: Error: ImagePullBackOff
  Normal   Pulling    0s (x2 over 17s)  kubelet            spec.containers{api}: Pulling image "busboard-api:latest"
```

**What was asked for?** Look at the Deployment as the cluster stored it, not only at the file. The cluster fills in what
the file leaves out:

```bash run
kubectl get deploy api -n ch10-staging -o jsonpath="{.spec.template.spec.containers[0].image} {.spec.template.spec.containers[0].imagePullPolicy}{'\n'}"; docker images busboard-api --format "on this machine: {{.Repository}}:{{.Tag}}"
```

```text
busboard-api:latest Always
on this machine: busboard-api:1.1.0
```

**The cause, in one sentence.** The manifest asks for the tag `latest`, and this machine has only the tag that `build.sh`
made; and because of `latest` the policy is `Always` (nobody wrote that), so the node asks Docker Hub, which has no such
image either.

`latest` is just a tag name, not "the newest", and a classic source of surprises: it moves when someone pushes, so two
nodes can run two different "latest" images.

**The repair** follows from the cause: name a tag that exists, and set the policy that fits an image that was built on the
node (chapter 0's table). Not "delete the pod", which is a common reflex: the new pod would ask for the same image.

Write the policy into the file, although the table says that a tag such as `1.1.0` gets a good one by itself. That is true for a
new Deployment. This one has `Always` stored already, as you have just seen, and `kubectl apply` leaves alone what your file does
not mention. With a new tag and no policy, the node would go on asking Docker Hub.
:::

:::step{type=concept title="A container that dies too fast to look inside"}
The second fault is of another family, `Error` and `CrashLoopBackOff`: the image is there, the program starts, and it
ends. One thing to know before you start. The obvious idea is to go into the container and look around:

```bash run
kubectl exec -n ch10-staging deploy/feed -- ls /etc/feed
```

```text
error: unable to upgrade connection: container not found ("feed")
```

`exec` needs a running container, and this one lives a second at a time. Three things still speak when a container is
gone:

| Ask | It tells you |
|---|---|
| `kubectl logs`, and `kubectl logs --previous` after a restart | the program's own last words |
| `kubectl describe pod` | the exit code, the environment, and which Secrets and ConfigMaps are mounted where |
| `kubectl describe secret NAME` or `kubectl describe configmap NAME` | which **keys** it holds, that is, which file names a volume made from it has (chapter 5) |
:::

:::step{type=task task=fix_two title="Your turn: the API and the feed" file="10-debugging/answers.txt" line="1-4"}
1. **The API.** Repair it in `10-debugging/staging.yaml`, as the step above concludes.
2. **The feed.** Find its fault yourself, with the three commands of the last table: what does the program miss, where
   should it come from, and what is there instead? Then repair it. There are two good ways: make the Secret again so that
   it fits the volume (the token is in `busboard/secrets/feed_token.txt`, as in chapter 5, and chapter 8 showed how to replace
   an object that exists), or leave the Secret and tell the volume which key becomes which file
   (`kubectl explain pod.spec.volumes.secret.items`).
3. Apply, restart the feed so that its pod mounts the repaired Secret, and wait:

```bash run
cd /workspace/10-debugging && kubectl apply -f staging.yaml && kubectl rollout restart deployment/feed -n ch10-staging
kubectl rollout status deployment/api -n ch10-staging --timeout=60s; kubectl rollout status deployment/feed -n ch10-staging --timeout=60s; kubectl get pods -n ch10-staging
```

```text
namespace/ch10-staging unchanged
deployment.apps/api configured
service/api unchanged
deployment.apps/feed unchanged
deployment.apps/report unchanged
deployment.apps/feed restarted
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "api" rollout to finish: 1 old replicas are pending termination...
deployment "api" successfully rolled out
Waiting for deployment "feed" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "feed" rollout to finish: 1 old replicas are pending termination...
deployment "feed" successfully rolled out
NAME                      READY   STATUS        RESTARTS      AGE
api-6569954d47-j7tbz      1/1     Running       0             4s
api-79556854c7-l2v2r      0/1     Terminating   0             37s
feed-5d4545659-hdz8q      0/1     Terminating   2 (30s ago)   37s
feed-ddb4b8bc7-498x2      1/1     Running       0             4s
report-76dc6858b8-vtctk   0/1     Pending       0             37s
```

(If you replaced the Secret with `apply`, kubectl warned about a missing annotation: it was made with `create`. Apply adds
it by itself, as in chapter 8.)

4. In `10-debugging/answers.txt`, name each cause with one of the words listed in the file. Some of the words are causes
   that you did not meet.

If a rollout does not end, press Ctrl+C and start the routine again from its first question: a second fault often hides
behind the first.

Press **Check**.
:::

:::step{type=try title="Fault 3: a pod with no room"}
The report pod is `Pending`. Its events have the scheduler's reason, and its spec what it asked for:

```bash run
kubectl describe pod -n ch10-staging -l app=report | grep -e "^  Warning" -e "memory:" | cut -c1-140
kubectl get node lab -o jsonpath="the node can hand out: {.status.allocatable.memory}{'\n'}"
```

```text
      memory:     3Gi
  Warning  FailedScheduling  64s                default-scheduler  0/1 nodes are available: 1 Insufficient memory. preemption: 0/1 nodes are
  Warning  FailedScheduling  26s (x2 over 27s)  default-scheduler  0/1 nodes are available: 1 Insufficient memory. preemption: 0/1 nodes are
the node can hand out: 2097928Ki
```

It asks for 3 GiB of memory, and the node can hand out 2 GiB (2,097,928 KiB) in total. "0/1 nodes are available: 1
Insufficient memory" means just that: this cluster has one node, and it has not enough room. A request is a
**reservation** (chapter 11 explains it in full), so a pod is placed only where its request fits. A `Pending` pod waits
until a node has room, or until someone lowers the request; it needs no restart. On clouds, a cluster autoscaler reacts to
exactly this event by adding a node.

(LabBox sizes the node to your 2 GB machine. The kubelet itself would report the memory of the whole server behind it, and
then the 3 GiB pod would have been placed. Chapter 1 showed that setting in `/configz`.)
:::

:::step{type=try title="Fault 4: a Service that reaches nothing"}
With the API running, ask its Service from a pod in the namespace:

```bash run
kubectl run ask -n ch10-staging --image=busybox:1.37 --restart=Never --rm -i --quiet -- sh -c 'sleep 1; wget -qO- -T 8 http://api/health 2>&1; echo "exit $?"'
```

```text
wget: can't connect to remote host (10.253.181.86): No route to host
exit 1
```

The name leads to an address, and nobody takes the connection: the picture of chapter 4's empty Service, in busybox'
words.

The pod runs and is ready, so the third stop of the routine is next, the Service. Compare what it was told with what the
container has:

```bash run
kubectl get endpointslices -n ch10-staging
kubectl describe svc api -n ch10-staging | grep -E "^(TargetPort|Endpoints)"
kubectl get pod -n ch10-staging -l app=api -o jsonpath="{.items[0].spec.containers[0].ports}{'\n'}"
```

```text
NAME        ADDRESSTYPE   PORTS     ENDPOINTS      AGE
api-jtw72   IPv4          <unset>   10.252.0.245   79s
TargetPort:               web/TCP
Endpoints:                10.252.0.245
[{"containerPort":8080,"name":"http","protocol":"TCP"}]
```

Subtler than chapter 4's typo. The selector is right, so the slice lists the pod's address, but **`PORTS <unset>`**: the
Service has addresses, and no port to send to. That is a matter of the `targetPort`. It may be a number, or a **name**, and
a name means "the port that the container calls so". Named ports are a good idea (the container's port number can change
without touching the Service), as long as both sides use the same name. Do they?
:::

:::step{type=concept title="Ephemeral containers and port-forward"}
Two tools for looking inside, both worth having in your fingers.

**`kubectl debug`** adds an **ephemeral container** to a running pod: a temporary container, from any image, that
joins the pod's network and (with `--target`) sees the target container's processes. It is made for slim images like
the API's, which has no shell tools at all:

```bash run
p=$(kubectl get pod -n ch10-staging -l app=api -o name | tail -1); echo $p; kubectl exec -n ch10-staging $p -- ps
```

```text
pod/api-6569954d47-j7tbz
OCI runtime exec failed: exec failed: unable to start container process: exec: "ps": executable file not found in $PATH
command terminated with exit code 127
```

The exit code 127 means "command not found": `python:3.15-slim` has no `ps`. Bring one along:

```bash run
p=$(kubectl get pod -n ch10-staging -l app=api -o name | tail -1); kubectl debug -n ch10-staging $p -it --image=busybox:1.37 --target=api -- sh -c "sleep 2; ps; wget -qO- 127.0.0.1:8080/health; echo"
```

```text
Targeting container "api". If you don't see processes from this container it may be because the container runtime doesn't support this feature.
Defaulting debug container name to debugger-4x297.
All commands and output from this session will be recorded in container logs, including credentials and sensitive information passed through the command prompt.
If you don't see a command prompt, try pressing enter.
PID   USER     TIME  COMMAND
    1 10001     0:00 {uvicorn} /opt/venv/bin/python /opt/venv/bin/uvicorn app.m
   72 root      0:00 sh -c sleep 2; ps; wget -qO- 127.0.0.1:8080/health; echo
  133 root      0:00 ps
{"status":"ok"}
Session ended, the ephemeral container will not be restarted but may be reattached using 'kubectl attach api-6569954d47-j7tbz -c debugger-4x297 -n ch10-staging -i -t' if it is still running
```

The first lines are kubectl's own: which container you joined, and a reminder that everything in this session is kept in
the pod's log. (If kubectl warns that it could not attach, your command was done before it could connect, and you see the
output as a log.) With `-- sh` in place of the command you get a prompt.

The debug container sees uvicorn as process 1, running as uid 10001 (the Docker
course's non-root user), and reaches it on `127.0.0.1`. Ephemeral containers cannot be removed from a pod; they stop
when their command ends, and the pod keeps the record until it is replaced.

**`kubectl port-forward`** opens a tunnel from a port on your terminal's machine to a port of a pod (or a Service),
through the API server. No Service or NodePort needed:

```bash run
p=$(kubectl get pod -n ch10-staging -l app=api -o name | tail -1); kubectl port-forward -n ch10-staging $p 18080:8080 & tunnel=$!; sleep 2; curl -s 127.0.0.1:18080/version; echo; kill $tunnel
```

```text
Forwarding from 127.0.0.1:18080 -> 8080
Forwarding from [::1]:18080 -> 8080
Handling connection for 18080
{"version":"1.1.0"}
```

That answers the last triage question: "does the pod itself answer?". Yes, so the fault is between the Service and
the pod.
:::

:::step{type=task task=fix_other_two title="Your turn: the report and the Service" file="10-debugging/staging.yaml" line="30-91"}
1. **The report.** Its program prints one line a minute, and 16 MiB are plenty for that. Change what
   `10-debugging/staging.yaml` reserves for it.
2. **The Service.** Make it send its connections to the port that the container really has. The output of fault 4 shows both
   sides.
3. Apply, and look at both again:

```bash run
cd /workspace/10-debugging && kubectl apply -f staging.yaml && kubectl rollout status deployment/report -n ch10-staging --timeout=60s && sleep 2 && kubectl get endpointslices -n ch10-staging
```

```text
namespace/ch10-staging unchanged
deployment.apps/api unchanged
service/api configured
deployment.apps/feed unchanged
deployment.apps/report configured
Waiting for deployment "report" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "report" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "report" rollout to finish: 1 old replicas are pending termination...
deployment "report" successfully rolled out
NAME        ADDRESSTYPE   PORTS   ENDPOINTS      AGE
api-jtw72   IPv4          8080    10.252.0.245   102s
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
with a changed image, or start a debugging pod on a node. **`kubectl events`** came as an experiment in 1.23 (2021) and
got its own name in 1.26 (2022), because `kubectl get events` does not sort by time and shows no duration for repeated
events.

The routine itself is the field's shared knowledge. Daniele Polencic of LearnKube published a large flowchart, "A
visual guide on troubleshooting Kubernetes deployments", which many teams print and pin up: it starts at "is the pod
running?" and works outwards, exactly like this chapter.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A pod is `Pending` and its events say "0/1 nodes are available: 1 Insufficient memory". What is wrong?
:::
- [x] It asks to reserve more memory than any node has left to give
- [ ] Its program used more memory than allowed, and was killed for it
- [ ] The node has run out of memory, and starts nothing until it is restarted
:::explain
Pending means "not placed yet", so its program never ran. The request is a reservation, and no node can reserve that much.
Lower the request, or add a node.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
`kubectl exec` into a container fails with exit code 127 for `ps`. How do you look at its processes?
:::
- [ ] Build the image again with `ps` in it, and roll it out to the cluster
- [x] Add an ephemeral container that has `ps`, with `kubectl debug --target`
- [ ] Restart the pod with a shell as its command, and run `ps` in there
:::explain
An ephemeral container joins the running pod and, with `--target`, sees the processes of the container you name. Nothing is
rebuilt or restarted, so the state you want to look at is still there.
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
