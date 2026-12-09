:::step{type=story title="Addresses that keep moving"}
Count the addresses Busboard's API has had in this course so far: `10.252.0.6` for chapter 0's pod, `10.252.0.7` for
its replacement, then new ones for every pod the ReplicaSet made in chapter 3. Every new pod gets a new address, and
pods are replaced all the time: on every crash, every update, every node reboot.

So nothing can talk to "the API" by its address. The web front needs to send `/api` somewhere. The feed needs to
find Redis. In Compose, the service name (`api`, `cache`) did that job, through Docker's DNS. Kubernetes has the same
idea, made sturdier: a **Service**, one name and one address that stay put while the pods behind them come and go.

:::mission
Give the API a Service and reach it by name, look at what a Service really is underneath (it is not where you think),
find out why Redis cannot be reached, and open a port on the machine itself.
:::
:::

:::step{type=concept title="A Service: a name, an address, a selector"}
A post office box is a good picture of a Service. Mail goes to a box number that never changes, whoever works the counter that day and wherever the box's owner lives now.

:::photo{src="/lesson-images/kubernetes/post-office-boxes.webp" alt="A post office lobby with long walls of small numbered metal post boxes, a counter window between them" credit="Historic American Buildings Survey (Library of Congress)" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3AGROUND_STORY%2C_POST_OFFICE_LOBBY_DETAIL_OF_POST_OFFICE_BOXES_ALONG_WEST_WALL_OF_LEXINGTON_AVENUE_ARM_-_Grand_Central_Post_Office_Annex%2C_Forty-fifth_Street_and_Lexington_Avenue%2C_HABS_NY%2C31-NEYO%2C169-19.tif"}
Post office boxes in New York's Grand Central post office: one fixed number, whoever is behind it.
:::

A Service has three parts:

| Part | Example | Means |
|---|---|---|
| **selector** | `component: api`, `part-of: busboard` | which pods it sends traffic to: every **ready** pod with these labels, found and kept up to date for you |
| **ports** | `port: 80` to `targetPort: 8080` | what it listens on, and where on the pod each connection goes |
| **cluster IP** | `10.253.254.127` | a virtual address that never changes while the Service exists, chosen from the cluster's Service range (`10.253.0.0/16` here) |

And a DNS name, made from its name and namespace: `api.busboard.svc.cluster.local`.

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

There is also the **headless** Service (`clusterIP: None`), which gives each pod its own DNS name instead of one shared
address: chapter 7 needs it for Postgres.
:::

:::step{type=predict title="Guess first"}
:::question
The Service `api` gets the address `10.253.254.127`. Which network interface on the node carries that address?
:::
- [ ] The node's main interface, as a second address
- [ ] A virtual interface made for each Service
- [x] None: it is not on any interface, and connections to it are rewritten on the way to a pod
:::explain
A cluster IP is a fiction kept by rules in the node's kernel. You will look at those rules after making the Service.
:::
:::

:::step{type=task task=api_service title="Your turn: one name for the API" file="04-services-dns/k8s/api-service.yaml" line="10-11"}
1. In `04-services-dns/k8s/api-service.yaml`, replace the TODO under `spec` with a `selector` holding the API pods'
   two labels, and a `ports` list with one entry: `name: http`, `port: 80`, `targetPort: 8080`. (A Service's selector
   is written directly, without the `matchLabels` level a Deployment uses.)
2. Apply it, then look at the Service and its slice:

```bash run
cd /workspace/04-services-dns && kubectl apply -f k8s/api-service.yaml && kubectl get svc api -n busboard && kubectl get endpointslices -n busboard -l kubernetes.io/service-name=api
```

```text
service/api created
NAME   TYPE        CLUSTER-IP       EXTERNAL-IP   PORT(S)   AGE
api    ClusterIP   10.253.254.127   <none>        80/TCP    0s
NAME        ADDRESSTYPE   PORTS   ENDPOINTS                 AGE
api-dn7gc   IPv4          8080    10.252.0.29,10.252.0.31   0s
```

The two addresses are the API's two pods:

```bash run
kubectl get pods -n busboard -l app.kubernetes.io/component=api -o wide | cut -c1-80
```

```text
NAME                   READY   STATUS    RESTARTS   AGE     IP            NODE  
api-7887c9bf6d-sjk8w   1/1     Running   0          112s    10.252.0.31   lab   
api-7887c9bf6d-tp7tp   1/1     Running   0          2m26s   10.252.0.29   lab   
```

The usual slips:

- **`ENDPOINTS <unset>`**: the selector matches no pod. Compare it with `kubectl get pods -n busboard --show-labels`.
- **`matchLabels` under `selector`**: Services do not use that level; the API server rejects it as an unknown field.
- **`targetPort: 80`**: the Service then sends connections to port 80 of the pods, where nothing listens, and every
  request is refused even though the endpoints look right.

Press **Check**.
:::

:::step{type=try title="DNS from inside a pod"}
Start a throwaway pod in `busboard` and look at how it resolves names:

```bash run
kubectl run dns-test -n busboard --image=busybox:1.37 --restart=Never --rm -i --quiet -- sh -c "cat /etc/resolv.conf; echo; nslookup api.busboard.svc.cluster.local | tail -3"
```

```text
nameserver 10.253.0.10
search busboard.svc.cluster.local svc.cluster.local cluster.local ...
options ndots:5

Name:	api.busboard.svc.cluster.local
Address: 10.253.254.127
```

(The search line may end with your machine's own domains; they are trimmed here.) The kubelet wrote this
`resolv.conf`:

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
kubectl run dns-test -n busboard --image=busybox:1.37 --restart=Never --rm -i --quiet -- sh -c "for i in 1 2 3 4 5 6; do wget -qO- http://api/api/arrivals | grep -o served_by.:.[a-z0-9-]*; done"
```

```text
served_by":"api-7887c9bf6d-sjk8w
served_by":"api-7887c9bf6d-sjk8w
served_by":"api-7887c9bf6d-sjk8w
served_by":"api-7887c9bf6d-tp7tp
served_by":"api-7887c9bf6d-tp7tp
served_by":"api-7887c9bf6d-sjk8w
```

Both pods answer, in no fixed order: each new connection picks a pod at random.
:::

:::step{type=concept title="The address that is nowhere"}
On the node, look for the Service's address on any interface, then call it anyway:

```bash run
ip=$(kubectl get svc api -n busboard -o jsonpath="{.spec.clusterIP}"); echo "on an interface? $(ip -o addr | grep -c $ip)"; curl -s -o /dev/null -w "curl $ip:80 -> %{http_code}\n" http://$ip/health
```

```text
on an interface? 0
curl 10.253.254.127:80 -> 200
```

No interface has it, and it answers. The trick is a program on every node called **kube-proxy** (built into k3s
here). It watches Services and EndpointSlices and writes **packet-rewriting rules** into the node's kernel. On this
cluster they are iptables rules. Reading them needs root, which your terminal does not have, so here is the part for
`api`, as `iptables-save -t nat` printed it when this page was written:

```text
-A KUBE-SERVICES -d 10.253.254.127/32 -p tcp -m comment --comment "busboard/api:http cluster IP" -m tcp --dport 80 -j KUBE-SVC-GH2BWWMSXBAI3IEC
-A KUBE-SVC-GH2BWWMSXBAI3IEC -m comment --comment "busboard/api:http -> 10.252.0.29:8080" -m statistic --mode random --probability 0.50000000000 -j KUBE-SEP-RQQLHIJEG7RZ5KZC
-A KUBE-SVC-GH2BWWMSXBAI3IEC -m comment --comment "busboard/api:http -> 10.252.0.31:8080" -j KUBE-SEP-AEAGSUGGHOQO4QII
-A KUBE-SEP-RQQLHIJEG7RZ5KZC -p tcp -m comment --comment "busboard/api:http" -m tcp -j DNAT --to-destination 10.252.0.29:8080
-A KUBE-SEP-AEAGSUGGHOQO4QII -p tcp -m comment --comment "busboard/api:http" -m tcp -j DNAT --to-destination 10.252.0.31:8080
```

Read it as a recipe:

1. A connection to `10.253.254.127`, port 80, jumps to the Service's chain.
2. With **probability 0.5** it takes the first pod; otherwise it falls through to the second. (With three pods the
   first rule says 0.333, the second 0.5 of what is left, the last takes the rest.)
3. **DNAT** (destination NAT) rewrites the packet's destination to the chosen pod, port 8080, and it goes there
   directly. The answer is rewritten back on the way out.

Nothing sits in the middle of the traffic: no proxy process copies bytes. The choice is made once per connection, by
the kernel, which is why it is fast, and why a long-lived connection stays on one pod. kube-proxy can also write the
same rules with the newer **nftables** (stable since Kubernetes 1.33 and the recommended mode for new clusters), or use
IPVS (deprecated). Either way, the Service address is a rule, not a machine.
:::

:::step{type=try title="A Service that finds nothing"}
`k8s/cache.yaml` holds Busboard's Redis: a Deployment and a Service named `cache`. Apply the whole folder (the
NodePort file is still only a comment, so it adds nothing), then ask Redis for a `PING` by name:

```bash run
cd /workspace/04-services-dns && kubectl apply -f k8s/; kubectl rollout status deployment/cache -n busboard --timeout=60s >/dev/null; kubectl run redis-test -n busboard --image=redis:8.6-alpine --restart=Never -- redis-cli -h cache ping >/dev/null; sleep 5; kubectl logs redis-test -n busboard; kubectl delete pod redis-test -n busboard >/dev/null
```

```text
service/api unchanged
deployment.apps/cache created
service/cache created
Could not connect to Redis at cache:6379: Connection refused
```

The name resolved (otherwise the message would say it could not resolve `cache`), and the connection was refused. Redis
itself is fine: it runs. Ask the Service what it found:

```bash run
kubectl get endpointslices -n busboard -l kubernetes.io/service-name=cache; kubectl describe svc cache -n busboard | grep -E "^(Selector|Endpoints)"
```

```text
NAME          ADDRESSTYPE   PORTS     ENDPOINTS   AGE
cache-9lkln   IPv4          <unset>   <unset>     1s
Selector:                 app.kubernetes.io/component=cahce,app.kubernetes.io/part-of=busboard
Endpoints:
```

**No endpoints.** A Service with no endpoints still has its address and its DNS name, so everything looks normal until
the first connection, which the node refuses at once. "Connection refused from a Service name" almost always means
"the selector matches nothing" (or nothing ready, chapter 9). Read the selector against the pods' labels, letter by
letter.
:::

:::step{type=task task=cache_and_preview title="Your turn: fix the cache, open a port" file="04-services-dns/k8s/api-preview.yaml" line="1-3"}
1. Fix the selector of the `cache` Service in `04-services-dns/k8s/cache.yaml` (the Deployment part is right).
2. Fill `04-services-dns/k8s/api-preview.yaml` with a Service named `api-preview` in `busboard`, `type: NodePort`,
   with the API pods' two labels as its selector and one port: `port: 80`, `targetPort: 8080`, `nodePort: 30081`.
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
cache-9lkln   IPv4          6379    10.252.0.33   23s
NAME          TYPE       CLUSTER-IP      EXTERNAL-IP   PORT(S)        AGE
api-preview   NodePort   10.253.14.210   <none>        80:30081/TCP   2s
{"status":"ok"}
```

`80:30081/TCP` reads "the Service's port 80, opened on every node as 30081". This machine is the only node, so
`127.0.0.1:30081` reaches the API from your terminal, with no `kubectl exec` and no `port-forward`. A NodePort Service
also has an ordinary cluster IP: each type adds to the one before.

The usual slips:

- **Still refused right after the fix**: kube-proxy rewrites its rules a moment after the change. When this page was
  written, a test started in the same second as the fix was refused; two seconds later Redis answered `PONG`.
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
`redis-cli -h cache ping` from a pod says "Connection refused", yet the Redis pod is running. What is the most likely
cause?
:::
- [ ] Redis needs a password
- [x] The Service's selector matches no ready pod, so it has no endpoints
- [ ] CoreDNS is down
:::explain
If DNS were down, the name would not resolve at all. A resolved name plus an instant refusal points at an empty
EndpointSlice: compare the Service's selector with the pods' labels.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
From a pod in the namespace `busboard`, which of these reaches the API's Service?
:::
- [ ] Only `http://api.busboard.svc.cluster.local`
- [x] `http://api`, `http://api.busboard` and `http://api.busboard.svc.cluster.local` all do
- [ ] Only `http://10.253.254.127`, because names are for outside traffic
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
- diagnose "Connection refused" from a Service name as an empty selector match;
- open a NodePort to reach a Service from the node itself.

Next, chapter 5: configuration and secrets. The feed's token leaves the manifest (where anyone could read it) for a
Secret, settings move to a ConfigMap, and the feed becomes a real Deployment.
:::
