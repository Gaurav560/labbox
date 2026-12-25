:::step{type=story title="Five parts, one board"}
Busboard has been growing on this cluster one part at a time: the API (chapter 3), Redis (4 and 6), the feed (5),
Postgres and its schema (7). Every part answers by name, and the API already serves live arrivals. One part is missing:
the web front, the nginx that serves the board page to the screens at the bus stops and passes `/api` on to the API.

With it, Busboard runs whole on Kubernetes, and you can open it in the Preview tab, the way a passenger at Railway
Station would see it.

:::tip
**This chapter starts** with the API, the feed, Redis and Postgres (its schema loaded) in the namespace `busboard`, as chapter 7
left them. Did you skip chapters, or is this a new machine? Then the page adds what is missing, in a minute or two. Is a task of
chapter 7 still open? Then put the cluster to this start yourself: `bash /lab/setup/busboard.sh 8`. Your files in `/workspace` stay.
:::

:::mission
Map everything Compose did onto what Kubernetes does, add the web front with a port for the Preview tab, watch the
board freeze when the feed stops, and move nginx's config out of its image into a ConfigMap.
:::
:::

:::step{type=concept title="From compose.yaml to Kubernetes"}
This is what all of it is for: a display at a stop, showing the next buses on each route, minute by minute. Every object
in this chapter's table exists so that a screen like this one is never wrong and never dark.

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

:::step{type=predict title="Guess first"}
:::question
The web front's image has nginx's config inside it, with `proxy_pass http://api;`. Inside the cluster, where does
nginx send `/api/arrivals`?
:::
- [x] To the Service `api`, which passes it to one of the API's pods
- [ ] To a container named `api` on the same node, as in Compose
- [ ] Nowhere, because nginx would need the address of an API pod
:::explain
The name `api` resolves through the pod's DNS search list to `api.busboard.svc.cluster.local`, the Service from
chapter 4. The same config worked in Compose for the same reason: a name, not an address.
:::
:::

:::step{type=task task=whole_board title="Your turn: the board, whole" file="08-whole-board/k8s/web.yaml" line="30-31"}
`08-whole-board/k8s/web.yaml` holds the web Deployment (one copy of `busboard-web:1.1.0`, which the build in chapter
0 made). It has no Services yet.

1. Replace the `whole_board` TODO at the end of the file with two Services for the web front's pods, each starting with a
   `---` line. nginx listens on port 8080, and both Services take that port too (name it `http`):
   - `web`, for callers inside the cluster;
   - `web-preview`, which also opens port **30080** on the node: the Preview tab of this course looks at that port of your
     machine.

   Under their `metadata`, both Services carry Busboard's two labels, like everything else, with the component `web`. You wrote
   such a pair for the API in chapter 4.
2. Apply it and look at everything in the namespace:

```bash run
cd /workspace/08-whole-board && kubectl apply -f k8s/web.yaml && kubectl rollout status deployment/web -n busboard --timeout=60s && kubectl get deploy,svc -n busboard
```

```text
deployment.apps/web created
service/web created
service/web-preview created
Waiting for deployment "web" rollout to finish: 0 of 1 updated replicas are available...
deployment "web" successfully rolled out
NAME                    READY   UP-TO-DATE   AVAILABLE   AGE
deployment.apps/api     2/2     2            2           51s
deployment.apps/cache   1/1     1            1           52s
deployment.apps/feed    1/1     1            1           51s
deployment.apps/web     1/1     1            1           4s

NAME                  TYPE        CLUSTER-IP       EXTERNAL-IP   PORT(S)          AGE
service/api           ClusterIP   10.253.187.227   <none>        80/TCP           52s
service/api-preview   NodePort    10.253.132.230   <none>        80:30081/TCP     53s
service/cache         ClusterIP   10.253.140.17    <none>        6379/TCP         52s
service/db            ClusterIP   None             <none>        5432/TCP         51s
service/web           ClusterIP   10.253.108.255   <none>        8080/TCP         4s
service/web-preview   NodePort    10.253.243.218   <none>        8080:30080/TCP   4s
```

3. Ask for the board through nginx, then open the **Preview** tab:

```bash run
curl -s -o /dev/null -w "/ -> %{http_code}\n" 127.0.0.1:30080/; curl -s 127.0.0.1:30080/api/arrivals | head -c 150; echo
```

```text
/ -> 200
{"city":"Varunpur","updated":"22:05:59","served_by":"api-6dbd9db7b8-q6ndv","source":"live","age_s":1.8,"routes":[{"route":"1","name":"Railway Station
```

In the Preview tab: the amber board, six routes, and under them a line with the age of the data and the name of the API pod
that answered. The page asks every 3 seconds, and that name changes from time to time, because the Service spreads
requests over both pods. A screen at a bus stop, a passenger's phone and the Preview tab all see the same thing.

