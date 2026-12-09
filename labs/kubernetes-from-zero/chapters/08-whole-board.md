:::step{type=story title="Five parts, one board"}
Busboard has been growing on this cluster one part at a time: the API (chapter 3), Redis (4 and 6), the feed (5),
Postgres and its schema (7). Every part answers by name, and the API already serves live arrivals. One part is missing:
the web front, the nginx that serves the board page to the screens at the bus stops and passes `/api` on to the API.

With it, Busboard runs whole on Kubernetes, and you can open it in the Preview tab, the way a passenger at Railway
Station would see it.

:::mission
Map everything Compose did onto what Kubernetes does, add the web front with a port for the Preview tab, watch the
board freeze when the feed stops, and move nginx's config out of its image into a ConfigMap.
:::
:::

:::step{type=concept title="From compose.yaml to Kubernetes"}
This is what all of it is for: a display at a stop, showing the next buses on each route, minute by minute. Every object in this chapter's table exists so that a screen like this one is never wrong and never dark.

:::photo{src="/lesson-images/kubernetes/arrivals-display.webp" alt="An electronic passenger information display at a stop on a pole, showing route numbers, destinations and departure times in amber letters" credit="Unknown author" license="Public domain" source="https://commons.wikimedia.org/wiki/File%3APassenger_information_system_display_at_a_bus_stop_in_%C5%81%C3%B3d%C5%BA%2C_Poland.jpg"}
A passenger information display at a stop in Łódź, Poland: the job Busboard does for Varunpur.
:::

Every line of the Docker course's `compose.yaml` has a Kubernetes counterpart by now. The translation:

| In Compose | In Kubernetes | Chapter |
|---|---|---|
| a service (`api:`) | a Deployment (or a StatefulSet for a database) | 3, 7 |
| `image:`, `command:`, `environment:` | the pod template's container: `image`, `args`, `env` | 0, 5 |
| `deploy.replicas: 2` | `replicas: 2` | 3 |
| `restart: unless-stopped` | built in: the ReplicaSet and the kubelet never stop restarting | 0, 3 |
| the service name on the network | a Service and its DNS name | 4 |
| `ports: ["8080:8080"]` | a NodePort (or a LoadBalancer, or the Gateway of chapter 15) | 4, 8 |
| `env_file:`, settings | a ConfigMap | 5 |
| `secrets:` | a Secret, mounted as a file | 5 |
| `volumes:` (named) | a PersistentVolumeClaim | 6 |
| `migrate` with `service_completed_successfully` | a Job | 7 |
| `depends_on:` | nothing: each program copes, and probes report readiness | 3, 9 |
| `healthcheck:` | probes | 9 |
| `mem_limit:`, `cpus:` | `resources` requests and limits | 11 |
| `read_only:`, `cap_drop:`, `user:` | `securityContext` | 17 |
| `logging:` | the node's log handling, read with `kubectl logs` | 20 |

The left column fit in one file of about 150 lines. The right column is more objects and more lines, and that is the
honest price: each object does one job well, can be changed on its own, and is watched by a controller for ever.
Chapters 21 and 22 show how teams keep that many files under control.
:::

:::step{type=predict title="Guess first" file="08-whole-board/k8s/web.yaml" line="1-30"}
:::question
The web front's image has nginx's config inside it, with `proxy_pass http://api;`. Inside the cluster, where does
nginx send `/api/arrivals`?
:::
- [ ] To a container named api, as in Compose
- [x] To the Service api (by its DNS name in the namespace busboard), which spreads it over the API's pods
- [ ] Nowhere: nginx needs the API's pod address
:::explain
The name `api` resolves through the pod's DNS search list to `api.busboard.svc.cluster.local`, the Service from
chapter 4. The same config worked in Compose for the same reason: a name, not an address.
:::
:::

:::step{type=task task=whole_board title="Your turn: the board, whole" file="08-whole-board/k8s/web.yaml" line="30-31"}
`08-whole-board/k8s/web.yaml` holds the web Deployment (one copy of `busboard-web:1.1.0`, which the build in chapter
0 made). It has no Services yet.

