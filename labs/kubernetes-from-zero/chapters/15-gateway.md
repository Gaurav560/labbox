:::step{type=story title="A real front door"}
Until now, the board reached the outside world through a NodePort: port 30080 on the node, opened by a Service of type
NodePort. That works on one machine. It does not give Busboard what every public web service needs: one address on
the standard port 80 (and 443), many host names on that one address, rules that send `/api` one way and everything
else another, and the ability to shift traffic between versions without touching the applications.

In Kubernetes those jobs belong to a **gateway**: a proxy at the edge of the cluster, configured by Kubernetes
objects. For years the standard object for it was the **Ingress**, and the most popular program behind it was
**Ingress NGINX**. In 2026 that program was retired, and the Ingress API has been frozen. Its successor is the
**Gateway API**, which this chapter uses, with Traefik as the program behind it.

:::mission
Give Busboard a Gateway on port 80 and a route by host name, read a route's status when it breaks, compare it with an
Ingress, and split the API's traffic 90/10 with a canary, using nothing but two numbers.
:::
:::

:::step{type=concept title="Three objects, three owners"}
For a century, people arriving in Bombay by sea came ashore through one arch, the Gateway of India, and went on into the city from there. A cluster's gateway is that arch: one front door, through which every outside request enters and is sent on its way.

:::photo{src="/lesson-images/kubernetes/gateway-of-india.webp" alt="The Gateway of India in Mumbai, a large basalt arch with four turrets, with a crowd of visitors on the plaza in front of it under a blue sky" credit="A.Savin" license="Free Art License" source="https://commons.wikimedia.org/wiki/File%3AMumbai_03-2016_30_Gateway_of_India.jpg"}
The Gateway of India, Mumbai: one front door for everyone arriving.
:::

The Gateway API splits the old Ingress into three kinds of object, because three different people own them:

| Object | Owned by | Says |
|---|---|---|
| **GatewayClass** | the cluster's provider | "this kind of gateway is run by this controller" (here: `traefik`, served by Traefik) |
| **Gateway** | the platform team | "open these **listeners**: this port, this protocol, these host names, maybe a TLS certificate" |
| **HTTPRoute** | the application team | "for these host names and paths, send traffic to these Services, in these proportions" |

An Ingress mixed all three into one object, and everything beyond host and path (timeouts, rewrites, canaries, header
matching) had to be written as **annotations**, a different, unchecked dialect for every controller. The Gateway API
puts those features into typed fields that the API server validates, and the same route works with any conformant
controller: Traefik, Envoy Gateway, Istio, Cilium, the clouds' load balancers.

This chapter's setup installed the Gateway API's CRDs (the new kinds) and **Traefik 3.7**, from charts that k3s
carries, with Helm (chapter 22 explains Helm):

```bash run
kubectl get gatewayclass; kubectl get svc -n kube-system traefik
```

```text
NAME      CONTROLLER                      ACCEPTED   AGE
traefik   traefik.io/gateway-controller   True       21s
NAME      TYPE           CLUSTER-IP    EXTERNAL-IP   PORT(S)                      AGE
traefik   LoadBalancer   10.253.94.4   172.25.0.4    80:32678/TCP,443:30274/TCP   21s
```

Traefik's Service is a `LoadBalancer`. On a cloud, that type creates a real load balancer with a public address. On
k3s, **ServiceLB** answers it by opening ports 80 and 443 on the node itself, and the node's address becomes the
`EXTERNAL-IP`: the honest local equivalent.
:::

:::step{type=predict title="Guess first" file="15-gateway/k8s/gateway.yaml" line="1-10"}
:::question
Traefik's Service listens on port 80 of the node. Which port should Busboard's Gateway listener declare?
:::
- [ ] 80, the port the outside world uses
- [x] It depends on the controller; for Traefik it is 8000, the port of its "web" entry point behind port 80
- [ ] Any port: the GatewayClass picks one
:::explain
A Gateway describes ports of the gateway program itself. Traefik serves listeners on its entry points, and the one
behind the Service's port 80 listens on 8000. The next step shows what 80 does.
:::
:::

:::step{type=try title="A listener Traefik cannot serve"}
Two test Gateways, one with a listener on port 80 and one on 8000, looked at six seconds after each was applied:

```text
listener port 80:
  Accepted=False ListenersNotValid: At least one Listener must be valid
  Programmed=False Invalid: No Listener is valid
listener port 8000:
  Accepted=True Accepted: Gateway successfully scheduled
  Programmed=True Programmed: Gateway successfully programmed
```

