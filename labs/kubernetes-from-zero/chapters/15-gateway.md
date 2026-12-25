:::step{type=story title="A real front door"}
Until now, the board reached the outside world through a NodePort: port 30080 on the node, opened by a Service of type
NodePort. That works on one machine. It does not give Busboard what every public web service needs: one address on
the standard port 80 (and 443), many host names on that one address, rules that send `/api` one way and everything
else another, and the ability to shift traffic between versions without touching the applications.

In Kubernetes those jobs belong to a **gateway**: a proxy at the edge of the cluster, configured by Kubernetes
objects. For years the standard object for it was the **Ingress**, and the most popular program behind it was
**Ingress NGINX**. In 2026 that program was retired, and the Ingress API has been frozen. Its successor is the
**Gateway API**, which this chapter uses, with Traefik as the program behind it.

:::tip
**This chapter starts** with the whole board, and with the Gateway API and Traefik freshly installed: the page does that when you
open the chapter, in about a minute. (`sh /lab/setup/15-gateway.sh` does it again by hand.) Did you skip chapters, or is this a new
machine? Then the page adds what is missing, in one to four minutes. Is a task of chapter 14 still open? Then put the cluster to
this start yourself: `bash /lab/setup/busboard.sh 15`. Your files in `/workspace` stay.
:::

:::mission
Give Busboard a Gateway on port 80 and a route by host name, read a route's status when it breaks, build the same door as an
Ingress, and split the API's traffic 90/10 with a canary, using nothing but two numbers.
:::
:::

:::step{type=concept title="Three objects, three owners"}
The Gateway of India in Mumbai was finished in 1924. Important guests who came by ship stepped ashore there, and entered the city
through its arch. A cluster's gateway is that arch: one front door, through which every outside request enters and is sent on its way.

:::photo{src="/lesson-images/kubernetes/gateway-of-india.webp" alt="The Gateway of India in Mumbai, a large basalt arch with four turrets, with a crowd of visitors on the plaza in front of it under a blue sky" credit="A.Savin" license="Free Art License" source="https://commons.wikimedia.org/wiki/File%3AMumbai_03-2016_30_Gateway_of_India.jpg"}
The Gateway of India, Mumbai: the city's front door to the sea.
:::

The Gateway API splits the old Ingress into three kinds of object, because three different people own them:

| Object | Owned by | Says |
|---|---|---|
| **GatewayClass** | the cluster's provider | "this kind of gateway is run by this controller" (here: `traefik`, served by Traefik) |
| **Gateway** | the platform team | "open these **listeners**: this port, this protocol, maybe these host names and a TLS certificate" |
| **HTTPRoute** | the application team | "for these host names and paths, send traffic to these Services, in these proportions" |

An Ingress mixed all three into one object, and everything beyond host and path (timeouts, rewrites, canaries, header
matching) had to be written as **annotations**: free text that nobody checks, with other words for every controller. The
Gateway API has real fields for those features, which the API server validates, and the same route works with every
controller that passes the Gateway API's tests: Traefik, Envoy Gateway, Istio, Cilium, the clouds' load balancers.

This is one request on its way through all of them:

:::trace{title="GET http://board.varunpur.local/api/arrivals"}
| moment | who | does what |
|---|---|---|
| 1 | the browser | connects to the node, port 80, and says which host name it wants |
| 2 | the Service `traefik` | passes the connection to Traefik's pod, port 8000 |
| 3 | Traefik, by the **Gateway** | has a listener on this port, so it reads the request |
| 4 | Traefik, by the **HTTPRoute** | finds the route for this host name, and in it the rule for `/api` |
| 5 | Traefik | sends the request on to a ready pod of the Service `api`, the backend of that rule |
| 6 | the API | answers, and the answer goes back the same way |
:::

Kubernetes itself knows none of these kinds. This chapter's setup taught them to the API server (as CRDs, "custom resource
definitions": chapter 23 makes one) and installed **Traefik 3.7**, both from charts that k3s carries, with Helm (chapter 22
explains Helm):

```bash run
kubectl get gatewayclass; kubectl get svc -n kube-system traefik
```

```text
NAME      CONTROLLER                      ACCEPTED   AGE
traefik   traefik.io/gateway-controller   True       32s
NAME      TYPE           CLUSTER-IP      EXTERNAL-IP   PORT(S)                      AGE
traefik   LoadBalancer   10.253.55.134   10.88.41.68   80:31077/TCP,443:31546/TCP   32s
```

