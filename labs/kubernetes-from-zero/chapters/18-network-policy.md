:::step{type=story title="Every pod can reach every pod"}
Right now any pod in the cluster can open a connection to Busboard's Postgres. So can the feed, which has no business
there, and so could a pod an attacker managed to start, or the API of some other team's application sharing the
cluster. Kubernetes' network is flat by design: every pod can reach every other pod, across namespaces and nodes,
unless something says otherwise.

That something is the **NetworkPolicy**. Chapter 17 limited what a compromised container can do on its own machine;
this chapter limits where it can go. The idea is the same as in a well-run building: doors are locked by default, and
each person's card opens only the doors their job needs.

:::mission
Lock every door in `busboard` with one policy, see how a missing DNS rule breaks everything in confusing ways, then open
exactly the connections the board uses, and prove it with a matrix of eight connection tests.
:::
:::

:::step{type=concept title="Policies select pods, and add up"}
Ships are divided into compartments by **watertight doors**. A hole in the hull floods one compartment, and the doors keep the water out of the rest. Network policies divide a cluster the same way: a breach in one pod should stay in that pod.

:::photo{src="/lesson-images/kubernetes/watertight-door.webp" alt="A heavy grey watertight door, standing open, in the engine room of a ship, with machinery on either side" credit="Hervé Cozanet" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AWatertight_door_Abeille_Bourbon.jpg"}
A watertight door on the salvage tug Abeille Bourbon: one compartment can flood, the rest stay dry.
:::

A NetworkPolicy has three parts:

| Part | Means |
|---|---|
| `podSelector` | which pods in this namespace the policy applies to (`{}`: all of them) |
| `policyTypes` | which directions it governs: `Ingress` (into the pods), `Egress` (out of them), or both |
| `ingress` / `egress` rules | what is **allowed**: from or to which pods, namespaces or address ranges, on which ports |

Three rules to remember:

1. **A pod no policy selects allows everything**, as today.
2. **As soon as any policy selects a pod for a direction, that direction allows only what some policy lists.** There
   are no "deny" rules: you deny by selecting and listing nothing.
3. **Policies add up.** A connection is allowed if any policy that selects the pod allows it. And a connection between
   two pods needs **both**: egress allowed at the sender, and ingress allowed at the receiver.

Ports in a policy are the **pods'** ports (8080 for the API), not the Service's (80): the policy is checked after
the Service's address has been rewritten to a pod's.

Kubernetes stores policies; a component of the cluster's network must enforce them. Here that is k3s's built-in
network policy controller (from the kube-router project). Some cluster networks do not enforce policies at all, and
then every policy is silently ignored, which is worth checking on any new cluster.
:::

:::step{type=predict title="Guess first" file="18-network-policy/k8s/00-default-deny.yaml" line="1-3"}
:::question
You apply only a default-deny policy (all pods, Ingress and Egress, nothing allowed). The API asks Redis for arrivals.
What fails first?
:::
- [ ] The connection to Redis, with a timeout
- [x] The lookup of the name "cache", because DNS is a connection too, and egress to DNS is now denied
- [ ] Nothing: Services are exempt from policies
:::explain
Every name lookup is a packet to CoreDNS in kube-system. Default-deny egress blocks it, so programs fail before they
even try to connect.
:::
:::

:::step{type=try title="Deny everything, see what breaks"}
Apply a default-deny policy alone, wait 25 seconds, and look:

```bash run
cd /workspace/18-network-policy && kubectl apply -f /dev/stdin <<'POLICY'
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata: {name: default-deny, namespace: busboard}
spec:
  podSelector: {}
  policyTypes: ["Ingress", "Egress"]
POLICY
sleep 25; kubectl get pods -n busboard --no-headers | awk '{print $1, $2}' | grep -v Completed; curl -s -m 5 -o /dev/null -w "board via gateway: %{http_code}\n" -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals; curl -s -m 5 -o /dev/null -w "board via NodePort: %{http_code}\n" 127.0.0.1:30080/
```

```text
networkpolicy.networking.k8s.io/default-deny created
api-86f878bdd4-n76f6 0/1
api-86f878bdd4-wghrq 0/1
api-canary-78878598c5-lfqzr 0/1
cache-845588d45-jwwnh 1/1
db-0 1/1
feed-7f4f9cf94d-fvs7x 1/1
web-7877894f-nr5nm 1/1
board via gateway: 503
board via NodePort: 200
```

Read it carefully, because real outages look exactly like this:

- The API pods went **NotReady**: their readiness check asks Redis, and the API can reach nothing now.
- The Gateway answers **503**: Traefik has no ready API pod to send to.
- The NodePort still answers **200**: nginx serves the board page from its own files. The page then asks
  `/api/arrivals`, and that fails. A half-broken board.
- The probes themselves still work: on this cluster, traffic from the node to its own pods (the kubelet's probes,
  NodePorts) is not filtered.

And from inside the feed, a name lookup and a direct connection:

```text
resolve cache: [Errno -3] Temporary failure in name resolution after 0.0 s
connect 10.253.213.181 : [Errno 111] Connection refused after 0.0 s
```

"Temporary failure in name resolution" is the classic symptom of forgotten DNS egress, and it sends people looking at
CoreDNS, which is fine. Both failures were instant here: kube-router **rejects** blocked packets. Many other network
plugins **drop** them silently, and then a blocked connection hangs until the client's timeout. Know which kind your
cluster has before you debug at night.
:::

:::step{type=concept title="Busboard's doors"}
Every connection the board uses, and the policy that opens it:

| From | To | Port | Policy (file in `18-network-policy/k8s/`) |
|---|---|---|---|
| every pod | CoreDNS in kube-system | 53 UDP and TCP | `01-dns.yaml` |
| anyone (screens, the Gateway, Preview) | web | 8080 | `web.yaml` (ingress with no `from`: everyone) |
| web | api | 8080 | `web.yaml` (egress) and `api.yaml` (ingress) |
| Traefik (kube-system) | api | 8080 | `api.yaml` (ingress from that namespace's Traefik pods) |
| api | db, cache | 5432, 6379 | `api.yaml` (egress), `db.yaml` and `cache.yaml` (ingress) |
| feed | cache | 6379 | `feed.yaml` (egress), `cache.yaml` (ingress) |
| migrate, backup, restore | db | 5432 | `jobs.yaml` (egress), `db.yaml` (ingress) |

Two shapes of selector you will write:

```yaml
    - from:
        - namespaceSelector:          # pods in namespace kube-system AND labelled traefik (one item, both keys)
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              app.kubernetes.io/name: traefik
```

```yaml
    - from:
        - podSelector:                # pods in this namespace whose component is any of these
            matchExpressions:
              - {key: app.kubernetes.io/component, operator: In, values: [api, api-canary, feed]}
```

Indentation carries meaning: `namespaceSelector` and `podSelector` in **one** list item mean "both"; as **two** items
(each with its own `-`) they mean "either", a classic way to open a door to the whole cluster by accident.
:::

:::step{type=task task=policies_in_place title="Your turn: deny by default, keep the board" file="18-network-policy/k8s/01-dns.yaml" line="1-3"}
1. Fill `18-network-policy/k8s/00-default-deny.yaml`: a NetworkPolicy `default-deny` in `busboard` with Busboard's
   label, `podSelector: {}` and `policyTypes: ["Ingress", "Egress"]`, and nothing else.
2. Fill `01-dns.yaml`: a NetworkPolicy `allow-dns` for every pod (`podSelector: {}`), `policyTypes: ["Egress"]`, with
   one egress rule: to the pods labelled `k8s-app: kube-dns` in the namespace labelled
   `kubernetes.io/metadata.name: kube-system`, ports 53 UDP and 53 TCP.
3. `web.yaml`, `api.yaml`, `feed.yaml` and `jobs.yaml` are written for you. `db.yaml` and `cache.yaml` are the next
   task; their files hold only comments for now. Apply the folder and look:

```bash run
cd /workspace/18-network-policy && kubectl apply -f k8s/ && sleep 20 && kubectl get networkpolicy -n busboard && curl -s -o /dev/null -w "board via gateway: %{http_code}\n" -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals
```

```text
...
NAME           POD-SELECTOR                                      AGE
allow-dns      <none>                                            20s
api            app.kubernetes.io/component in (api,api-canary)   20s
default-deny   <none>                                            63s
feed           app.kubernetes.io/component=feed                  20s
jobs           app.kubernetes.io/component in (backup,migrate)   20s
web            app.kubernetes.io/component=web                   20s
board via gateway: 200
```

(Shortened at the start. With the solution, `db` and `cache` appear in the list too.) The API is ready again, the
Gateway answers, and the board is live. While `db.yaml` and `cache.yaml` are still empty, Postgres and Redis are
selected by no policy, so their ingress is open to anyone: the next task closes it.

The usual slips:

- **`no objects passed to apply`** for `db.yaml` and `cache.yaml`: expected while they hold only comments.
- **The board stays at 503**: is `allow-dns` applied? `kubectl exec -n busboard deploy/feed -- python -c "import
  socket; print(socket.gethostbyname('cache'))"` should print an address.
- **`namespaceSelector` and `podSelector` as two list items** in `01-dns.yaml`: that allows DNS to every pod in
  kube-system and to every `kube-dns` pod anywhere. It works, and it is wider than meant.

Press **Check**.
:::

:::step{type=task task=connection_matrix title="Your turn: the connection matrix" file="18-network-policy/k8s/db.yaml" line="1-3"}
1. Fill `18-network-policy/k8s/db.yaml`: a NetworkPolicy `db` selecting `component: db`, `policyTypes:
   ["Ingress"]`, with one ingress rule: from pods whose component is `api`, `api-canary`, `migrate` or `backup`, on TCP
   5432.
2. Fill `cache.yaml` the same way: `component: cache`, from `api`, `api-canary` or `feed`, on TCP 6379.
3. Apply, then test eight connections. `18-network-policy/try-edge.sh` starts a throwaway pod wearing a component label
   and tries one connection (`none` means no component label):

```bash run
cd /workspace/18-network-policy && kubectl apply -f k8s/ && for e in "web api 80" "api db 5432" "api cache 6379" "feed cache 6379" "web db 5432" "feed db 5432" "none api 80" "none db 5432"; do bash try-edge.sh $e; done
```

```text
...
web    -> api    80    open
api    -> db     5432  open
api    -> cache  6379  open
feed   -> cache  6379  open
web    -> db     5432  blocked
feed   -> db     5432  blocked
none   -> api    80    blocked
none   -> db     5432  blocked
```

The first four are the board's real connections; the last four are not, and now cannot happen.

Note `api 80`, not `api 8080`: the test connects to the **Service** `api`, which listens on 80 and forwards to the
pods' 8080. When this page was written the first matrix tried `web api 8080`, got `blocked`, and looked like a policy
bug: nothing listens on port 8080 of the Service. The policy says 8080 because it is checked against the pod.

Check runs the same eight tests (and one more), from its own pods.

Press **Check**.
:::

:::step{type=history title="From flat networks to zero trust"}
Kubernetes was built on a flat network on purpose: every pod gets a real address and can reach every other, with no
port mapping, so that programs work as they would on ordinary machines. **NetworkPolicy** was added on top and became
stable in **1.7** (2017); egress rules and address-block rules followed in 1.8. Enforcement was left to the network
plugins, which is why some clusters still ignore policies entirely.

Policies are one piece of what the industry calls **zero trust**: no connection is trusted because of where it comes
from, only because of who it is. Google's internal version, BeyondCorp (published from 2014), made the idea famous.
Service meshes such as Istio and Linkerd go a step further than NetworkPolicy, giving each pod a cryptographic identity
and encrypting every connection with mutual TLS, and newer network plugins (Cilium, built on eBPF) can filter by HTTP
path and DNS name rather than by address and port.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
After default-deny, every program in a namespace logs "Temporary failure in name resolution". What is missing?
:::
- [ ] CoreDNS has crashed
- [x] An egress rule allowing DNS (port 53, UDP and TCP) to CoreDNS in kube-system
- [ ] The Services were deleted
:::explain
Name lookups are network traffic too. Default-deny egress blocks them until a policy allows port 53 to kube-dns.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Two policies select the API's pods: one allows ingress from web, the other from Traefik. Is a connection from Traefik
allowed?
:::
- [ ] No: the first policy does not list Traefik
- [x] Yes: policies add up, and a connection is allowed if any policy selecting the pod allows it
- [ ] Only if both policies list Traefik
:::explain
There are no deny rules in NetworkPolicy. Each policy adds what it allows; selection alone closes what nobody allows.
:::
:::

:::step{type=recap}
You can now:

- explain how NetworkPolicies select pods, govern directions and add up, and that a connection needs egress at one end
  and ingress at the other;
- deny everything in a namespace with one policy, and allow DNS so names still resolve;
- open exactly the connections an application uses, with pod, namespace and `matchExpressions` selectors;
- read the symptoms of a missing rule: NotReady pods, 503s, "Temporary failure in name resolution", refusals or
  timeouts depending on the network plugin;
- test a connection matrix with throwaway pods wearing labels, on Service ports.

Next, chapter 19: disruptions and scheduling. What happens to Busboard when the node is drained for maintenance, how to
say "never take the database down by accident", and how pods choose where to run.
:::