A Gateway's ports are the **gateway program's** ports, and each controller maps them to what it really listens on.
Traefik serves a listener on an entry point with the same port number; its `web` entry point is 8000, which the
Service exposes as 80. Other controllers make other choices (Envoy Gateway creates a new Service per Gateway with your
ports), so read the controller's guide once. The good news is in the status: the Gateway API reports such problems in
plain words, on the object itself.

Traefik could also have made a default Gateway for every namespace to share, but the default it offers accepts routes
only from its own namespace (`kube-system`), and Busboard's route lives in `busboard`. Giving Busboard a Gateway of its
own, in its own namespace, is clearer, and is what platform teams usually do per application or per team.
:::

:::step{type=task task=gateway_route title="Your turn: a Gateway and a route" file="15-gateway/k8s/route.yaml" line="13-15"}
1. In `15-gateway/k8s/gateway.yaml`, replace the TODO with one listener:

```yaml
  listeners:
    - name: http
      protocol: HTTP
      port: 8000
```

2. In `15-gateway/k8s/route.yaml`, replace the first TODO with two rules (leave the canary TODO for later):

```yaml
    - matches:
        - path:
            type: PathPrefix
            value: /api
      backendRefs:
        - name: api
          port: 80
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: web
          port: 8080
```

   The longest matching path wins, so `/api/arrivals` goes straight to the API (skipping nginx) and everything else
   to the web front. The route already names its Gateway (`parentRefs`) and its host name.
