:::step{type=story title="Every pod can reach every pod"}
Right now any pod in the cluster can open a connection to Busboard's Postgres. So can the feed, which has no business
there, and so could a pod an attacker managed to start, or the API of some other team's application sharing the
cluster. Kubernetes' network is flat by design: every pod can reach every other pod, across namespaces and nodes,
unless something says otherwise.

That something is the **NetworkPolicy**: an object that says which connections some pods may make and accept. Chapter 17
limited what a compromised container can do inside its own pod; this chapter limits where it can go. The idea is the same as
in a well-run building: doors are locked by default, and each person's card opens only the doors their job needs.

:::tip
**This chapter starts** with the hardened board of chapter 17, and with no NetworkPolicy at all. Did you skip chapters, or is this a
new machine? Then the page adds what is missing, in one to four minutes. Is a task of chapter 17 still open? Then put the cluster to
this start yourself: `bash /lab/setup/busboard.sh 18`. Your files in `/workspace` stay.
:::

:::mission
Lock the API in, and see how a forgotten rule for DNS looks in real life. Then lock every door in `busboard` with one policy,
open exactly the connections that the board uses, and prove it with a matrix of eight connection tests.
:::
:::

:::step{type=concept title="Policies select pods, and add up"}
Ships are divided into compartments by **watertight doors**. A hole in the hull floods one compartment, and the doors keep the
water out of the rest. Network policies divide a cluster the same way: a breach in one pod should stay in that pod.

:::photo{src="/lesson-images/kubernetes/watertight-door.webp" alt="A heavy grey watertight door, standing open, in the engine room of a ship, with machinery on either side" credit="Hervé Cozanet" license="CC BY-SA 3.0" source="https://commons.wikimedia.org/wiki/File%3AWatertight_door_Abeille_Bourbon.jpg"}
A watertight door on the salvage tug Abeille Bourbon: one compartment can flood, the rest stay dry.
:::

The library's catalogue database should hear from its search service, and from nobody else. This is the whole policy:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: catalog
  namespace: library
spec:
  podSelector:                  # 1. which pods this is about
    matchLabels:
      app: catalog
  policyTypes: ["Ingress"]      # 2. which direction
  ingress:                      # 3. what is allowed
    - from:
        - podSelector:
            matchLabels:
              app: search
      ports:
        - {protocol: TCP, port: 5432}