The usual slips:

- **The Preview tab stays empty, and `curl` says nothing**: `web-preview` finds no pod. `kubectl get endpointslices -n
  busboard -l kubernetes.io/service-name=web-preview` shows `<unset>` when its selector does not match the labels of the
  web pod.
- **The board is there, and Check says that a Service leads past nginx**: the pair was copied from the API, and a selector still
  says `component: api`. The API has a small board page of its own, so the Preview tab does not show this slip.
- **`provided port is already allocated`**: another Service already has node port 30080.

Press **Check**.
:::

:::step{type=try title="Where everything runs"}
The whole of Busboard, as pods:

```bash run
kubectl get pods -n busboard -o custom-columns=NAME:.metadata.name,STATUS:.status.phase,IP:.status.podIP
```

```text
NAME                    STATUS      IP
api-6dbd9db7b8-f9dhf    Running     10.252.0.192
api-6dbd9db7b8-q6ndv    Running     10.252.0.193
cache-664f9d989-c9qdb   Running     10.252.0.195
db-0                    Running     10.252.0.196
feed-59cc49546-zxtmc    Running     10.252.0.199
migrate-w66bn           Succeeded   10.252.0.197
web-66d597cf6f-c7glb    Running     10.252.0.200
```

Follow one request from a bus stop's screen, by name:

1. The screen's browser asks the node, on port 30080, for `/api/arrivals`. kube-proxy's rules turn the node port into the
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
- [ ] An error page, as soon as the API finds no feed to ask
- [ ] Fresh arrivals as before, because the API works them out itself
- [x] The last arrivals, getting older, and soon a line that they are frozen
:::explain
The API serves what is in Redis. The feed stopped refreshing it, so the data's age grows, and the page turns red after
10 seconds. Each bus's own position key expires after 90 seconds.
:::
:::

:::step{type=try title="The feed stops"}
Scale the feed to zero, and look every 15 seconds at how old the board's data is, and how many keys Redis holds:

```bash run
kubectl scale deployment/feed -n busboard --replicas=0
for i in 1 2 3 4 5 6 7; do sleep 15; echo "after $(( i * 15 )) s: age_s=$(curl -s 127.0.0.1:30080/api/arrivals | jq .age_s), keys=$(kubectl exec -n busboard deploy/cache -- redis-cli dbsize)"; done
```

```text
deployment.apps/feed scaled
after 15 s: age_s=15.7, keys=41
after 30 s: age_s=31.1, keys=41
after 45 s: age_s=46.3, keys=41
after 60 s: age_s=61.5, keys=41
after 75 s: age_s=76.8, keys=41
after 90 s: age_s=92.0, keys=1
after 105 s: age_s=107.2, keys=1
```

While this runs, look at the Preview tab: after ten seconds the status line turns red and says that the arrivals are frozen,
how old they are, and asks whether the feed is running. The board itself still shows times: the API serves the last arrivals
it has, and says how old they are, which is the honest thing to do. After 90 seconds the 40 buses' position keys expire
(they were written with a time to live), and only `board:arrivals` remains, plus chapter 6's notice if you wrote it on this
machine.

Bring the feed back:

```bash run
kubectl scale deployment/feed -n busboard --replicas=1 && kubectl rollout status deployment/feed -n busboard --timeout=60s && sleep 4
echo "feed back: age_s=$(curl -s 127.0.0.1:30080/api/arrivals | jq .age_s), keys=$(kubectl exec -n busboard deploy/cache -- redis-cli dbsize)"
```

```text
deployment.apps/feed scaled
Waiting for deployment "feed" rollout to finish: 0 of 1 updated replicas are available...
deployment "feed" successfully rolled out
feed back: age_s=1.6, keys=41
```

Fresh within a few seconds. Scaling to zero is a normal tool, not a failure: it is how you stop a worker during a
maintenance without deleting anything.
:::

:::step{type=concept title="Config that should change without a new image"}
nginx's config is baked into `busboard-web:1.1.0`. Adding one line to it means building and shipping a new image,
though no code changed: exactly what chapter 5 moved the API's settings away from. A whole config file belongs in a
ConfigMap made **from the file**, mounted where the program reads it.

