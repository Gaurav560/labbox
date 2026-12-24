:::step{type=story title="Addresses that keep moving"}
Count the addresses Busboard's API has had in this course so far: one for chapter 0's pod (`10.252.0.9` when this page
was written), another for its replacement in chapter 1, then a new one for every pod the ReplicaSet made in chapter 3.
Every new pod gets a new address, and pods are replaced all the time: on every update, every node reboot, every time a
ReplicaSet makes up its count.

So nothing can talk to "the API" by its address. The web front needs to send `/api` somewhere. The feed needs to
find Redis. In Compose, the service name (`api`, `cache`) did that job, through Docker's DNS. Kubernetes has the same
idea, made sturdier: a **Service**, one name and one address that stay put while the pods behind them come and go.

:::tip
**This chapter starts** with the Deployment `api` (two copies) in the namespace `busboard`, as chapter 3 left it. Did you skip
chapters, or is this a new machine? Then the page adds what is missing, in a minute or two. Is a task of chapter 3 still open? Then
put the cluster to this start yourself: `bash /lab/setup/busboard.sh 4`. Your files in `/workspace` stay.
:::

:::mission
Give the API a Service and reach it by name, look at what a Service really is underneath (it is not where you think),
find out why Redis cannot be reached, and open a port on the machine itself.
:::
:::

:::step{type=concept title="A Service: a name, an address, a selector"}
A post office box is a good picture of a Service. Mail goes to a box number that never changes, whoever works the
counter that day and wherever the box's owner lives now.

:::photo{src="/lesson-images/kubernetes/post-office-boxes.webp" alt="A post office lobby with long walls of small numbered metal post boxes, a counter window between them" credit="Historic American Buildings Survey (Library of Congress)" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AGROUND_STORY%2C_POST_OFFICE_LOBBY_DETAIL_OF_POST_OFFICE_BOXES_ALONG_WEST_WALL_OF_LEXINGTON_AVENUE_ARM_-_Grand_Central_Post_Office_Annex%2C_Forty-fifth_Street_and_Lexington_Avenue%2C_HABS_NY%2C31-NEYO%2C169-19.tif"}
Post office boxes in New York's Grand Central post office: one fixed number, whoever is behind it.
:::

A Service has three parts:

| Part | Example | Means |
|---|---|---|
| **selector** | `component: api`, `part-of: busboard` | which pods it sends traffic to: every **ready** pod with these labels, found and kept up to date for you |
| **ports** | `port: 80` to `targetPort: 8080` | what it listens on, and where on the pod each connection goes |
| **cluster IP** | `10.253.164.193` | a virtual address that never changes while the Service exists, chosen from the cluster's Service range (`10.253.0.0/16` here) |

And a DNS name, made from its name and namespace: `api.busboard.svc.cluster.local`.

As a manifest, a Service is short. This one gives the search pods of a public library's website (chapter 3's example)
the name `search`. Other pods call it on port 80; it hands each connection to port 9200 of one of the pods:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: search
  namespace: library
spec:
  selector:                         # labels, written directly: no matchLabels here
    app.kubernetes.io/part-of: library
    app.kubernetes.io/component: search
  ports:
    - name: http
      port: 80                      # what callers use
      targetPort: 9200              # where the program in the pod listens