1. Replace the `whole_board` TODO at the end of the file with two Services, each starting with a `---` line:
   - `web`: Busboard's two labels (component `web`) on the Service and as its selector, one port named `http`,
     `port: 8080`, `targetPort: 8080`;
   - `web-preview`: the same, with `type: NodePort` and `nodePort: 30080`. LabBox's Preview tab for this course looks
     at port 30080 of your machine.
2. Apply it and look at everything in the namespace:

```bash run
cd /workspace/08-whole-board && kubectl apply -f k8s/web.yaml && sleep 2 && kubectl get deploy,svc -n busboard
```

```text
deployment.apps/web unchanged
service/web created
service/web-preview created
NAME                    READY   UP-TO-DATE   AVAILABLE   AGE
deployment.apps/api     2/2     2            2           20m
deployment.apps/cache   1/1     1            1           17m
deployment.apps/feed    1/1     1            1           13m
deployment.apps/web     1/1     1            1           3s

NAME                  TYPE        CLUSTER-IP       EXTERNAL-IP   PORT(S)          AGE
service/api           ClusterIP   10.253.254.127   <none>        80/TCP           17m
service/api-preview   NodePort    10.253.14.210    <none>        80:30081/TCP     17m
service/cache         ClusterIP   10.253.213.181   <none>        6379/TCP         17m
service/db            ClusterIP   None             <none>        5432/TCP         3m59s
service/web           ClusterIP   10.253.195.134   <none>        8080/TCP         2s
service/web-preview   NodePort    10.253.69.23     <none>        8080:30080/TCP   2s
```

(Your first apply says `deployment.apps/web created`; this page's had made the Deployment a moment before.)

3. Ask for the board through nginx, then open the **Preview** tab:

```bash run
curl -s -o /dev/null -w "/ -> %{http_code}\n" 127.0.0.1:30080/; curl -s 127.0.0.1:30080/api/arrivals | head -c 150; echo
```

```text
/ -> 200
{"city":"Varunpur","updated":"17:23:07","served_by":"api-96bbb87d7-pnnkn","source":"live","age_s":0.1,"routes":[{"route":"1","name":"Railway Station t
```

The amber board, six routes, and under them a line such as `live, 0.3 s old, by api-96bbb87d7-pnnkn`: the page asks
every 3 seconds, and the API pod that answered changes from time to time, because the Service spreads requests over
both. A screen at a bus stop, a passenger's phone and the Preview tab all see the same thing.

Press **Check**.
:::

:::step{type=try title="Where everything runs"}
The whole of Busboard, as pods:

```bash run
kubectl get pods -n busboard -o wide | cut -c1-75
```

```text
NAME                     READY   STATUS      RESTARTS   AGE     IP         
api-96bbb87d7-nfzs8      1/1     Running     0          11m     10.252.0.51
api-96bbb87d7-pnnkn      1/1     Running     0          11m     10.252.0.52
cache-6bb74ffc5d-xbpzz   1/1     Running     0          6m17s   10.252.0.66
db-0                     1/1     Running     0          63s     10.252.0.74
feed-59cc49546-rv84r     1/1     Running     0          12m     10.252.0.47
migrate-4dl2v            0/1     Completed   0          2m57s   10.252.0.72
web-b8cfcf67b-rgbqj      1/1     Running     0          10s     10.252.0.75
```

Follow one request from a bus stop's screen, by name:

1. The screen's browser asks `http://<node>:30080/api/arrivals`. kube-proxy's rules turn the node port into the
   `web` pod's address, port 8080.
2. nginx matches `location /api/` and asks `http://api`, which DNS resolves to the Service `api`.
3. kube-proxy's rules pick one of the two API pods.
4. The API asks Redis at `cache:6379` (the Service `cache`) for `board:arrivals`, which the feed wrote there.
5. The answer travels back the same way, rewritten at each hop.

Nothing in that chain names a pod or an address. Any pod in it can be replaced while you read this, and the next
request takes the new one.
:::

:::step{type=predict title="Guess first"}
:::question
You scale the feed to zero copies. The board keeps asking the API every 3 seconds. What does a passenger see?
:::
- [ ] An error page at once
- [ ] Nothing changes: the API makes its own arrivals
- [x] The last arrivals, getting older, and after 10 seconds the board says the arrivals are frozen
:::explain
The API serves what is in Redis. The feed stopped refreshing it, so the data's age grows, and the page turns red after
10 seconds. Each bus's own position key expires after 90 seconds.
:::
:::

:::step{type=try title="The feed stops"}
Scale the feed to zero, and sample the board's data and Redis over 95 seconds:

```bash run
kubectl scale deployment/feed -n busboard --replicas=0; for t in 15 60 95; do sleep $(( t - ${last:-0} )); last=$t; echo "after ${t}s: age_s=$(curl -s 127.0.0.1:30080/api/arrivals | jq .age_s), keys=$(kubectl exec -n busboard deploy/cache -- redis-cli dbsize)"; done
```

```text
deployment.apps/feed scaled
after 15s: age_s=16.5, keys=42
after 60s: age_s=61.6, keys=42
after 95s: age_s=96.7, keys=2
```

While this runs, look at the Preview tab: after ten seconds the status line turns red, "arrivals frozen (live, 16.5 s
old): is the feed running?". The board itself still shows times: the API serves the last arrivals it has, and says how
old they are, which is the honest thing to do. After 90 seconds the 40 buses' position keys expire (they were written
with a time to live), and only `board:arrivals` and chapter 6's notice remain.

