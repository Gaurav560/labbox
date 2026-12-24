#!/usr/bin/env bash
# How many requests does a restart of the API lose (chapter 12)? A small pod asks the api Service five times a second,
# 150 times in all, while this script restarts the API. You see every request that got no good answer, and the sum.
#
#   bash measure.sh
set -euo pipefail
NS=busboard

kubectl delete pod poller -n $NS --ignore-not-found --grace-period=1 >/dev/null
kubectl run poller -n $NS --image=busybox:1.37 --restart=Never -- sh -c '
  start=$(date +%s); failed=0
  for i in $(seq 150); do
    if ! wget -q -O /dev/null -T 2 http://api/health/ready 2>/tmp/why; then
      failed=$((failed + 1)); echo "second $(($(date +%s) - start)): $(cat /tmp/why)"
    fi
    if [ $((i % 50)) = 0 ]; then echo "$i requests, $failed failed"; fi
    sleep 0.2
  done' >/dev/null
kubectl wait --for=condition=Ready pod/poller -n $NS --timeout=60s >/dev/null
echo "Asking the API five times a second, and restarting it now:"
kubectl rollout restart deployment/api -n $NS
kubectl rollout status deployment/api -n $NS --timeout=180s
echo "What the asking pod saw:"
kubectl logs -f poller -n $NS
kubectl delete pod poller -n $NS >/dev/null