The library's website does that with its search service. The program reads every file in `/etc/search`, and there is one,
`search.conf`. This command puts the file into a ConfigMap (the key is the file's name):

```bash
kubectl create configmap search-config -n library --from-file=search.conf
```

And this gives it to the container. The ConfigMap's files **replace** whatever the image had in that folder:

```yaml
          volumeMounts:
            - name: settings
              mountPath: /etc/search
              readOnly: true
      volumes:
        - name: settings
          configMap:
            name: search-config
```

Two facts to remember:

- The mounted file follows a change of the ConfigMap after about a minute (chapter 5), but many programs read their config
  **only at the start**. nginx is one of them. So after changing the ConfigMap, restart the pods: `kubectl rollout restart`.
- `kubectl create configmap` makes it once, and refuses the second time. To update it from the changed file, build the
  object without sending it, and hand it to `apply`:

```bash
kubectl create configmap search-config -n library --from-file=search.conf --dry-run=client -o yaml | kubectl apply -f -
```

(The first time, kubectl warns that an annotation is missing, and adds it: `create` had not left the note that `apply`
compares with later. That is harmless.)

The change itself: Busboard wants `/healthz`, a path that answers `ok` with no work, for health checks and load
balancers (chapter 15's Gateway uses one). Notice what the board answers on that path today:

```bash run
curl -s -o /dev/null -w "/healthz before -> %{http_code}\n" 127.0.0.1:30080/healthz
```

```text
/healthz before -> 200
```

200, for a path nobody wrote. The config's last rule, `try_files $uri /index.html`, answers **any** unknown path with
the board page, which single-page sites do on purpose. A health check pointed at `/healthz` today would get its 200, and
learn nothing from it. A health check must ask a path that answers on purpose, which the task adds.

nginx can answer a path by itself, without any file. This is how a site tells search engines to keep out:

```nginx
    location = /robots.txt {
        default_type text/plain;
        return 200 "User-agent: *\nDisallow: /\n";
    }
```

`location =` matches exactly this path and nothing longer, `default_type` says what kind of text it is, and `return` gives
the status and the text (`\n` is a line break).
:::

:::step{type=task task=web_config title="Your turn: nginx's config from a ConfigMap" file="08-whole-board/default.conf" line="12"}
1. In `08-whole-board/default.conf` (a copy of the image's config), replace the TODO with a location for exactly `/healthz`
   that answers 200 with the plain text `ok`.
2. Make a ConfigMap `web-config` in `busboard` from this file.
3. In `08-whole-board/k8s/web.yaml`, replace the two `web_config` TODOs: a volume named `config` from that ConfigMap, and
   its mount in the container at `/etc/nginx/conf.d`, the folder where nginx looks for its config.
4. Apply, and ask:

```bash run
cd /workspace/08-whole-board && kubectl apply -f k8s/web.yaml && kubectl rollout status deployment/web -n busboard --timeout=60s && sleep 2
curl -s -w "/healthz -> %{http_code}\n" 127.0.0.1:30080/healthz
kubectl exec -n busboard deploy/web -- ls /etc/nginx/conf.d/
```

```text
deployment.apps/web configured
service/web unchanged
service/web-preview unchanged
Waiting for deployment "web" rollout to finish: 1 old replicas are pending termination...
Waiting for deployment "web" rollout to finish: 1 old replicas are pending termination...
deployment "web" successfully rolled out
ok
/healthz -> 200
default.conf
```

Why `sleep 2`? When this page was written, a request in the very first second after the rollout got no answer at all. An update
has two gaps where that can happen. The new pod counts as ready the moment its process starts, whether nginx listens or not. And
when the old pod stops, a request may still be on its way to it. Chapter 9 closes the first gap, and chapter 12 measures the second
and closes it, too.

The usual slips:

- **`/healthz` still returns the board page**: the ConfigMap was made before you changed the file, or web did not restart
  after it changed (apply restarts pods only when the Deployment changed), or the mount is not at `/etc/nginx/conf.d`.
  Update the ConfigMap, then `kubectl rollout restart deployment/web -n busboard`.
- **`CrashLoopBackOff` with `nginx: [emerg] ...` in the log**: a typo in `default.conf`, maybe a missing `;`. Fix the
  file, update the ConfigMap, restart.
- **`configmaps "web-config" already exists`**: use the second command of the library's example to update it.
- **The pod waits in `ContainerCreating`** with `configmap "web-config" not found` in its events: step 2 is missing.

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
- [ ] `healthcheck`, which asks a container whether it is well
- [x] `depends_on`, which starts one service after another
- [ ] `mem_limit`, which gives a service a fixed share of memory
:::explain
Health checks become probes (chapter 9), and memory limits become `resources` (chapter 11). There is no start order between
pods: each program must cope when a part it needs is not there yet, and probes report when a pod can serve.
:::
:::

:::step{type=predict title="Quick check (2 of 2)"}
:::question
You change nginx's config in the ConfigMap web-config. What else must happen before nginx uses it?
:::
- [x] The web pods must restart, for example with `kubectl rollout restart`
- [ ] The image must be built again, because it holds nginx's config too
- [ ] Nothing: after about a minute nginx sees the new file and uses it
:::explain
The mounted file does change after about a minute, but nginx reads its config only when it starts, and nobody tells it to
look again. New pods read the new file. The config inside the image no longer matters: the mount covers it.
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
