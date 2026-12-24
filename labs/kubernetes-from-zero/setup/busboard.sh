#!/usr/bin/env bash
# Busboard as a chapter starts with it: its images, and every object the chapters before made.
#
#   bash /lab/setup/busboard.sh 11      delete Busboard and build it again, as chapter 11 starts with it
#
# The page runs this by itself (with --if-missing) when you open a chapter for the first time:
#   nothing of Busboard is there (a new machine, or one that was reset): it builds all of it;
#   you skipped chapters: it adds what those chapters would have made;
#   you come from the chapter before: it changes nothing. (Only if something is missing that is older than that chapter, it adds it.)
#   you go back to an earlier chapter: it changes nothing.
# What you made yourself in the chapters that you opened stays as it is. Only the cluster and the images change, never your files in
# /workspace.
#
# busboard/ holds the finished manifests this needs, in one folder per chapter.
set -Eeuo pipefail
[ "$(id -u)" != 0 ] || export HOME=/root      # HOME is the learner's, also for root: leave no files of root's in there

usage() { echo "Which chapter? A number from 0 to 24, for example: bash /lab/setup/busboard.sh 11" >&2; exit 2; }
case "${1:-}" in ''|*[!0-9]*) usage ;; esac
N=$((10#$1)); MODE=${2:-}
[ "$N" -le 24 ] || usage
DONE=$((N - 1))                                  # build what the chapters 0 to DONE made
HAVE=-1                                          # -1: build everything. Otherwise: the chapters 0 to HAVE were opened, and are the learner's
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
gently() { # where the learner's own objects are, one of them may refuse a change or not get ready: that must not stop the rest
  if [ "$HAVE" -lt 0 ]; then "$@"
  elif ! "$@"; then echo "This did not work, going on without it: ${*:2}" >&2; fi
}
skipped() { [ "$1" -gt "$HAVE" ]; }              # was chapter $1 never opened? (When everything is built, that is every chapter.)
there() { kubectl get "$1" -n "${2:-busboard}" >/dev/null 2>&1; }          # is there an object $1, for example secret/feed-token?
wanted() { skipped "$1" || ! there "$2" "${3:-busboard}"; }                # make object $2 of chapter $1: it was skipped, or $2 is missing
add() { # only those objects of a file (or folder) that are not in the cluster yet
  local said
  if ! said=$(kubectl create --save-config -f "$1" 2>&1 >/dev/null) && grep -v AlreadyExists <<<"$said" >&2; then return 1; fi
}
put() { # the newest version of file $1. If the learner opened its chapter, the objects are the learner's: then only the missing ones are added
  local f c
  f=$(pick "$1"); c=$(basename "$(dirname "$f")")
  if skipped "$((10#${c%%-*}))"; then gently k apply -f "$f"; else gently add "$f"; fi
}
from() { kubectl create "$@" --dry-run=client -o yaml | kubectl apply -f - >/dev/null; }  # a Secret or ConfigMap from files
note() { # what this script knows about the machine, kept in the cluster: its state, the furthest chapter that was opened, the start it built last
  from configmap busboard-setup -n kube-system --from-literal=state="$1" --from-literal=opened="${2:-$N}" --from-literal=built="${3:-$(noted built)}"
}
noted() { kubectl get configmap busboard-setup -n kube-system -o jsonpath="{.data.$1}" 2>/dev/null || true; }
running() { [ -n "$(kubectl get deployments,statefulsets,pods -n busboard -o name 2>/dev/null)" ]; }
first_pod() { kubectl get pod api-solo -n default >/dev/null 2>&1; }
lacking() { # is something missing that the chapters up to $1 made? (tests/common.py has the same list)
  local names chapter name
  names=$(kubectl get deployments,statefulsets,services,secrets,configmaps,persistentvolumeclaims,cronjobs -n busboard -o name)
  if [ "$1" -ge 15 ]; then names+=$'\n'$(kubectl get gateways,httproutes -n busboard -o name 2>/dev/null || true); fi
  while read -r chapter name; do
    if [ "$chapter" -le "$1" ] && ! grep -qxF "$name" <<<"$names"; then return 0; fi
  done <<'LIST'
3 deployment.apps/api
4 service/api
4 deployment.apps/cache
4 service/cache
5 deployment.apps/feed
5 secret/feed-token
6 persistentvolumeclaim/cache-data
7 statefulset.apps/db
7 secret/db-credentials
8 configmap/web-config
8 deployment.apps/web
8 service/web
14 cronjob.batch/db-backup
15 gateway.gateway.networking.k8s.io/busboard
15 httproute.gateway.networking.k8s.io/board
LIST
  return 1
}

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
patience() { # how long to wait: with skipped chapters, all waiting together ends after about four minutes
  if [ "$HAVE" -lt 0 ]; then echo "$1"; elif [ "$SECONDS" -lt 240 ]; then echo $((250 - SECONDS)); else echo 10; fi
}
completed() { gently k wait --for=condition=Complete "job/$1" -n busboard --timeout="$(patience 300)s"; }
released() { [ "$(helm status busboard -n busboard -o json 2>/dev/null | jq -r .info.status)" = deployed ]; }

build() {
  local images_pid traefik_pid="" o
  say "Building Busboard's images (the longest part on a new machine)"
  images & images_pid=$!
  if upto 15 && wanted 15 deployment/traefik kube-system; then sh "$HERE/traefik.sh" >/dev/null & traefik_pid=$!; fi

  if [ "$DONE" -eq 0 ]; then                     # chapter 1 starts with chapter 0's pod, in the namespace default
    wait "$images_pid"
    say "The pod api-solo"
    k apply -n default -f "$(pick api-pod.yaml)"
    k wait --for=condition=Ready pod/api-solo -n default --timeout=120s
    return
  fi

  say "The namespace, settings, secrets and claims"
  put namespace.yaml
  if upto 6; then put storageclass.yaml; put cache-data.yaml; fi
  if upto 11; then put limits.yaml; fi
  if upto 14; then put backups-pvc.yaml; fi
  if upto 16; then
    put deployer.yaml; put dispatcher.yaml
    if skipped 16; then
      k wait --for=create serviceaccount/default -n busboard --timeout=60s
      k patch serviceaccount default -n busboard -p '{"automountServiceAccountToken": false}'
    fi
  fi
  if upto 17; then put guardrails.yaml; fi
  if upto 18; then if skipped 18; then k apply -f "$M/18-network-policy/policies/"; else add "$M/18-network-policy/policies/"; fi; fi
  if upto 19; then put priority.yaml; put pdb.yaml; fi
  if upto 20; then put api-policy.yaml; fi
  if upto 4; then put api-preview.yaml; fi
  if upto 5 && wanted 5 secret/feed-token; then
    from secret generic feed-token -n busboard --from-file=feed_token="$WORK/busboard/secrets/feed_token.txt"
  fi
  if upto 7; then
    if wanted 7 secret/db-credentials; then
      from secret generic db-credentials -n busboard --from-literal=password=busboard --from-literal=pgpass='*:*:*:postgres:busboard'
    fi
    if wanted 7 configmap/migrations; then from configmap migrations -n busboard --from-file="$WORK/busboard/migrations"; fi
  fi
  if ! upto 22; then                             # from chapter 22 on, the Helm chart makes all of these
    if upto 4; then put api-service.yaml; fi
    if upto 5; then put config.yaml; fi
    if upto 8 && wanted 8 configmap/web-config; then from configmap web-config -n busboard --from-file=default.conf="$(pick default.conf)"; fi
  fi
  if upto 20; then
    put monitoring.yaml
    if wanted 20 configmap/prometheus-config monitoring; then
      from configmap prometheus-config -n monitoring --from-file="$M/20-observability/prometheus/"
    fi
  fi

  if upto 21; then
    wait "$images_pid"
    say "The API, the feed, the web front, Redis and Postgres"
    # Chapter 22 takes over what chapter 21 made, so after a jump over both there has to be something to take over.
    if skipped 21 && { [ "$HAVE" -ge 0 ] || ! upto 22; }; then gently k apply -k "$M/21-kustomize/overlays/prod"; fi
    if upto 22 && { skipped 22 || ! released; }; then
      gently helm upgrade --install busboard "$M/22-helm/charts/busboard" -n busboard --take-ownership --force-conflicts --wait --timeout 6m >/dev/null
    fi
  else
    # Redis and Postgres come from Docker Hub: they can start while Busboard's own images are still being built.
    if upto 4; then put cache.yaml; fi
    if upto 7; then put db.yaml; fi
    wait "$images_pid"
    say "Busboard's pods"
    if upto 3; then put api.yaml; else put api-pod.yaml; fi
    if upto 2 && ! upto 5; then put feed-proto.yaml; gently add "$(pick seed-once.yaml)"; fi
    if upto 5; then put feed.yaml; fi
    if upto 8; then put web.yaml; fi
  fi
  if [ "$HAVE" -ge 0 ]; then                     # what the chapters on the way take away again
    if upto 10; then k delete namespace ch10-staging --ignore-not-found --wait=false; fi
    if upto 11; then k delete namespace ch11 --ignore-not-found --wait=false; fi
    if upto 3; then k delete pod api-solo -n busboard --ignore-not-found --grace-period=1; fi
    if upto 5; then k delete pod/feed-proto job/seed-once -n busboard --ignore-not-found --grace-period=1; fi
    if upto 20; then k delete deployment,service api-canary -n busboard --ignore-not-found; fi
  fi

  if upto 7; then
    say "Postgres and its migrations"
    gently k rollout status statefulset/db -n busboard --timeout="$(patience 300)s"
    gently add "$(pick migrate.yaml)"; completed migrate
  fi
  if upto 13; then put hpa.yaml; fi
  if upto 14; then
    say "A backup, and the restore drill"
    put db-backup.yaml
    if ! there job/backup-now; then gently k create job backup-now -n busboard --from=cronjob/db-backup; fi
    completed backup-now
    gently add "$(pick restore.yaml)"; completed restore
  fi
  if upto 15; then
    say "Traefik, the Gateway and its route"
    if ! upto 20; then put api-canary.yaml; fi
    if [ -n "$traefik_pid" ]; then wait "$traefik_pid"; fi
    put gateway.yaml; put route.yaml
    gently k wait --for=condition=Programmed gateway/busboard -n busboard --timeout="$(patience 120)s"
  fi
  if upto 23; then
    say "The kind BusRoute and its operator"
    put crd.yaml
    gently k wait --for=condition=Established crd/busroutes.busboard.io --timeout=60s
    put routes.yaml; put operator.yaml
    gently k wait --for=jsonpath='{.status.phase}'=Synced busroutes --all -n busboard --timeout="$(patience 180)s"
  fi

  say "Waiting until every pod is ready"
  for o in $(kubectl get deployments,statefulsets -n busboard -o name); do
    gently k rollout status "$o" -n busboard --timeout="$(patience 300)s"
  done
  if ! upto 5; then
    if ! upto 3; then gently k wait --for=condition=Ready pod/api-solo -n busboard --timeout="$(patience 180)s"; fi
    if upto 2; then gently k wait --for=condition=Ready pod/feed-proto -n busboard --timeout="$(patience 180)s"; completed seed-once; fi
  fi
  if upto 20; then gently k rollout status deployment/prometheus -n monitoring --timeout="$(patience 300)s"; fi
}

# ---------- now ----------
exec 9<"$0"                                      # one at a time: the page's own run and one by hand would collide
if ! flock -n 9; then
  echo "This machine is already building Busboard. Waiting for that..."
  flock 9
  if [ "$(noted built) $(noted state)" = "$N ready" ]; then echo "Busboard is ready, as chapter $N starts with it."; exit 0; fi
fi

if [ "$MODE" = --if-missing ]; then
  if [ "$(noted state)" = building ]; then wipe  # an earlier run was cut off half way
  elif [ "$N" -eq 0 ]; then exit 0
  elif running || { [ "$N" -eq 1 ] && first_pod; }; then
    opened=$(noted opened); opened=${opened:-$DONE}                  # the furthest chapter that was opened so far
    if [ "$DONE" -gt "$opened" ]; then HAVE=$opened                  # chapters were skipped on the way here
      echo "You come from chapter $HAVE. Adding what the chapters $((HAVE + 1)) to $DONE make; your own objects stay as they are."
    elif [ "$N" -gt "$opened" ] && [ "$N" -ge 5 ] && lacking $((N - 2)); then
      DONE=$((N - 2)); HAVE=$DONE
      echo "Something of the chapters before $DONE is missing. Adding it; your own objects stay as they are."
    else
      if [ "$N" -gt "$opened" ] || [ -z "$(noted opened)" ]; then note ready; fi
      exit 0
    fi
  fi
else
  wipe
fi
if [ "$N" -eq 0 ]; then echo "The cluster is empty again, as chapter 0 starts with it."; exit 0; fi

if [ "$HAVE" -ge 0 ]; then note adding "$opened"; else note building; fi
build
note ready "$N" "$N"
exec 9<&-
if [ "$MODE" != --if-missing ]; then             # by hand: also what the chapter's own setup plants
  own=$(ls "$HERE/$(printf '%02d' "$N")"-*.sh 2>/dev/null || true)
  if [ -n "$own" ]; then STEP="chapter $N's own setup"; sh "$own"; fi
fi
space=" -n busboard"; if [ "$N" -eq 1 ]; then space=""; fi       # chapter 0's pod lives in the namespace default
echo "Busboard is ready, as chapter $N starts with it ($SECONDS s). Look at it with: kubectl get pods$space"