```

The list of pod addresses behind a Service lives in separate objects called **EndpointSlices**, kept up to date by a
controller: when a pod appears, disappears or stops being ready, the slice changes within a second or so. (Before
2021 this list was a single `Endpoints` object per Service; it got too big for Services with thousands of pods, so it
was split into slices of up to 100.)

Services come in kinds, set by `type`:

| `type` | Reachable from | Use |
|---|---|---|
| `ClusterIP` (the default) | inside the cluster only | almost everything: the API, Redis, Postgres |
| `NodePort` | also from outside, on a fixed port (30000 to 32767) of **every** node | tests, and this machine's Preview |
| `LoadBalancer` | also through a load balancer the cloud creates | a public front door (chapter 15 uses the local version) |

For a `NodePort`, the same manifest gets `type: NodePort` under `spec`, and its port entry a third number, for example
`nodePort: 31000`.

There is also the **headless** Service (`clusterIP: None`), which gives each pod its own DNS name instead of one shared
address: chapter 7 needs it for Postgres.
:::

:::step{type=predict title="Guess first"}
:::question
The Service `api` gets a cluster IP such as `10.253.164.193`. Which network interface on the node carries that address?
:::
- [x] None: the kernel rewrites connections to it on their way
- [ ] The node's main interface, which gets it as a second address
- [ ] A virtual interface that Kubernetes makes for each Service
:::explain
A cluster IP is a fiction kept by rules in the node's kernel: a connection to it is sent to one of the pods instead. You
will look at those rules after making the Service.
:::
:::

:::step{type=task task=api_service title="Your turn: one name for the API" file="04-services-dns/k8s/api-service.yaml" line="10-11"}
1. In `04-services-dns/k8s/api-service.yaml`, replace the TODO under `spec`: a selector that picks the API's pods by
   their two labels, and one port entry named `http` that takes port 80 and sends it to the port the API listens on,
   8080.
2. Apply it, then look at the Service and its slice:

```bash run
cd /workspace/04-services-dns && kubectl apply -f k8s/api-service.yaml && kubectl get svc api -n busboard && kubectl get endpointslices -n busboard -l kubernetes.io/service-name=api
```

```text
service/api created
NAME   TYPE        CLUSTER-IP       EXTERNAL-IP   PORT(S)   AGE
api    ClusterIP   10.253.164.193   <none>        80/TCP    0s
NAME        ADDRESSTYPE   PORTS   ENDPOINTS                 AGE
api-k4vxs   IPv4          8080    10.252.0.89,10.252.0.88   0s
```

The two addresses are the API's two pods:

```bash run
kubectl get pods -n busboard -l app.kubernetes.io/component=api -o custom-columns=NAME:.metadata.name,IP:.status.podIP
```

```text
NAME                   IP
api-7887c9bf6d-98n8k   10.252.0.89
api-7887c9bf6d-kgp2j   10.252.0.88
```

The usual slips:

- **`ENDPOINTS <unset>`**: the selector matches no pod. Compare it with `kubectl get pods -n busboard --show-labels`.
- **`matchLabels` under `selector`**: Services do not use that level; the API server rejects it as an unknown field.
- **`targetPort: 80`**: the Service then sends connections to port 80 of the pods, where nothing listens, and every
  request is refused even though the endpoints look right.

Press **Check**.
:::

:::step{type=try title="DNS from inside a pod"}
Start a throwaway pod in `busboard` and look at how it resolves names. (It sleeps for two seconds first, so that `kubectl` has time
to connect to it: a pod that is finished before that prints a warning, or its lines twice.)

```bash run
kubectl run dns-test -n busboard --image=busybox:1.37 --restart=Never --rm -i --quiet -- sh -c "sleep 2; cat /etc/resolv.conf; echo; nslookup api.busboard.svc.cluster.local | grep -A 1 ^Name"
```

```text
nameserver 10.253.0.10
search busboard.svc.cluster.local svc.cluster.local cluster.local
options ndots:5

Name:	api.busboard.svc.cluster.local
Address: 10.253.164.193
```

(Your search line may end with a few more domains, those of the machine itself.) The kubelet wrote this `resolv.conf`:

| Line | Means |
|---|---|
| `nameserver 10.253.0.10` | ask **CoreDNS**, the cluster's DNS server (the `dns_ip` of chapter 1) |
| `search busboard.svc.cluster.local ...` | a short name is tried with each of these endings in turn, so `api` becomes `api.busboard.svc.cluster.local` |
| `options ndots:5` | a name with fewer than five dots is treated as short and tried with the endings first |

So inside the namespace `busboard`, `api` is enough. From another namespace, `api.busboard` works (the second ending
completes it). The full name always works. That is why Busboard's nginx config can simply say `proxy_pass
http://api;`, and the API's default `REDIS_URL` can say `redis://cache:6379`.

`ndots:5` has a cost worth knowing: a lookup of an outside name like `pypi.org` (one dot) is first tried as
`pypi.org.busboard.svc.cluster.local` and the other endings, each a wasted round trip, before the real name. Busy
programs that call outside services write such names with a final dot (`pypi.org.`), which means "this name is
complete".

