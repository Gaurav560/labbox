#!/usr/bin/env bash
# Chapter 2's solution: the feed prototype with its init container and Redis sidecar, and the seed job that finishes.
set -euo pipefail
kubectl delete job seed-once -n busboard --ignore-not-found --wait=true
kubectl delete pod feed-proto -n busboard --ignore-not-found --wait=true
kubectl apply -f k8s/feed-proto.yaml -f k8s/seed-once.yaml
kubectl wait --for=condition=Ready pod/feed-proto -n busboard --timeout=120s
kubectl wait --for=condition=Complete job/seed-once -n busboard --timeout=120s
