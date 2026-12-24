#!/usr/bin/env bash
# How many requests does a restart lose (chapter 12)? A small pod asks a Service of Busboard five times a second, 150 times in
# all, while this script restarts the program behind it. You see every request that got no good answer, and the sum.
#
#   bash measure.sh          the API
#   bash measure.sh web      the web front, nginx
set -euo pipefail
NS=busboard
WHAT=${1:-api}
case "$WHAT" in
  api) URL=http://api/health/ready; NAME="the API" ;;
  web) URL=http://web:8080/healthz; NAME="the web front" ;;
  *) echo "Measure what? bash measure.sh, or: bash measure.sh web" >&2; exit 2 ;;
esac

kubectl delete pod poller -n $NS --ignore-not-found --grace-period=1 >/dev/null
kubectl run poller -n $NS --image=busybox:1.37 --restart=Never --env="URL=$URL" -- sh -c '
  start=$(date +%s); failed=0
  for i in $(seq 150); do
    if ! wget -q -O /dev/null -T 2 "$URL" 2>/tmp/why; then
      failed=$((failed + 1)); echo "second $(($(date +%s) - start)): $(cat /tmp/why)"
    fi
    if [ $((i % 50)) = 0 ]; then echo "$i requests, $failed failed"; fi
    sleep 0.2
  done' >/dev/null
kubectl wait --for=condition=Ready pod/poller -n $NS --timeout=60s >/dev/null
echo "Asking $NAME five times a second, and restarting it now:"
kubectl rollout restart "deployment/$WHAT" -n $NS
kubectl rollout status "deployment/$WHAT" -n $NS --timeout=180s
echo "What the asking pod saw:"
kubectl logs -f poller -n $NS
kubectl delete pod poller -n $NS >/dev/null