Ask the API six times through its Service:

```bash run
kubectl run dns-test -n busboard --image=busybox:1.37 --restart=Never --rm -i --quiet -- sh -c "sleep 2; for i in 1 2 3 4 5 6; do wget -qO- http://api/api/arrivals | grep -o served_by.:.[a-z0-9-]*; done"
```

```text
served_by":"api-7887c9bf6d-98n8k
served_by":"api-7887c9bf6d-98n8k
served_by":"api-7887c9bf6d-kgp2j
served_by":"api-7887c9bf6d-kgp2j
served_by":"api-7887c9bf6d-kgp2j
served_by":"api-7887c9bf6d-kgp2j
```

Both pods answer, in no fixed order: each new connection picks a pod at random.
:::

:::step{type=concept title="The address that is nowhere"}
On the node, look for the Service's address on any interface, then call it anyway:

```bash run
ip=$(kubectl get svc api -n busboard -o jsonpath="{.spec.clusterIP}"); echo "on an interface? $(ip -o addr | grep -c $ip)"; curl -s --noproxy "*" -o /dev/null -w "curl $ip:80 -> %{http_code}\n" http://$ip/health
```

```text
on an interface? 0
curl 10.253.164.193:80 -> 200
```

(`--noproxy "*"` is needed on this machine only: its terminal sends web requests through a proxy for downloading packages,
and that proxy does not know the cluster's addresses.)

No interface has it, and it answers. The trick is a program on every node called **kube-proxy** (built into k3s
here). It watches Services and EndpointSlices and writes **packet-rewriting rules** into the node's kernel. On this
cluster they are iptables rules. Reading them needs root, which your terminal does not have, so here is the part for
`api`, as `iptables-save -t nat` printed it when this page was written:

```text
-A KUBE-SERVICES -d 10.253.164.193/32 -p tcp -m comment --comment "busboard/api:http cluster IP" -m tcp --dport 80 -j KUBE-SVC-GH2BWWMSXBAI3IEC
-A KUBE-SVC-GH2BWWMSXBAI3IEC -m comment --comment "busboard/api:http -> 10.252.0.88:8080" -m statistic --mode random --probability 0.50000000000 -j KUBE-SEP-TKYOCUPUI5G7QRDY
-A KUBE-SVC-GH2BWWMSXBAI3IEC -m comment --comment "busboard/api:http -> 10.252.0.89:8080" -j KUBE-SEP-XS5O6Q5FCRK6NSJD
-A KUBE-SEP-TKYOCUPUI5G7QRDY -p tcp -m comment --comment "busboard/api:http" -m tcp -j DNAT --to-destination 10.252.0.88:8080
-A KUBE-SEP-XS5O6Q5FCRK6NSJD -p tcp -m comment --comment "busboard/api:http" -m tcp -j DNAT --to-destination 10.252.0.89:8080
```

Read it as a recipe:

1. A connection to `10.253.164.193`, port 80, jumps to the Service's chain.
2. With **probability 0.5** it takes the first pod; otherwise it falls through to the second. (With three pods the
   first rule says 0.333, the second 0.5 of what is left, the last takes the rest.)
3. **DNAT** (destination NAT) rewrites the packet's destination to the chosen pod, port 8080, and it goes there
   directly. The answer is rewritten back on the way out.

Here is one request, from the name to the answer:

:::trace{title="A pod asks http://api/api/arrivals"}
| moment | who | what happens | the packet is addressed to |
|---|---|---|---|
| 1 | the asking pod | asks CoreDNS what the address of `api` is, and gets `10.253.164.193` | `10.253.0.10`, port 53 |
| 2 | the asking pod | opens a connection to that address | `10.253.164.193`, port 80 |
| 3 | the node's kernel | picks one of the two pods by chance, and writes its address over the Service's | `10.252.0.88`, port 8080 |
| 4 | the API's pod | answers. It has never seen the address of the Service | the asking pod |
| 5 | the node's kernel | writes the Service's address back into the answer, as its sender | the asking pod |
| 6 | both pods | go on talking over this connection, always with the same partner | as in moments 2 to 5 |
:::

Nothing sits in the middle of the traffic: no proxy process copies bytes. The choice is made once per connection, by
the kernel, which is why it is fast, and why a long-lived connection stays on one pod. kube-proxy can also write the
same rules with the newer **nftables** (stable since Kubernetes 1.33 and the recommended mode for new clusters), or use
IPVS (deprecated). Either way, the Service address is a rule, not a machine.
:::

:::step{type=try title="A Service that finds nothing"}
`k8s/cache.yaml` holds Busboard's Redis: a Deployment and a Service named `cache`. Apply the whole folder (the
NodePort file is still only a comment, so it adds nothing):

