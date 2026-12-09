#!/usr/bin/env bash
# Chapter 5's solution: settings in a ConfigMap, the feed token in a Secret made from its file, the feed as a
# Deployment, and the chapter 2 prototypes removed.
set -euo pipefail
kubectl create secret generic feed-token -n busboard --from-file=feed_token=../busboard/secrets/feed_token.txt \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/
kubectl delete pod feed-proto -n busboard --ignore-not-found
kubectl delete job seed-once -n busboard --ignore-not-found
kubectl rollout status deployment/api -n busboard --timeout=120s
kubectl rollout status deployment/feed -n busboard --timeout=120s
