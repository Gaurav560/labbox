#!/usr/bin/env bash
# Chapter 10's solution: the staging copy fixed (image tag, the Secret's key, the memory request, the port name).
set -euo pipefail
kubectl create secret generic feed-token -n ch10-staging --from-file=feed_token=../busboard/secrets/feed_token.txt \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f staging.yaml
for d in api feed report; do kubectl rollout status deployment/$d -n ch10-staging --timeout=120s; done