```bash run
cd /workspace/04-services-dns && kubectl apply -f k8s/ && kubectl rollout status deployment/cache -n busboard --timeout=120s
```

```text
service/api unchanged
deployment.apps/cache created
service/cache created
Waiting for deployment "cache" rollout to finish: 0 of 1 updated replicas are available...
deployment "cache" successfully rolled out
```

Now ask Redis for a `PING` by its Service's name, from a pod made for just that. (The second line waits until this pod has
ended, well or badly, and prints its line.)

```bash run
kubectl run redis-test -n busboard --image=redis:8.12-alpine --restart=Never -- redis-cli -h cache ping
for i in $(seq 60); do kubectl get pod redis-test -n busboard --no-headers | grep -E "Error|Completed" && break; sleep 1; done
kubectl logs redis-test -n busboard; kubectl delete pod redis-test -n busboard
```

```text
pod/redis-test created
redis-test   0/1   Error   0     11s
Could not connect to Redis at cache:6379: Host is unreachable
pod "redis-test" deleted from busboard namespace
```

The pod ended with an error, and its log says why. The name resolved (otherwise the message would say that it could not
resolve `cache`), but nobody took the connection. Redis itself is fine: it runs. Ask the Service what it found:

```bash run
kubectl get endpointslices -n busboard -l kubernetes.io/service-name=cache; kubectl describe svc cache -n busboard | grep -E "^(Selector|Endpoints)"
```

```text
NAME          ADDRESSTYPE   PORTS     ENDPOINTS   AGE
cache-kwgc7   IPv4          <unset>   <unset>     23s
Selector:                 app.kubernetes.io/component=cahce,app.kubernetes.io/part-of=busboard
Endpoints:
```

**No endpoints.** A Service with no endpoints still has its address and its DNS name, so everything looks normal until
the first connection. What the caller then sees depends on the cluster's network:

| Message | What happened |
|---|---|
| `Connection refused`, at once | kube-proxy has a rule for Services without endpoints, and it turns the connection away. The usual answer on most clusters |
| `Host is unreachable`, after three seconds | here, k3s's network-policy program lets the pod's packet out before that rule is reached, and then there is nowhere to send it |

You may see either one on this machine. Both say the same: the name and the address exist, and no pod stands behind
them. The selector matches nothing (or nothing that is ready, chapter 9). Read the selector against the pods' labels,
letter by letter.
:::

:::step{type=task task=cache_and_preview title="Your turn: fix the cache, open a port" file="04-services-dns/k8s/api-preview.yaml" line="1-3"}
1. Fix the selector of the `cache` Service in `04-services-dns/k8s/cache.yaml` (the Deployment part is right).
2. Fill `04-services-dns/k8s/api-preview.yaml` with a second Service for the API's pods, one that is reachable from
   outside the cluster as well. Its name is `api-preview`, it lives in `busboard`, it takes the same ports as `api`, and
   it opens port **30081** on the node. Your `api-service.yaml` is a good start; what makes it a NodePort is in the first
   step of this chapter.
3. Apply the folder, then test both:

```bash run
cd /workspace/04-services-dns && kubectl apply -f k8s/ && sleep 3 && kubectl get endpointslices -n busboard -l kubernetes.io/service-name=cache && kubectl get svc api-preview -n busboard && curl -s 127.0.0.1:30081/health; echo
```

```text
service/api-preview created
service/api unchanged
deployment.apps/cache unchanged
service/cache configured
NAME          ADDRESSTYPE   PORTS   ENDPOINTS     AGE
cache-n5k66   IPv4          6379    10.252.0.95   25s
NAME          TYPE       CLUSTER-IP      EXTERNAL-IP   PORT(S)        AGE
api-preview   NodePort   10.253.182.12   <none>        80:30081/TCP   4s
{"status":"ok"}
```