3. Apply, check the statuses, and ask by host name (curl's `-H "Host: ..."` stands in for a DNS record):

```bash run
cd /workspace/15-gateway && kubectl apply -f k8s/gateway.yaml && kubectl wait --for=condition=Programmed gateway/busboard -n busboard --timeout=60s && kubectl get gateway busboard -n busboard && kubectl apply -f k8s/route.yaml && sleep 3 && kubectl get httproute board -n busboard -o jsonpath="{range .status.parents[0].conditions[*]}{.type}={.status} {.reason}{'\n'}{end}"
```

```text
gateway.gateway.networking.k8s.io/busboard created
gateway.gateway.networking.k8s.io/busboard condition met
NAME       CLASS     ADDRESS      PROGRAMMED   AGE
busboard   traefik   172.25.0.4   True         0s
httproute.gateway.networking.k8s.io/board created
Accepted=True Accepted
ResolvedRefs=True ResolvedRefs
```

```bash run
curl -s -o /dev/null -w "/ -> %{http_code}\n" -H "Host: board.varunpur.local" 127.0.0.1/; curl -s -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals | head -c 100; echo; curl -s -w " -> %{http_code}\n" -H "Host: other.varunpur.local" 127.0.0.1/
```

```text
/ -> 200
{"city":"Varunpur","updated":"18:24:37","served_by":"api-7b7b9c879c-sxsxp","source":"live","age_s":1
404 page not found
 -> 404
```

Port 80, by name. Another host name gets Traefik's 404: one Gateway can serve many applications, each route claiming
its own names.

Press **Check**.
:::

:::step{type=try title="When a route goes wrong"}
Every route reports, per Gateway it is attached to, two conditions: **Accepted** (the Gateway took the route) and
**ResolvedRefs** (every backend exists). A route with the web Service's name misspelt as `webb`:

```text
Accepted=True Accepted: 
ResolvedRefs=False BackendNotFound: Cannot load HTTPBackendRef busboard/webb: getting service: service "webb" not found
 -> 500
```

The route is accepted, the reference is not resolved, the message names the missing Service, and requests for `/` get
a 500. An Ingress has no such conditions: for the same typo you would search the controller's logs. "Look at the
route's status" is the first step of every Gateway API debugging session.

For comparison, the same idea as an Ingress (Traefik serves both):

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata: {name: board-ingress, namespace: busboard}
spec:
  rules:
    - host: old.varunpur.local
      http:
        paths:
          - {path: /, pathType: Prefix, backend: {service: {name: web, port: {number: 8080}}}}
```

```text
ingress.networking.k8s.io/board-ingress created
Ingress host -> 200
NAME            CLASS     HOSTS                ADDRESS      PORTS   AGE
board-ingress   traefik   old.varunpur.local   172.25.0.4   80      3s
```

It works, and for host and path routing it is shorter. Everything beyond that is annotations. Existing clusters are
full of Ingress objects, and the Kubernetes project's `ingress2gateway` tool converts them to Gateway API objects. New
work goes to the Gateway API.
:::

:::step{type=history title="The end of Ingress NGINX"}
The Ingress API arrived in Kubernetes 1.1 (2015) and became stable only in 1.19 (2020), by which time its limits were
clear. The Gateway API was designed from 2019 by a Kubernetes working group and reached **v1.0 in October 2023**; the
version this cluster runs is 1.7.

Ingress NGINX, the controller that served most Ingress objects, ran on an estimated four in ten internet-facing
clusters. In March 2025 researchers at Wiz disclosed **IngressNightmare** (CVE-2025-1974, scored 9.8 of 10): its
admission webhook could be made to run attacker-supplied configuration, giving anyone who could reach it the
controller's access to every Secret in the cluster. Wiz counted more than 6,500 clusters exposing that webhook to the
internet. The flaw was fixed, but it showed how much a small, overstretched team was carrying. On **11 November 2025**
the Kubernetes project announced that Ingress NGINX would be retired; its last releases came on **19 March 2026**, and
its repository was archived. The Ingress documentation now says plainly that the Ingress API "has been frozen".
Clusters still running it get no security fixes at all.
:::

:::step{type=concept title="A canary with two numbers"}
Chapter 12 named canary releases: send a small share of traffic to a new version, watch it, then grow the share.
With the Gateway API, the split is two numbers on a route's backends:

```yaml
      backendRefs:
        - name: api
          port: 80
          weight: 90
        - name: api-canary
          port: 80
          weight: 10
```

Requests are shared in proportion to the weights: nine in ten to `api`, one in ten to `api-canary`.
`15-gateway/k8s/api-canary.yaml` is a canary Deployment of the API with its own Service: one copy, the same image,
reporting itself as `1.2.0-canary`. Its pods carry the component `api-canary`, not `api`, so the `api` Service does not
pick them up; only the route sends them traffic. Growing the canary is editing the numbers (50/50, then 0/100); a
rollback is setting the canary's weight to 0. No pods restart either way.
:::

:::step{type=task task=canary_split title="Your turn: a 90/10 canary" file="15-gateway/k8s/route.yaml" line="14-15"}
1. Apply the canary and wait for it:

```bash run
cd /workspace/15-gateway && kubectl apply -f k8s/api-canary.yaml && kubectl rollout status deployment/api-canary -n busboard
```

2. In `15-gateway/k8s/route.yaml`, replace the `canary_split` TODO by giving the `/api` rule two weighted
   `backendRefs`: `api` with weight 90 and `api-canary` with weight 10, as in the concept step.
3. Apply, then send 200 requests and count who answered:

```bash run
cd /workspace/15-gateway && kubectl apply -f k8s/route.yaml && sleep 3 && for i in $(seq 200); do curl -s -H "Host: board.varunpur.local" 127.0.0.1/api/arrivals | grep -q 'served_by":"api-canary' && echo canary || echo api; done | sort | uniq -c
```

```text
httproute.gateway.networking.k8s.io/board configured
    180 api
     20 canary
```

Exactly one in ten. Traefik shares requests by weighted round robin, so its counts come out even; other controllers
pick at random, and 200 random picks usually land between 6% and 14%.

Press **Check**. It sends its own 200 requests and accepts a share between 3% and 20%.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
A route shows `Accepted=True` and `ResolvedRefs=False`. Where is the problem?
:::
- [ ] The Gateway refused the route
- [x] A backend the route names does not exist (or is not allowed), and the condition's message says which
- [ ] The host name has no DNS record
:::explain
Accepted is about the Gateway taking the route; ResolvedRefs is about the route's backends. Read the message: it names
the missing Service.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
Why does a new cluster in 2026 use the Gateway API rather than Ingress with Ingress NGINX?
:::
- [ ] Ingress objects no longer work in Kubernetes 1.37
- [x] Ingress NGINX is retired and gets no security fixes, the Ingress API is frozen, and the Gateway API types the features Ingress needed annotations for
- [ ] The Gateway API is faster
:::explain
Ingress still works (as the comparison showed), but it will not grow, and its most used controller is unmaintained
since March 2026. The Gateway API is where routing in Kubernetes is going.
:::
:::

:::step{type=recap}
You can now:

- explain GatewayClass, Gateway and HTTPRoute, and who owns each;
- give an application a Gateway (with a listener on the controller's real port) and an HTTPRoute by host and path;
- read a route's `Accepted` and `ResolvedRefs` conditions to find what is wrong;
- compare an Ingress with the Gateway API, and know why Ingress NGINX was retired (IngressNightmare, March 2026);
- split traffic for a canary with weighted `backendRefs`, and measure the split;
- explain how a `LoadBalancer` Service gets an address on a cloud and on k3s (ServiceLB).

Next, chapter 16: who may do what. ServiceAccounts, Roles and RoleBindings, a deployment robot that can patch but not
read secrets, and pods that no longer carry an API token they never use.
:::