Bring the feed back:

```bash run
kubectl scale deployment/feed -n busboard --replicas=1; kubectl rollout status deployment/feed -n busboard >/dev/null; sleep 3; echo "feed back: age_s=$(curl -s 127.0.0.1:30080/api/arrivals | jq .age_s), keys=$(kubectl exec -n busboard deploy/cache -- redis-cli dbsize)"
```

```text
deployment.apps/feed scaled
feed back: age_s=0.9, keys=42
```

Fresh within a second. Scaling to zero is a normal tool, not a failure: it is how you stop a worker during a
maintenance without deleting anything.
:::

:::step{type=concept title="Config that should change without a new image"}
nginx's config is baked into `busboard-web:1.1.0`. Adding one line to it means building and shipping a new image,
though no code changed: exactly what chapter 5 moved the API's settings away from. A whole config file belongs in a
ConfigMap made **from the file**, mounted where nginx reads it:

```bash
kubectl create configmap web-config -n busboard --from-file=default.conf
```

```yaml
          volumeMounts:
            - name: config
              mountPath: /etc/nginx/conf.d     # the ConfigMap's files replace the folder's contents
      volumes:
        - name: config
          configMap:
            name: web-config
```

Two facts to remember from chapter 5 and from nginx itself:

- The mounted file follows a change of the ConfigMap after about a minute, but **nginx reads its config only at
  start** (or on a reload signal). So after changing the ConfigMap, restart the Deployment: `kubectl rollout restart
  deployment/web -n busboard`.
- `kubectl create configmap` makes it once. To update it from the changed file, the usual idiom is
  `kubectl create configmap web-config -n busboard --from-file=default.conf --dry-run=client -o yaml | kubectl apply -f -`:
  build the object without sending it, then apply it.