Traefik's Service is a `LoadBalancer`. On a cloud, that type orders a real load balancer with a public address. On
k3s, **ServiceLB** answers it by opening ports 80 and 443 on the node itself, and the node's address becomes the
`EXTERNAL-IP`: the honest local equivalent.
:::

:::step{type=predict title="Guess first" file="15-gateway/k8s/gateway.yaml" line="1-11"}
:::question
Passengers reach Traefik on port 80 of the node. Which port should the listener of Busboard's Gateway name?
:::
- [ ] Port 80, because that is where the passengers' requests arrive
- [ ] Any free port, because the GatewayClass picks the real one
- [x] The port on which Traefik's program itself listens
:::explain
Traefik compares the port of a listener with the ports on which its own program listens. The passengers' port 80 belongs to the
Service in front of it, which passes the connection on to another port. The next step shows which one that is. (Other gateway
programs have other rules: with many of them, port 80 is the right answer.)
:::
:::

:::step{type=try title="Two listeners, one that works" file="15-gateway/practice/two-gateways.yaml" line="1-24"}
`15-gateway/practice/two-gateways.yaml` has two Gateways that differ in one number: the port of their listener. Apply both,
give Traefik a few seconds, and ask each what became of it:

```bash run
cd /workspace/15-gateway && kubectl apply -f practice/two-gateways.yaml && sleep 6; for g in try-80 try-8000; do echo "$g"; kubectl get gateway $g -n busboard -o jsonpath="{range .status.conditions[*]}  {.type}={.status} {.reason}: {.message}{'\n'}{end}"; done; kubectl delete -f practice/two-gateways.yaml
```

```text
gateway.gateway.networking.k8s.io/try-80 created
gateway.gateway.networking.k8s.io/try-8000 created
try-80
  Accepted=False ListenersNotValid: At least one Listener must be valid
  Programmed=False Invalid: No Listener is valid
try-8000
  Accepted=True Accepted: Gateway successfully scheduled
  Programmed=True Programmed: Gateway successfully programmed
gateway.gateway.networking.k8s.io "try-80" deleted from busboard namespace
gateway.gateway.networking.k8s.io "try-8000" deleted from busboard namespace
```

Each controller has its own rule for the port of a listener. Traefik serves a listener only when one of its **entry points** (the
ports on which its program listens) has the same number. Its entry point for plain HTTP is 8000, and the Service passes port 80 on
to it. With many other controllers you write the port that the outside uses, so 80. Envoy Gateway, for example, makes a new Service
for each Gateway, with your ports. So read the guide of your controller once.

The good news is in the output: the Gateway API reports such problems in plain words, on the object itself.

(Traefik could also have made one Gateway for all to share. The one it offers takes routes only from its own namespace,
`kube-system`, and Busboard's route lives in `busboard`. A Gateway of its own is clearer, and is what platform teams usually
give each application or team.)
:::

:::step{type=concept title="A route, rule by rule"}
Here is the route of the public library's website. Two programs stand behind one host name: `search` answers everything below
`/search`, and `website` the rest:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: website
  namespace: library
spec:
  parentRefs:
    - name: library                  # the Gateway it belongs to
  hostnames:
    - books.library.example
  rules:
    - matches:                       # rule 1: which requests...
        - path:
            type: PathPrefix
            value: /search
      backendRefs:                   # ...go to which Service
        - name: search
          port: 9200
    - matches:                       # rule 2
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: website
          port: 8000
