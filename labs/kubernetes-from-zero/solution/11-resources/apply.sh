#!/usr/bin/env bash
# Chapter 11's solution: resources on every Busboard container, the namespace's defaults and quota, and the hog
# resized in place to 256 MiB.
set -euo pipefail
kubectl apply -f k8s/limits.yaml
kubectl apply -f k8s/
for d in api cache feed web; do kubectl rollout status deployment/$d -n busboard --timeout=180s; done
kubectl rollout status statefulset/db -n busboard --timeout=180s
for _ in $(seq 60); do
  [ "$(kubectl get pod hog -n ch11 -o jsonpath='{.status.containerStatuses[0].lastState.terminated.reason}')" = OOMKilled ] && break
  sleep 1
done
kubectl patch pod hog -n ch11 --subresource resize \
  --patch '{"spec":{"containers":[{"name":"hog","resources":{"requests":{"memory":"256Mi"},"limits":{"memory":"256Mi"}}}]}}'