`80:30081/TCP` reads "the Service's port 80, opened on every node as 30081". This machine is the only node, so
`127.0.0.1:30081` reaches the API from your terminal, with no `kubectl exec` and no `port-forward`. A NodePort Service
also has an ordinary cluster IP: each type adds to the one before.

The usual slips:

- **Still no connection right after the fix**: kube-proxy rewrites its rules a moment after the change. When this page
  was written, a test started in the same second as the fix failed; two seconds later Redis answered `PONG`.
- **`provided port is already allocated`**: another Service already has node port 30081.
- **`provided port is not in the valid range`**: node ports must be between 30000 and 32767.

Press **Check**.
:::

:::step{type=history title="Names, slices and rules"}
Kubernetes has had Services since 1.0, but everything under them has been replaced at least once.

**DNS.** The first cluster DNS, **kube-dns**, was built from SkyDNS and a small cache. In 2018 it was replaced by
**CoreDNS**, a DNS server in Go started by Miek Gieben in 2016 on the plugin framework of the Caddy web server; every
feature is a small plugin. It became the default DNS of new clusters in 2018 and graduated in the CNCF in 2019. kube-dns is now deprecated. The Service
is still called `kube-dns`, so old programs keep finding it: that is the name you met in chapter 1.

**Endpoints.** One `Endpoints` object per Service held every pod address. A Service with 5,000 pods meant a
megabyte-sized object rewritten and sent to every node on each change. **EndpointSlices**, stable in Kubernetes 1.21
(2021), split it into pieces of up to 100 addresses, and the old Endpoints API was deprecated in 1.33 (2025).

**kube-proxy.** At first kube-proxy really was a proxy: a program that accepted each connection and copied the bytes
to a pod ("userspace mode"), slow and fragile. In 1.2 (2016) iptables rules became the default, the rules you read in
this chapter. IPVS mode came for very large clusters, and since 1.33 the **nftables** mode, built on the newer kernel
packet framework, is stable and recommended; IPVS is deprecated. Some clusters now replace kube-proxy entirely with
eBPF programs (Cilium is the best known). The Service you wrote works the same on all of them.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
`redis-cli -h cache ping` from a pod says "Connection refused" (or "Host is unreachable"), yet the Redis pod is running.
What is the most likely cause?
:::
- [ ] The cluster's DNS server is down, so the name `cache` leads to no address
- [ ] The Redis pod runs in another namespace than the pod that asks for it
- [x] The Service's selector matches no ready pod, so it has no endpoints
:::explain
If DNS were down, the name would not resolve at all, and the message would say so. Pods of one cluster reach each other
across namespaces. A resolved name with nobody behind it points at an empty EndpointSlice: compare the Service's
selector with the pods' labels.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
From a pod in the namespace `busboard`, which of these reach the API's Service?
:::
- [ ] Only the full name, `http://api.busboard.svc.cluster.local`; short names are for `kubectl`
- [x] `http://api`, `http://api.busboard` and the full name all do
- [ ] `http://api` and the cluster IP; a name with the namespace in it works only from outside
:::explain
The search list in the pod's resolv.conf completes short names: `api` with `busboard.svc.cluster.local`, `api.busboard`
with `svc.cluster.local`. From another namespace, `api` alone would look in that namespace instead.
:::
:::

:::step{type=recap}
You can now:

- explain why pods are never reached by address, and what a Service adds: a stable cluster IP, a DNS name, a
  selector;
- write a ClusterIP Service with `port` and `targetPort`, and read its EndpointSlices;
- resolve names inside the cluster (`api`, `api.busboard`, the full name), and read a pod's `resolv.conf`
  (`ndots:5`);
- explain how kube-proxy makes a cluster IP work with kernel rules (DNAT, a random choice per connection);
- diagnose a Service name that resolves but takes no connection: its selector matches no ready pod;
- open a NodePort to reach a Service from the node itself.

Next, chapter 5: configuration and secrets. The feed's token leaves the manifest (where anyone could read it) for a
Secret, settings move to a ConfigMap, and the feed becomes a real Deployment.
:::