```

- `PathPrefix` compares whole parts of the path: `/search` matches `/search` and `/search/new`, and not `/searching`.
- When two rules match, the **longest** path wins. Every path begins with `/`, so rule 2 gets what no other rule wants. The
  order in the file does not matter.
- `port` in a `backendRef` is the port of the **Service**, not of the container.
:::

:::step{type=task task=gateway_route title="Your turn: a Gateway and a route" file="15-gateway/k8s/route.yaml" line="13-16"}
1. `15-gateway/k8s/gateway.yaml` is Busboard's Gateway without a listener. Give it one, for plain HTTP, on the port that
   Traefik can serve.
2. `15-gateway/k8s/route.yaml` names its Gateway and its host name already. Give it two rules: everything below `/api` goes
   straight to the Service `api` (skipping nginx), and everything else to the Service `web`. `kubectl get svc -n busboard`
   shows their ports. Leave the TODO about the canary for later.
3. Apply both, and read what the Gateway and the route say about themselves:

```bash run
cd /workspace/15-gateway && kubectl apply -f k8s/gateway.yaml && kubectl wait --for=condition=Programmed gateway/busboard -n busboard --timeout=25s && kubectl get gateway busboard -n busboard && kubectl apply -f k8s/route.yaml && sleep 3 && kubectl get httproute board -n busboard -o jsonpath="{range .status.parents[0].conditions[*]}{.type}={.status} {.reason}{'\n'}{end}"
```

```text
gateway.gateway.networking.k8s.io/busboard created
gateway.gateway.networking.k8s.io/busboard condition met
NAME       CLASS     ADDRESS       PROGRAMMED   AGE
busboard   traefik   10.88.41.68   True         0s
httproute.gateway.networking.k8s.io/board created
Accepted=True Accepted
ResolvedRefs=True ResolvedRefs
```

4. Ask by host name. No DNS server knows `board.varunpur.local`, so curl says the name itself with `-H "Host: ..."`:

```bash run
curl -s -o /dev/null -w "/ -> %{http_code}\n" -H "Host: board.varunpur.local" 127.0.0.1/; curl -s -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals | head -c 100; echo; curl -s -w " -> %{http_code}\n" -H "Host: other.varunpur.local" 127.0.0.1/
```

```text
/ -> 200
{"city":"Varunpur","updated":"23:26:53","served_by":"api-666b566ddb-5tkcv","source":"live","age_s":0
404 page not found
 -> 404
```

Port 80, by name. Another host name gets Traefik's own 404: one front door can serve many applications, and each route claims
its own names.

The usual slips:

- **`Accepted=False` or `Programmed=False`** on the Gateway: the listener names a port that is none of Traefik's entry points.
- **`ResolvedRefs=False`** on the route: a backend's name or port is not one that the Services have. The message says which.
- **Everything answers, and Check still misses the rule for `/api`**: the rule is not there, or its path is misspelt. The request
  goes to `web` then, and nginx passes it on to the API, as in chapter 8. It works, and takes the longer way.

Press **Check**.
:::

:::step{type=try title="When a route goes wrong"}
Every route reports two conditions for each Gateway it belongs to: **Accepted** (the Gateway took the route) and
**ResolvedRefs** (every backend exists). Break yours on purpose. This sends the route to a Service `webb`, which does not
exist, and leaves your file alone:

```bash run
cd /workspace/15-gateway && sed "s/name: web\b/name: webb/" k8s/route.yaml | kubectl apply -f - && sleep 3; kubectl get httproute board -n busboard -o jsonpath="{range .status.parents[0].conditions[*]}{.type}={.status} {.reason}: {.message}{'\n'}{end}"; curl -s -o /dev/null -w "/ -> %{http_code}\n" -H "Host: board.varunpur.local" 127.0.0.1/; curl -s -o /dev/null -w "/api/arrivals -> %{http_code}\n" -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals
```

```text
httproute.gateway.networking.k8s.io/board configured
Accepted=True Accepted:
ResolvedRefs=False BackendNotFound: Cannot load HTTPBackendRef busboard/webb: getting service: service "webb" not found
/ -> 500
/api/arrivals -> 200
```

The route is accepted, one reference is not resolved, and the message names the missing Service. Requests for `/` get a 500,
while `/api` goes on working: only the broken rule is broken. "Look at the route's status" is the first step of every Gateway
API debugging session. Put your own file back:

```bash run
kubectl apply -f /workspace/15-gateway/k8s/route.yaml && sleep 3; curl -s -o /dev/null -w "/ -> %{http_code}\n" -H "Host: board.varunpur.local" 127.0.0.1/
```

```text
httproute.gateway.networking.k8s.io/board configured
/ -> 200
```
:::

:::step{type=try title="The same door as an Ingress" file="15-gateway/practice/ingress.yaml" line="7-19"}
New applications get a Gateway. But the clusters you will meet at work are full of **Ingress** objects, and somebody has to read
and change them. So build the same door once more in the older way. Traefik serves both kinds.

`15-gateway/practice/ingress.yaml` has one path so far:

```yaml
spec:
  ingressClassName: traefik
  rules:
    - host: old.varunpur.local
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: web
                port:
                  number: 8080
```

| Field | Says |
|---|---|
| `ingressClassName` | which controller has to serve this Ingress, like the `gatewayClassName` of a Gateway |
| `host` | for which host name the paths below it count |
| `path`, `pathType: Prefix` | this path and everything below it. The longest one that fits wins, as in an HTTPRoute |
| `pathType: Exact` | this one path, and nothing below it |
| `backend.service` | where these requests go: one Service and its port. There is no `weight`, so no canary either |

**Now you.** Add a second entry to `paths`, in the same shape: `/api` and everything below it goes to the Service `api`, port 80.
Then apply the file and ask three paths. `server` is the name with which a web server signs its answers:

```bash run
cd /workspace/15-gateway && kubectl apply -f practice/ingress.yaml && sleep 4; for p in / /api/arrivals /api/stops; do curl -s -o /dev/null -w "$p -> %{http_code} from %header{server}\n" -H "Host: old.varunpur.local" 127.0.0.1$p; done
```

```text
ingress.networking.k8s.io/board-ingress created
/ -> 200 from nginx/1.30.6
/api/arrivals -> 200 from uvicorn
/api/stops -> 200 from uvicorn
```

The board's page comes from nginx. The two paths of the API are answered by `uvicorn`, the server program in the API's own container.
(Does `/api/arrivals` come from nginx on your machine? Then the second path is not in the cluster yet. The board works all the same,
because nginx passes `/api` on, as in chapter 8. The second path saves that detour.)

`kubectl describe` shows an Ingress the way its controller sees it:

```bash run
kubectl describe ingress board-ingress -n busboard | sed -n "/^Rules/,/^Annotations/p"
```

```text
Rules:
  Host                Path  Backends
  ----                ----  --------
  old.varunpur.local
                      /      web:8080 (10.252.0.74:8080)
                      /api   api:80 (10.252.0.72:8080,10.252.0.73:8080)
Annotations:          <none>
```

It looks up every Service and writes the pods behind it in brackets. Look here first when an Ingress does not work. For a Service
that does not exist it says `<error: services "apii" not found>`, and brackets with nothing in them mean that no pod is ready.

**Change a path.** From now on, only the arrivals shall skip nginx, and no other path of the API. That takes two words of your
second entry: the `path`, and its `pathType`. Change them, apply, and ask again:

```bash run
cd /workspace/15-gateway && kubectl apply -f practice/ingress.yaml && sleep 4; for p in / /api/arrivals /api/stops; do curl -s -o /dev/null -w "$p -> %{http_code} from %header{server}\n" -H "Host: old.varunpur.local" 127.0.0.1$p; done
```

```text
ingress.networking.k8s.io/board-ingress configured
/ -> 200 from nginx/1.30.6
/api/arrivals -> 200 from uvicorn
/api/stops -> 200 from nginx/1.30.6
```

`/api/stops` fits only `/` now, so it takes the way through nginx again.

For a host name and a few paths, an Ingress is shorter than Gateway and route together: one object. What it does not have are
conditions like `ResolvedRefs`, which say on the object itself what is wrong. And everything beyond host and path has to go into
annotations, in the words of the one controller that reads them.

kubectl can also write the first draft of such a file. A path with a `*` at its end becomes a `Prefix`, one without it an `Exact`:

```bash
kubectl create ingress books -n library --class=traefik --rule="books.library.example/*=website:8000" --dry-run=client -o yaml
```

The Ingress objects out there go on working, and the Kubernetes project's tool `ingress2gateway` translates them. New work goes to
the Gateway API. So take this one away again:

```bash run
kubectl delete -f /workspace/15-gateway/practice/ingress.yaml
```
:::

:::step{type=history title="The end of Ingress NGINX"}
The Ingress API arrived in Kubernetes 1.1 (2015) and became stable only in 1.19 (2020), by which time its limits were
clear. The Gateway API was designed from 2019 by a Kubernetes working group and reached **v1.0 in October 2023**; the
version this cluster runs is 1.7.

Ingress NGINX was one of the most popular controllers for Ingress objects. The security company Wiz found it in more than 41% of the
clusters that face the internet. In March 2025 its researchers disclosed **IngressNightmare** (CVE-2025-1974, scored 9.8 of 10): the
controller's admission webhook could be made to run attacker-supplied configuration, giving anyone who could reach it the
controller's access to every Secret in the cluster. Wiz counted more than 6,500 clusters exposing that webhook to the
internet. The flaw was fixed, but it showed how much a small, overstretched team was carrying. On **11 November 2025**
the Kubernetes project announced that Ingress NGINX would be retired; its last releases came on **19 March 2026**, and
its repository was archived. The Ingress documentation now says plainly that the Ingress API "has been frozen".
Clusters still running it get no security fixes at all.
:::

:::step{type=concept title="A canary with two numbers"}
Chapter 12 named canary releases: send a small share of traffic to a new version, watch it, then grow the share.
With the Gateway API, the split is two numbers on a route's backends. The library tries its next search service on a few
readers first:

```yaml
      backendRefs:
        - name: search
          port: 9200
          weight: 95
        - name: search-next
          port: 9200
          weight: 5
```

Requests are shared in proportion to the weights: here nineteen in twenty go to `search`, and one in twenty to the new
version. A `backendRef` without a `weight` has the weight 1.

Growing the canary is editing the numbers (50 and 50, then 0 and 100). Taking it back is setting its weight to 0. No pod
restarts either way.

Busboard's canary is ready in `15-gateway/k8s/api-canary.yaml`: a Deployment with a Service of its own. It is one copy of the
same image, which reports itself as `1.2.0-canary`. Its pods carry the component `api-canary`, not `api`, so the Service `api`
does not pick them up; only the route sends them traffic.
:::

:::step{type=task task=canary_split title="Your turn: a 90/10 canary" file="15-gateway/k8s/route.yaml" line="14-16"}
1. Start the canary and wait for it:

```bash run
cd /workspace/15-gateway && kubectl apply -f k8s/api-canary.yaml && kubectl rollout status deployment/api-canary -n busboard
```

```text
deployment.apps/api-canary created
service/api-canary created
Waiting for deployment "api-canary" rollout to finish: 0 of 1 updated replicas are available...
deployment "api-canary" successfully rolled out
```

2. In `15-gateway/k8s/route.yaml`, change the rule for `/api`: of a hundred requests, ninety go to `api` as before, and ten to
   `api-canary`. The rule for `/` stays as it is.
3. Apply it, send 200 requests, and count who answered:

```bash run
cd /workspace/15-gateway && kubectl apply -f k8s/route.yaml && sleep 3 && for i in $(seq 200); do curl -s -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals | grep -q 'served_by":"api-canary' && echo canary || echo api; done | sort | uniq -c
```

```text
httproute.gateway.networking.k8s.io/board configured
    180 api
     20 canary
```

Twenty of 200: one in ten, exactly. Traefik does not throw dice for each request. It hands them out in turn, nine to `api` and one to
`api-canary`. (A gateway that chooses by chance would show 17 one time and 24 the next.)

Press **Check**. It sends its own 200 requests and accepts a share between 3% and 20%.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A route shows `Accepted=True` and `ResolvedRefs=False`. Where is the problem?
:::
- [x] A Service that the route names does not exist, or not with this port
- [ ] The Gateway refused the route, so no request will ever reach it
- [ ] The host name of the route has no entry in any DNS server so far
:::explain
Accepted is about the Gateway taking the route, and it did. ResolvedRefs is about the route's backends. Read the message: it
names the missing Service. DNS plays no part in either condition.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does a new cluster in 2026 use the Gateway API rather than Ingress with Ingress NGINX?
:::
- [ ] Because Kubernetes 1.37 does not serve Ingress objects any more
- [x] Because that controller gets no fixes now, and Ingress is frozen
- [ ] Because the Gateway API answers requests faster than an Ingress
:::explain
Ingress still works, as the comparison showed, but it will not grow, and its most used controller has been without
maintenance since March 2026. The Gateway API also has real fields for what an Ingress needed annotations for.
:::
:::

:::step{type=recap}
You can now:

- explain GatewayClass, Gateway and HTTPRoute, and who owns each;
- give an application a Gateway (with a listener on the controller's real port) and an HTTPRoute by host and path;
- read a route's `Accepted` and `ResolvedRefs` conditions to find what is wrong;
- write and change an Ingress with paths to several Services, read it with `kubectl describe`, and say what the Gateway API does
  better;
- say what happened to Ingress NGINX (IngressNightmare in March 2025, the last releases in March 2026);
- split traffic for a canary with weighted `backendRefs`, and measure the split;
- explain how a `LoadBalancer` Service gets an address on a cloud and on k3s (ServiceLB).

Next, chapter 16: who may do what. ServiceAccounts, Roles and RoleBindings, a deployment robot that can patch but not
read secrets, and pods that no longer carry an API token they never use.
:::
