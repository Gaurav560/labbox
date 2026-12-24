#!/usr/bin/env bash
# Busboard as a chapter starts with it: its images, and every object the chapters before made.
#
#   bash /lab/setup/busboard.sh 11      delete Busboard and build it again, as chapter 11 starts with it
#
# The page runs this by itself (with --if-missing) when you open a chapter on a machine that has no Busboard: a new
# machine, or one that was reset. A Busboard that is there already is left alone, whatever chapter it is from. Only the
# cluster and the images change: your files in /workspace stay as they are.
#
# busboard/ holds the finished manifests this needs, in one folder per chapter.
set -Eeuo pipefail
[ "$(id -u)" != 0 ] || export HOME=/root      # HOME is the learner's, also for root: leave no files of root's in there

usage() { echo "Which chapter? A number from 0 to 24, for example: bash /lab/setup/busboard.sh 11" >&2; exit 2; }
case "${1:-}" in ''|*[!0-9]*) usage ;; esac
N=$((10#$1)); MODE=${2:-}
[ "$N" -le 24 ] || usage
DONE=$((N - 1))                                  # build what the chapters 0 to DONE made
HERE=$(cd "$(dirname "$0")" && pwd); M=$HERE/busboard; WORK=/workspace

STEP="the start"
say() { STEP=$*; printf '%4d s  %s\n' "$SECONDS" "$*"; }
trap 'echo "Building Busboard stopped at this step: $STEP. Run it once more: bash /lab/setup/busboard.sh $N" >&2' ERR

upto() { [ "$DONE" -ge "$1" ]; }                 # is chapter $1 one of the chapters before this one?
k() { kubectl "$@" >/dev/null; }                 # kubectl without its "created" lines; errors still show
pick() { # the newest version of a file that the chapters before this one wrote
  local f c found=
  for f in "$M"/[0-9][0-9]-*/"$1"; do
    c=$(basename "$(dirname "$f")")
    if [ -f "$f" ] && [ "$((10#${c%%-*}))" -le "$DONE" ]; then found=$f; fi
  done
  [ -n "$found" ] || { echo "no $1 for chapter $N in $M" >&2; return 1; }
  echo "$found"
}
from() { kubectl create "$@" --dry-run=client -o yaml | kubectl apply -f - >/dev/null; }  # a Secret or ConfigMap from files
note() { from configmap busboard-setup -n kube-system --from-literal=chapter="$N" --from-literal=state="$1"; }
noted() { kubectl get configmap busboard-setup -n kube-system -o jsonpath="{.data.$1}" 2>/dev/null || true; }
running() { [ -n "$(kubectl get deployments,statefulsets,pods -n busboard -o name 2>/dev/null)" ]; }
first_pod() { kubectl get pod api-solo -n default >/dev/null 2>&1; }

# ---------- take Busboard away ----------
wipe() { # everything but the images
  say "Removing the Busboard that is there"
  # Every BusRoute carries a mark (a finalizer) that only its operator takes off: without it the namespace would never go.
  k delete deployment busroute-operator -n busboard --ignore-not-found
  local r
  for r in $(kubectl get busroutes -n busboard -o name 2>/dev/null || true); do
    k patch "$r" -n busboard --type merge -p '{"metadata":{"finalizers":null}}'
  done
  k delete namespace busboard monitoring --ignore-not-found --wait=false
  kubectl delete pods --all -n busboard --grace-period=1 --wait=false >/dev/null 2>&1 || true
  for r in busboard monitoring; do
    if kubectl get namespace "$r" >/dev/null 2>&1; then k wait --for=delete "namespace/$r" --timeout=240s; fi
  done
  k delete validatingadmissionpolicybinding,validatingadmissionpolicy busboard-guardrails --ignore-not-found
  k delete crd busroutes.busboard.io --ignore-not-found
  k delete clusterrolebinding,clusterrole busroute-operator-discovery prometheus-discovery --ignore-not-found
  k delete priorityclass busboard-critical --ignore-not-found
  k delete storageclass busboard-retain --ignore-not-found
  kubectl get pv -o jsonpath='{range .items[?(@.spec.persistentVolumeReclaimPolicy=="Retain")]}{.metadata.name}{"\n"}{end}' \
    | xargs -r kubectl delete pv --wait=false >/dev/null
  k delete pod api-solo -n default --ignore-not-found --grace-period=1
  k delete configmap busboard-setup -n kube-system --ignore-not-found
}

# ---------- build it ----------
image() { # name:tag, folder, docker build arguments...
  local ref=$1 dir=$2; shift 2
  if docker image inspect "$ref" >/dev/null 2>&1; then return; fi
  for _ in $(seq 30); do if [ -d "$dir" ]; then break; fi; sleep 1; done
  docker build -q -t "$ref" "$@" "$dir" >/dev/null
}
images() { # Busboard's own images, side by side
  local b=$WORK/busboard p pids=()
  if upto 20; then image busboard-api:1.3.0 "$WORK/20-observability/api-1.3.0" --build-arg VERSION=1.3.0 & pids+=($!)
  elif upto 12; then image busboard-api:1.2.0 "$WORK/12-rolling-updates/api-1.2.0" --build-arg VERSION=1.2.0 & pids+=($!)
  else image busboard-api:1.1.0 "$b/api" --build-arg VERSION=1.1.0 & pids+=($!); fi
  image busboard-feed:2.2 "$b/feed" --secret "id=feed_token,src=$b/secrets/feed_token.txt" & pids+=($!)
  image busboard-web:1.1.0 "$b/web" & pids+=($!)
  if upto 23; then image busroute-operator:1.0.0 "$WORK/23-operator/operator" & pids+=($!); fi
  for p in "${pids[@]}"; do wait "$p"; done
}
completed() { k wait --for=condition=Complete "job/$1" -n busboard --timeout=300s; }

build() {
  local images_pid traefik_pid=""
  say "Building Busboard's images (the longest part on a new machine)"
  images & images_pid=$!
  if upto 15; then sh "$HERE/traefik.sh" >/dev/null & traefik_pid=$!; fi

  if [ "$DONE" -eq 0 ]; then                     # chapter 1 starts with chapter 0's pod, in the namespace default
    wait "$images_pid"
    say "The pod api-solo"
    k apply -n default -f "$(pick api-pod.yaml)"
    k wait --for=condition=Ready pod/api-solo -n default --timeout=120s
    return
  fi

  say "The namespace, settings, secrets and claims"
  k apply -f "$(pick namespace.yaml)"
  if upto 6; then k apply -f "$(pick storageclass.yaml)" -f "$(pick cache-data.yaml)"; fi
  if upto 11; then k apply -f "$(pick limits.yaml)"; fi
  if upto 14; then k apply -f "$(pick backups-pvc.yaml)"; fi
  if upto 16; then
    k apply -f "$(pick deployer.yaml)" -f "$(pick dispatcher.yaml)"
    k wait --for=create serviceaccount/default -n busboard --timeout=60s
    k patch serviceaccount default -n busboard -p '{"automountServiceAccountToken": false}'
  fi
  if upto 17; then k apply -f "$(pick guardrails.yaml)"; fi
  if upto 18; then k apply -f "$M/18-network-policy/policies/"; fi
  if upto 19; then k apply -f "$(pick priority.yaml)" -f "$(pick pdb.yaml)"; fi
  if upto 20; then k apply -f "$(pick api-policy.yaml)"; fi
  if upto 4; then k apply -f "$(pick api-preview.yaml)"; fi
  if upto 5; then from secret generic feed-token -n busboard --from-file=feed_token="$WORK/busboard/secrets/feed_token.txt"; fi
  if upto 7; then
    from secret generic db-credentials -n busboard --from-literal=password=busboard --from-literal=pgpass='*:*:*:postgres:busboard'
    from configmap migrations -n busboard --from-file="$WORK/busboard/migrations"
  fi
  if ! upto 22; then                             # from chapter 22 on, the Helm chart makes all of these
    if upto 4; then k apply -f "$(pick api-service.yaml)"; fi
    if upto 5; then k apply -f "$(pick config.yaml)"; fi
    if upto 8; then from configmap web-config -n busboard --from-file=default.conf="$(pick default.conf)"; fi
  fi
  if upto 20; then
    k apply -f "$(pick monitoring.yaml)"
    from configmap prometheus-config -n monitoring --from-file="$M/20-observability/prometheus/"
  fi

  if upto 21; then
    wait "$images_pid"
    say "The API, the feed, the web front, Redis and Postgres"
    if upto 22; then helm upgrade --install busboard "$M/22-helm/charts/busboard" -n busboard --wait --timeout 6m >/dev/null
    else k apply -k "$M/21-kustomize/overlays/prod"; fi
  else
    # Redis and Postgres come from Docker Hub: they can start while Busboard's own images are still being built.
    if upto 4; then k apply -f "$(pick cache.yaml)"; fi
    if upto 7; then k apply -f "$(pick db.yaml)"; fi
    wait "$images_pid"
    say "Busboard's pods"
    if upto 3; then k apply -f "$(pick api.yaml)"; else k apply -f "$(pick api-pod.yaml)"; fi
    if upto 2 && ! upto 5; then k apply -f "$(pick feed-proto.yaml)" -f "$(pick seed-once.yaml)"; fi
    if upto 5; then k apply -f "$(pick feed.yaml)"; fi
    if upto 8; then k apply -f "$(pick web.yaml)"; fi
  fi

  if upto 7; then
    say "Postgres and its migrations"
    k rollout status statefulset/db -n busboard --timeout=300s
    k apply -f "$(pick migrate.yaml)"; completed migrate
  fi
  if upto 13; then k apply -f "$(pick hpa.yaml)"; fi
  if upto 14; then
    say "A backup, and the restore drill"
    k apply -f "$(pick db-backup.yaml)"
    k create job backup-now -n busboard --from=cronjob/db-backup; completed backup-now
    k apply -f "$(pick restore.yaml)"; completed restore
  fi
  if upto 15; then
    say "Traefik, the Gateway and its route"
    if ! upto 20; then k apply -f "$(pick api-canary.yaml)"; fi
    wait "$traefik_pid"
    k apply -f "$(pick gateway.yaml)" -f "$(pick route.yaml)"
    k wait --for=condition=Programmed gateway/busboard -n busboard --timeout=120s
  fi
  if upto 23; then
    say "The kind BusRoute and its operator"
    k apply -f "$(pick crd.yaml)"
    k wait --for=condition=Established crd/busroutes.busboard.io --timeout=60s
    k apply -f "$(pick routes.yaml)" -f "$(pick operator.yaml)"
    k wait --for=jsonpath='{.status.phase}'=Synced busroutes --all -n busboard --timeout=180s
  fi

  say "Waiting until every pod is ready"
  local o
  for o in $(kubectl get deployments,statefulsets -n busboard -o name); do k rollout status "$o" -n busboard --timeout=300s; done
  if ! upto 5; then
    if ! upto 3; then k wait --for=condition=Ready pod/api-solo -n busboard --timeout=180s; fi
    if upto 2; then k wait --for=condition=Ready pod/feed-proto -n busboard --timeout=180s; completed seed-once; fi
  fi
  if upto 20; then k rollout status deployment/prometheus -n monitoring --timeout=300s; fi
}

# ---------- now ----------
exec 9<"$0"                                      # one at a time: the page's own run and one by hand would collide
if ! flock -n 9; then
  echo "This machine is already building Busboard. Waiting for that..."
  flock 9
  if [ "$(noted chapter) $(noted state)" = "$N ready" ]; then echo "Busboard is ready, as chapter $N starts with it."; exit 0; fi
fi

if [ "$MODE" = --if-missing ]; then
  if [ "$(noted state)" = building ]; then wipe  # an earlier run was cut off half way
  elif [ "$N" -eq 0 ] || running; then exit 0
  elif [ "$N" -eq 1 ] && first_pod; then exit 0; fi
else
  wipe
fi
if [ "$N" -eq 0 ]; then echo "The cluster is empty again, as chapter 0 starts with it."; exit 0; fi

note building
build
note ready
exec 9<&-
if [ "$MODE" != --if-missing ]; then             # by hand: also what the chapter's own setup plants
  own=$(ls "$HERE/$(printf '%02d' "$N")"-*.sh 2>/dev/null || true)
  if [ -n "$own" ]; then STEP="chapter $N's own setup"; sh "$own"; fi
fi
echo "Busboard is ready, as chapter $N starts with it ($SECONDS s). Look at it with: kubectl get pods -n busboard"