```

| Part | Means |
|---|---|
| `podSelector` | the pods in this namespace that the policy is about (`{}`, an empty selector: all of them) |
| `policyTypes` | the direction it governs: `Ingress` (into the pods), `Egress` (out of them), or both |
| `ingress`, `egress` | what is **allowed**: `from` or `to` which pods, namespaces or address ranges, and on which `ports` |

Three rules to remember:

1. **A pod that no policy selects may do everything**, as today.
2. **As soon as a policy selects a pod for a direction, only what is listed is allowed there.** There are no "deny" rules: you
   deny by selecting a pod and listing nothing.
3. **Policies add up.** A connection is allowed as soon as one of the policies that select the pod allows it.

A connection between two pods has two ends, and **both** must allow it: egress at the sender, ingress at the receiver. The
answer comes back on the same connection and needs no rule of its own.

:::trace{title="The feed talks to Redis, in a namespace where everything is denied by default"}
| moment | what happens | what has to allow it |
|---|---|---|
| 1 | the feed asks CoreDNS: what is the address of `cache`? | egress of the feed, port 53 |
| 2 | CoreDNS answers with the address of the Service | nothing: it is an answer |
| 3 | the feed opens a connection to that address, port 6379 | nothing yet |
| 4 | the node puts the address of a Redis pod in the place of the Service's | nothing |
| 5 | the connection leaves the feed's pod | egress of the feed: to the Redis pods, port 6379 |
| 6 | the connection arrives at the Redis pod | ingress of Redis: from the feed, port 6379 |
| 7 | Redis answers | nothing: it is an answer |
:::

Look at moment 4: policies are checked with the addresses and ports of the **pods**. So a policy says 8080 for the API, where its
pods listen, and not 80, the port of its Service.

Kubernetes only stores policies. A part of the cluster's network has to enforce them. Here that is k3s's built-in network policy
controller (it comes from the kube-router project). Some cluster networks do not enforce policies at all, and then every policy is
silently ignored. And k3s's controller needs a moment to notice a new pod. When we measured it, a pod could still send anywhere in its
first half second. And in its first moments it was refused at the database, although a policy lets it in there. So a program that starts
should try more than once: the backup of chapter 14 waits until the database answers. Both are worth a test on any new cluster.
:::

:::step{type=predict title="Guess first" file="18-network-policy/practice/lock-api.yaml" line="1-11"}
:::question
A policy selects the API's pods for `Egress`, and allows nothing. The API wants to ask Redis for the arrivals. What fails first?
:::
- [ ] The connection to Redis, which hangs until the client gives up
- [x] The question for the address of `cache`: that is a connection, too
- [ ] Nothing: the name of a Service works without any connection
:::explain
A name lookup is a packet to CoreDNS in `kube-system`. If the way out is closed, programs fail before they even try to connect.
:::
:::

:::step{type=try title="Lock the API in, and see what breaks" file="18-network-policy/practice/lock-api.yaml" line="7-11"}
`18-network-policy/practice/lock-api.yaml` closes the way out for the API and its canary, and for nobody else. Apply it, wait for
the probes to notice, and look at the board from two sides:

```bash run
cd /workspace/18-network-policy && kubectl apply -f practice/lock-api.yaml && sleep 25; kubectl get pods -n busboard | grep -v Completed; curl -s -m 5 -o /dev/null -w "the page, through the NodePort: %{http_code}\n" 127.0.0.1:30080/; curl -s -m 8 -o /dev/null -w "the arrivals, through the Gateway: %{http_code}\n" -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals
```

```text
networkpolicy.networking.k8s.io/lock-api created
NAME                          READY   STATUS      RESTARTS      AGE
api-5668985b9f-qs6wk          0/1     Running     0             106s
api-5668985b9f-qzljx          0/1     Running     0             106s
api-canary-75784f7f66-vkwmc   0/1     Running     0             50s
cache-6cdbd5d755-4s89v        1/1     Running     0             107s
db-0                          1/1     Running     0             106s
feed-75c4bf494f-5b5zb         1/1     Running     0             106s
web-84c45db44b-hchjc          1/1     Running     0             106s
the page, through the NodePort: 200
the arrivals, through the Gateway: 503
```

Two signs, and they do not say "network". The API's pods run, and are not **ready**: their readiness probe asks Redis, and that
question no longer gets through. A pod that is not ready leaves its Service, so the Gateway has nobody to pass the request to and
answers 503. The page itself still comes with 200, because nginx serves it from its own files. On the screens at the bus stops, the
frame would be there and the arrivals missing.

Now ask from inside of an API pod. `practice/ask.py` looks up the name `cache`, and then connects to Redis' address directly:

```bash run
cd /workspace/18-network-policy && kubectl exec -i -n busboard deploy/api -- python - < practice/ask.py
```

```text
look up the name cache: [Errno -3] Temporary failure in name resolution (after 20.0 s)
connect to 10.253.149.213, port 6379: [Errno 111] Connection refused (after 1.0 s)
```

This is how a forgotten DNS rule looks in real life: **"Temporary failure in name resolution"**. The program does not get as far as
Redis; it fails while it asks for the address. The second line uses the address directly and fails, too: the way out is closed for
everything, and DNS is only the first thing that a program notices.

Here the second answer is a quick refusal, because kube-router rejects what is not allowed. Many other network plugins drop the packet
without a word. Then the same mistake looks like a connection that hangs until the program gives up.

Open the door again. The API recovers by itself:

```bash run
cd /workspace/18-network-policy && kubectl delete -f practice/lock-api.yaml && kubectl rollout status deployment/api -n busboard && kubectl exec -i -n busboard deploy/api -- python - < practice/ask.py
```

```text
networkpolicy.networking.k8s.io "lock-api" deleted from busboard namespace
Waiting for deployment "api" rollout to finish: 0 of 2 updated replicas are available...
Waiting for deployment "api" rollout to finish: 0 of 2 updated replicas are available...
Waiting for deployment "api" rollout to finish: 0 of 2 updated replicas are available...
deployment "api" successfully rolled out
look up the name cache: 10.253.149.213 (after 0.0 s)
connect to 10.253.149.213, port 6379: connected (after 0.0 s)
```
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

Three shapes of selector do all of this. `podSelector` with `matchLabels` you know. Its longer form, `matchExpressions`, takes a list
of values; `api.yaml` uses it to be about two kinds of pods at once:

```yaml
  podSelector:
    matchExpressions:
      - {key: app.kubernetes.io/component, operator: In, values: [api, api-canary]}