The change itself: Busboard wants `/healthz`, a path that answers `ok` with no work, for health checks and load
balancers (chapter 15's Gateway uses one). Notice what the board answers on that path today:

```bash run
curl -s -o /dev/null -w "/healthz before -> %{http_code}\n" 127.0.0.1:30080/healthz
```

```text
/healthz before -> 200
```

200, for a path nobody wrote. The config's last rule, `try_files $uri /index.html`, answers **any** unknown path with
the board page, which single-page sites do on purpose. A health check pointed at `/healthz` today would pass even if
the path did not exist, and would keep passing if nginx could serve nothing but that fallback. A health check must hit
a path that answers on purpose, which the task adds.
:::

:::step{type=task task=web_config title="Your turn: nginx's config from a ConfigMap" file="08-whole-board/default.conf" line="12"}
1. In `08-whole-board/default.conf` (a copy of the image's config), replace the TODO with an exact-match location:

```nginx
    location = /healthz {
        default_type text/plain;
        return 200 "ok\n";
    }
```

2. In `08-whole-board/k8s/web.yaml`, replace the two `web_config` TODOs with the `volumeMounts` and `volumes` shown in
   the concept step.
3. Make the ConfigMap, apply, and ask:

```bash run
cd /workspace/08-whole-board && kubectl create configmap web-config -n busboard --from-file=default.conf && kubectl apply -f k8s/web.yaml && kubectl rollout status deployment/web -n busboard >/dev/null; sleep 2; curl -s -w "/healthz -> %{http_code}\n" 127.0.0.1:30080/healthz; kubectl exec -n busboard deploy/web -- ls /etc/nginx/conf.d/
```

```text
configmap/web-config created
deployment.apps/web configured
service/web unchanged
service/web-preview unchanged
ok
/healthz -> 200
default.conf
```

Why `sleep 2`? When this page was written, a request in the very first second after the rollout got no answer at all:
the new nginx pod was reported ready the moment its process started, the old pod was removed, and for a moment nothing
was listening. One copy, no probes: chapter 9 is next for a reason.

The usual slips:

- **`/healthz` still returns the board page**: web did not restart after the ConfigMap was made (apply only restarts
  pods when the Deployment changed), or the mount is not at `/etc/nginx/conf.d`. `kubectl rollout restart
  deployment/web -n busboard`.
- **`CrashLoopBackOff` with `nginx: [emerg] ...` in the log**: a typo in `default.conf`, maybe a missing `;`. Fix the
  file, update the ConfigMap with the `--dry-run=client -o yaml | kubectl apply -f -` idiom, restart.
- **`configmaps "web-config" already exists`**: use the same idiom to update it.

Press **Check**.
:::

:::step{type=history title="Compose files on Kubernetes"}
Moving from Compose to Kubernetes is so common that tools were built to do it for you. **Kompose**, started in 2016
by the startup Skippbox (later bought by Bitnami) and now a Kubernetes project, reads a `compose.yaml` and writes
Deployments, Services and claims. Docker itself shipped "Compose on Kubernetes" in 2018, which ran Compose files
directly on a cluster through a custom controller, and dropped it after a couple of years.

Neither replaced writing the manifests yourself, for the reasons this chapter's table shows: `depends_on` has no
translation, a Compose `volume` says nothing about storage classes, a Compose service does not say whether it is
cattle or a pet, and a secret file on a laptop is not a Secret in a cluster. The translations are a fine first draft,
read and corrected by someone who knows what each object does, which you now do.
:::

:::step{type=predict title="Quick check (1 of 2)"}
:::question
Which Compose feature has no direct counterpart in Kubernetes?
:::
- [ ] ports
- [x] depends_on
- [ ] secrets
:::explain
Ports become Services, secrets become Secrets. There is no start order between pods: each program must cope with its
dependencies, and readiness probes (chapter 9) report when a pod can serve.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You change nginx's config in the ConfigMap web-config. What else must happen before nginx uses it?
:::
- [ ] Nothing: Kubernetes reloads nginx
- [ ] Build a new busboard-web image
- [x] Restart the web pods (kubectl rollout restart), because nginx reads its config only at start
:::explain
The mounted file changes after about a minute, but nginx does not watch it. New pods read the new file at start.
:::
:::

:::step{type=recap}
You can now:

- translate a Compose file into Kubernetes objects, and say which Compose features have no translation;
- run a complete application of five parts on Kubernetes, wired by Service names;
- open a NodePort for the Preview tab, and follow one request through every hop;
- scale a worker to zero and back, and read what a stale board looks like;
- move a whole config file into a ConfigMap, mount it, and restart the program that reads it;
- avoid health checks on paths that a catch-all rule answers.

Next, chapter 9: probes. You will teach Kubernetes to ask each part whether it is ready and alive, break the database
on purpose, and make sure the API waits instead of crashing in a loop.
:::