```

And pods of **another** namespace need a `namespaceSelector`. The library lets the scanner of the IT department in:

```yaml
  ingress:
    - from:
        - namespaceSelector:          # one item: pods with the label app=scanner
            matchLabels:              # IN a namespace with the label team=it
              team: it
          podSelector:
            matchLabels:
              app: scanner
```

Every namespace carries its own name as a label, `kubernetes.io/metadata.name`, so you can choose one by its name.

Read the dashes with care. With **one** dash, as here, both conditions must hold. With a second dash in front of `podSelector`
there are two items, and one is enough: every pod in the IT namespaces, and also every `scanner` pod **of the library's own
namespace**. A `podSelector` that stands alone never looks outside of the policy's namespace. That is good to know, because in another namespace a
pod can wear any label that its owner likes, also `api`. That one dash is a classic way to
open a door to far too many.
:::

:::step{type=task task=policies_in_place title="Your turn: deny by default, keep the board" file="18-network-policy/k8s/01-dns.yaml" line="1-3"}
1. Write `18-network-policy/k8s/00-default-deny.yaml`: a NetworkPolicy named `default-deny` in the namespace `busboard`. It is about
   every pod, for both directions, and allows nothing.
2. Write `01-dns.yaml`: a NetworkPolicy named `allow-dns` in `busboard`. It is about every pod, too, and only about the way out. One
   rule: to the pods of CoreDNS on port 53, for both protocols, UDP and TCP. CoreDNS runs in the namespace `kube-system`, and its
   pods carry the label `k8s-app: kube-dns`. `api.yaml` in the same folder lets Traefik in from that namespace; the selector has the
   same shape.
3. Give both the label `app.kubernetes.io/part-of: busboard`, like everything of Busboard.
4. The other files are written. `db.yaml` and `cache.yaml` still let everyone in; the next task is about them. Apply the folder and
   look:

```bash run
cd /workspace/18-network-policy && kubectl apply -f k8s/ && sleep 20 && kubectl get networkpolicy -n busboard && curl -s -o /dev/null -w "the arrivals, through the Gateway: %{http_code}\n" -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals
```

```text
networkpolicy.networking.k8s.io/default-deny created
networkpolicy.networking.k8s.io/allow-dns created
networkpolicy.networking.k8s.io/api created
networkpolicy.networking.k8s.io/cache created
networkpolicy.networking.k8s.io/db created
networkpolicy.networking.k8s.io/feed created
networkpolicy.networking.k8s.io/jobs created
networkpolicy.networking.k8s.io/web created
NAME           POD-SELECTOR                                      AGE
allow-dns      <none>                                            21s
api            app.kubernetes.io/component in (api,api-canary)   20s
cache          app.kubernetes.io/component=cache                 20s
db             app.kubernetes.io/component=db                    20s
default-deny   <none>                                            21s
feed           app.kubernetes.io/component=feed                  20s
jobs           app.kubernetes.io/component in (backup,migrate)   20s
web            app.kubernetes.io/component=web                   20s
the arrivals, through the Gateway: 200
```

Everything is closed now, and the board still runs, because every connection that it needs is listed somewhere. `<none>` under
`POD-SELECTOR` is an empty selector: all pods.

The usual slips:

- **The arrivals stay at 503 or 504**: ask from inside of the API again, with the command of the step before
  (`kubectl exec -i -n busboard deploy/api -- python - < practice/ask.py`). If the name fails, look at `01-dns.yaml`. If only the
  connection fails, `cache.yaml` or `api.yaml` is not applied.
- **`unknown field "spec.egress[0].to[0].ports"`**: `ports` stands beside `to`, not inside of it.
- **Two dashes in `01-dns.yaml`**, one for the namespace and one for the pods: the board works, and port 53 is open to every pod of
  `kube-system`. That is wider than the task allows.

Press **Check**.
:::

:::step{type=task task=connection_matrix title="Your turn: the connection matrix" file="18-network-policy/k8s/db.yaml" line="15-18"}
Who may talk to whom? `18-network-policy/try-edge.sh` tries one connection. It starts a small pod with the label of one component,
which is all that a policy looks at, and lets it knock. Two names are special: `none` is a pod in `busboard` without a component
label, and `outside` is a pod in another namespace, `default`, where no policy holds. The script waits three seconds before it
knocks, because k3s's controller needs a moment to notice a new pod:

```bash run
cd /workspace/18-network-policy && for e in "web db 5432" "outside db 5432" "outside cache 6379"; do bash try-edge.sh $e; done
```

```text
web     -> db    5432  blocked
outside -> db    5432  open
outside -> cache 6379  open
```

None of the three has any business there. `web` is stopped at its **own** door: `web.yaml` lets it out to the API only. The pod from
outside has no such rule, so its way out is open. And `db.yaml` and `cache.yaml` let everyone in: their rule has `ports` and no
`from`. A pod of any other team in this cluster can knock at Busboard's database.

1. In `18-network-policy/k8s/db.yaml`, let in only the components `api`, `api-canary`, `migrate` and `backup`.
2. In `cache.yaml`, let in only `api`, `api-canary` and `feed`.
3. Apply, then try four connections that the board needs, and four that it does not. (Every try starts a pod of its own, so this takes
   a minute or two.)

```bash run
cd /workspace/18-network-policy && kubectl apply -f k8s/ && for e in "web api 80" "api db 5432" "api cache 6379" "feed cache 6379" "web db 5432" "none api 80" "outside db 5432" "outside cache 6379"; do bash try-edge.sh $e; done
```

```text
networkpolicy.networking.k8s.io/default-deny unchanged
networkpolicy.networking.k8s.io/allow-dns unchanged
networkpolicy.networking.k8s.io/api unchanged
networkpolicy.networking.k8s.io/cache configured
networkpolicy.networking.k8s.io/db configured
networkpolicy.networking.k8s.io/feed unchanged
networkpolicy.networking.k8s.io/jobs unchanged
networkpolicy.networking.k8s.io/web unchanged
web     -> api   80    open
api     -> db    5432  open
api     -> cache 6379  open
feed    -> cache 6379  open
web     -> db    5432  blocked
none    -> api   80    blocked
outside -> db    5432  blocked
outside -> cache 6379  blocked
```

The first four are real connections of the board. The last four are not, and now they cannot happen.

The test says `api 80`, because it connects to the **Service** `api`, which listens on 80 and passes on to the pods' 8080. With
`api 8080` you would read `blocked` too, and it would have nothing to do with a policy: the Service has no such port.

The usual slips:

- **The board works, but `api-canary` goes to `0/1` within half a minute**: it is a component of its own, and without the cache
  it is not ready. Is it in both lists?
- **`migrate` is missing in the list of `db.yaml`**: nothing happens today. The next migration Job fails, months later, and nobody
  remembers this file. That is why Check tries it.
- **`podSelector: {}` under `from`**: the pods from outside are refused now, and every pod of `busboard` may still come in. The board
  is safe only as long as each of them has a closed way out. Check opens the way out for its own test pods, so that your way in decides.
- **`operator: In` with `values: api`**: `values` takes a list, in brackets.

Press **Check**. It tries these connections and ten more, with pods of its own.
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
After a default-deny policy, every pod logs "Temporary failure in name resolution". What is missing?
:::
- [ ] A restart of CoreDNS, which does not know the new policy yet
- [ ] A Service named `cache` in the namespace where the pods run
- [x] An egress rule for port 53 to the CoreDNS pods in kube-system
:::explain
Name lookups are network traffic, too. CoreDNS is fine; nobody may send to it. The rule needs UDP and TCP: most questions go by
UDP, and long answers by TCP.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Two policies select the API's pods. One allows ingress from web, the other from Traefik. May Traefik connect?
:::
- [x] Yes: policies add up, and one that allows it is enough
- [ ] No: the first of the policies does not name Traefik at all
- [ ] Only when both of the policies name web and Traefik
:::explain
NetworkPolicies have no "deny" rules. Each one adds what it allows. A connection is closed only when no policy opens it.
:::
:::

:::step{type=recap}
You can now:

- explain how NetworkPolicies select pods, govern directions and add up, and that a connection needs egress at one end
  and ingress at the other;
- deny everything in a namespace with one policy, and allow DNS, so that names still resolve;
- open exactly the connections an application uses, with pod, namespace and `matchExpressions` selectors;
- tell one item with two selectors from two items with one, and say which pods each of them means;
- read the symptoms of a missing rule: pods that are not ready, 503s, "Temporary failure in name resolution", refusals or
  timeouts depending on the network plugin;
- test a connection matrix with throwaway pods that wear labels, from inside of the namespace and from another one.

Next, chapter 19: disruptions and scheduling. What happens to Busboard when the node is drained for maintenance, how to
say "never take the database down by accident", and how pods choose where to run.
:::
